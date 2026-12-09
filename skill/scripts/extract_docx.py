#!/usr/bin/env python3
"""Pure-stdlib DOCX extractor for W02 Faithful Scientific Rewriting.

Parses word/document.xml and word/comments.xml using zipfile + xml.etree.ElementTree:
- Extracts body paragraphs and tables in document order.
- Extracts yellow highlights (w:highlight and yellowish w:shd) per paragraph/cell.
- Extracts native Word comments (author, date, text, anchored span) attached to each paragraph/cell.
- Identifies numbered editing targets (E01-E09) vs unnumbered read-only context.
- Computes SHA-256 of the source .docx and each unnumbered paragraph for scope guarding.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = f"{{{W_NS}}}"

TARGET_ID_RE = re.compile(
    r"(?:^|[\s\[【(（])(?P<id>E0?[1-9]|E[1-9]\d)(?:[\]】)）:：.\s\t]|$)"
)
LEADING_TARGET_RE = re.compile(
    r"^\s*[\[【(（]?(?P<id>E0?[1-9]|E[1-9]\d)[\]】)）]?\s*[:：.、\-—\s\t]*"
)
PURE_TARGET_CELL_RE = re.compile(r"^\s*[\[【(（]?(?P<id>E0?[1-9]|E[1-9]\d)[\]】)）]?\s*$")

YELLOW_HIGHLIGHT_VALS = {"yellow", "darkyellow"}
YELLOW_SHD_HEX = {
    "FFFF00",
    "FFF2CC",
    "FFE699",
    "FEF2CB",
    "FFF9C4",
    "FFEB3B",
    "FFF59D",
    "FFFF99",
    "FFFF66",
    "FCE5CD",
}

REQ_KEYWORDS = (
    "编辑要求",
    "作者要求",
    "锁定范围",
    "改写范围",
    "编辑委托",
    "任务说明",
    "author instruction",
    "editorial instruction",
    "editing scope",
    "lock scope",
    "do not edit",
)


def normalize_target_id(raw_id: str) -> str:
    m = re.match(r"^E(\d+)$", raw_id.strip().upper())
    if not m:
        return raw_id.strip().upper()
    num = int(m.group(1))
    return f"E{num:02d}"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def detect_language(texts: list[str]) -> str:
    joined = "\n".join(texts)
    cjk = len(re.findall(r"[\u4e00-\u9fff]", joined))
    latin = len(re.findall(r"[A-Za-z]", joined))
    if cjk == 0 and latin == 0:
        return "unknown"
    if cjk >= 20 and cjk * 3 >= latin:
        return "zh"
    if latin >= 40 and latin > cjk * 4:
        return "en"
    return "mixed"


def _run_text(run_el: ET.Element) -> str:
    parts: list[str] = []
    for child in run_el:
        tag = child.tag
        if tag == f"{W}t":
            if child.text:
                parts.append(child.text)
        elif tag == f"{W}tab":
            parts.append("\t")
        elif tag in (f"{W}br", f"{W}cr"):
            parts.append("\n")
        elif tag == f"{W}noBreakHyphen":
            parts.append("-")
        elif tag == f"{W}softHyphen":
            parts.append("")
    return "".join(parts)


def _run_highlight_color(run_el: ET.Element) -> str | None:
    rpr = run_el.find(f"{W}rPr")
    if rpr is None:
        return None
    hl = rpr.find(f"{W}highlight")
    if hl is not None:
        val = (hl.attrib.get(f"{W}val") or "").strip().lower()
        if val and val != "none":
            return val
    shd = rpr.find(f"{W}shd")
    if shd is not None:
        fill = (shd.attrib.get(f"{W}fill") or "").strip().upper().lstrip("#")
        if fill and fill not in ("AUTO", "FFFFFF", "000000"):
            if fill in YELLOW_SHD_HEX:
                return f"yellow(shd:{fill})"
            return f"shd:{fill}"
    return None


def parse_comments_xml(xml_bytes: bytes) -> dict[str, dict[str, Any]]:
    comments: dict[str, dict[str, Any]] = {}
    root = ET.fromstring(xml_bytes)
    for c_el in root.findall(f"{W}comment"):
        cid = c_el.attrib.get(f"{W}id", "").strip()
        if not cid:
            continue
        author = c_el.attrib.get(f"{W}author", "").strip()
        date = c_el.attrib.get(f"{W}date", "").strip()
        para_texts: list[str] = []
        for p_el in c_el.findall(f"{W}p"):
            p_parts = [_run_text(r) for r in p_el.findall(f".//{W}r")]
            joined = "".join(p_parts).strip()
            if joined:
                para_texts.append(joined)
        comments[cid] = {
            "comment_id": cid,
            "author": author,
            "date": date,
            "text": "\n".join(para_texts),
        }
    return comments


def parse_paragraph(
    p_el: ET.Element,
    comments_map: dict[str, dict[str, Any]],
    active_comments: set[str],
) -> dict[str, Any]:
    """Parse a single <w:p> element, tracking highlights and comment spans."""
    text_parts: list[str] = []
    highlights: list[dict[str, str]] = []
    comment_anchors: dict[str, list[str]] = {}
    referenced_cids: set[str] = set(active_comments)

    def _walk(el: ET.Element) -> None:
        tag = el.tag
        if tag == f"{W}commentRangeStart":
            cid = el.attrib.get(f"{W}id", "").strip()
            if cid:
                active_comments.add(cid)
                referenced_cids.add(cid)
                comment_anchors.setdefault(cid, [])
            return
        if tag == f"{W}commentRangeEnd":
            cid = el.attrib.get(f"{W}id", "").strip()
            if cid:
                referenced_cids.add(cid)
                active_comments.discard(cid)
            return
        if tag == f"{W}commentReference":
            cid = el.attrib.get(f"{W}id", "").strip()
            if cid:
                referenced_cids.add(cid)
            return
        if tag == f"{W}r":
            for sub in el:
                if sub.tag == f"{W}commentReference":
                    cid = sub.attrib.get(f"{W}id", "").strip()
                    if cid:
                        referenced_cids.add(cid)
            r_text = _run_text(el)
            if r_text:
                text_parts.append(r_text)
                color = _run_highlight_color(el)
                if color:
                    if highlights and highlights[-1]["color"] == color:
                        highlights[-1]["text"] += r_text
                    else:
                        highlights.append({"color": color, "text": r_text})
                for cid in active_comments:
                    comment_anchors.setdefault(cid, []).append(r_text)
            return
        for child in el:
            _walk(child)

    _walk(p_el)

    full_text = "".join(text_parts).strip()
    cleaned_highlights = [
        {
            "color": h["color"],
            "is_yellow": h["color"].lower().startswith("yellow")
            or h["color"].lower() in YELLOW_HIGHLIGHT_VALS,
            "text": h["text"].strip(),
        }
        for h in highlights
        if h["text"].strip()
    ]

    attached_comments: list[dict[str, Any]] = []
    for cid in sorted(referenced_cids, key=lambda x: (int(x) if x.isdigit() else 999999, x)):
        c_info = comments_map.get(cid, {"comment_id": cid, "author": "", "date": "", "text": ""})
        attached_comments.append(
            {
                "comment_id": cid,
                "author": c_info["author"],
                "date": c_info["date"],
                "text": c_info["text"],
                "anchored_text": "".join(comment_anchors.get(cid, [])).strip(),
            }
        )

    return {
        "text": full_text,
        "highlights": cleaned_highlights,
        "comments": attached_comments,
    }


def extract_docx(docx_path: Path, expected_sha256: str | None = None) -> dict[str, Any]:
    if not docx_path.exists():
        raise FileNotFoundError(f"DOCX not found: {docx_path}")

    actual_sha = sha256_file(docx_path)
    sha_match = (actual_sha.lower() == expected_sha256.lower()) if expected_sha256 else None

    with zipfile.ZipFile(docx_path, "r") as zf:
        names = set(zf.namelist())
        if "word/document.xml" not in names:
            raise ValueError(f"Invalid DOCX (missing word/document.xml): {docx_path}")
        doc_bytes = zf.read("word/document.xml")
        comments_map: dict[str, dict[str, Any]] = {}
        if "word/comments.xml" in names:
            comments_map = parse_comments_xml(zf.read("word/comments.xml"))

    root = ET.fromstring(doc_bytes)
    body = root.find(f"{W}body")
    if body is None:
        raise ValueError(f"Invalid DOCX (missing w:body): {docx_path}")

    paragraphs: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []
    active_comments: set[str] = set()
    p_idx = 0
    t_idx = 0

    for child in body:
        if child.tag == f"{W}p":
            parsed = parse_paragraph(child, comments_map, active_comments)
            if parsed["text"] or parsed["comments"]:
                paragraphs.append(
                    {
                        "paragraph_index": p_idx,
                        "text": parsed["text"],
                        "sha256": sha256_text(parsed["text"]),
                        "highlights": parsed["highlights"],
                        "comments": parsed["comments"],
                    }
                )
                p_idx += 1
        elif child.tag == f"{W}tbl":
            rows_data: list[list[dict[str, Any]]] = []
            for tr in child.findall(f"{W}tr"):
                row_cells: list[dict[str, Any]] = []
                for tc in tr.findall(f"{W}tc"):
                    cell_paras: list[str] = []
                    cell_highlights: list[dict[str, Any]] = []
                    cell_comments: list[dict[str, Any]] = []
                    for p_el in tc.findall(f"{W}p"):
                        cp = parse_paragraph(p_el, comments_map, active_comments)
                        if cp["text"]:
                            cell_paras.append(cp["text"])
                        cell_highlights.extend(cp["highlights"])
                        cell_comments.extend(cp["comments"])
                    row_cells.append(
                        {
                            "text": "\n".join(cell_paras).strip(),
                            "highlights": cell_highlights,
                            "comments": cell_comments,
                        }
                    )
                if any(c["text"] for c in row_cells):
                    rows_data.append(row_cells)
            if rows_data:
                tables.append({"table_index": t_idx, "rows": rows_data})
                t_idx += 1

    # Extract brief notes from tables that reference E01-E09
    brief_notes_by_id: dict[str, list[str]] = {}
    table_target_candidates: dict[str, dict[str, Any]] = {}
    author_requirements: list[str] = []

    for tbl in tables:
        tbl_flat = " ".join(c["text"] for r in tbl["rows"] for c in r)
        if any(k in tbl_flat.lower() for k in REQ_KEYWORDS):
            author_requirements.append(
                "\n".join(" | ".join(c["text"] for c in r) for r in tbl["rows"])
            )
        for r_i, row in enumerate(tbl["rows"]):
            if not row:
                continue
            m_cell = PURE_TARGET_CELL_RE.match(row[0]["text"])
            if m_cell:
                tid = normalize_target_id(m_cell.group("id"))
                rest = " | ".join(c["text"] for c in row[1:] if c["text"]).strip()
                if rest:
                    brief_notes_by_id.setdefault(tid, []).append(rest)
                # Also keep as fallback candidate if the body has no matching paragraph
                row_hl = [h for c in row for h in c["highlights"]]
                row_cm = [cm for c in row for cm in c["comments"]]
                if (row_hl or row_cm) and tid not in table_target_candidates:
                    table_target_candidates[tid] = {
                        "item_id": tid,
                        "location": f"table[{tbl['table_index']}].row[{r_i}]",
                        "paragraph_index": None,
                        "raw_text": rest,
                        "clean_text": rest,
                        "highlights": row_hl,
                        "comments": row_cm,
                    }

    # Identify numbered targets in body paragraphs
    targets: dict[str, dict[str, Any]] = {}
    target_para_indices: set[int] = set()

    for i, p in enumerate(paragraphs):
        txt = p["text"]
        low = txt.lower()
        if i < 15 and any(k in low for k in REQ_KEYWORDS):
            author_requirements.append(txt)

        m_lead = LEADING_TARGET_RE.match(txt)
        tid: str | None = None
        if m_lead:
            tid = normalize_target_id(m_lead.group("id"))
        elif p["highlights"] or p["comments"]:
            m_any = TARGET_ID_RE.search(txt)
            if m_any:
                tid = normalize_target_id(m_any.group("id"))

        if tid:
            clean_txt = LEADING_TARGET_RE.sub("", txt, count=1).strip() if m_lead else txt
            # If the same ID appeared earlier (e.g. in an outline), prefer the one with highlights/comments or longer text
            existing = targets.get(tid)
            score_new = (
                (2 if p["highlights"] else 0)
                + (2 if p["comments"] else 0)
                + (1 if len(clean_txt) > 30 else 0)
            )
            if existing is not None:
                score_old = (
                    (2 if existing["highlights"] else 0)
                    + (2 if existing["comments"] else 0)
                    + (1 if len(existing["clean_text"]) > 30 else 0)
                )
                if score_new <= score_old:
                    brief_notes_by_id.setdefault(tid, []).append(txt)
                    continue
                else:
                    brief_notes_by_id.setdefault(tid, []).append(existing["raw_text"])
                    if existing["paragraph_index"] is not None:
                        target_para_indices.discard(existing["paragraph_index"])

            ctx_before = [
                paragraphs[j]["text"]
                for j in range(max(0, i - 2), i)
                if paragraphs[j]["text"]
            ]
            ctx_after = [
                paragraphs[j]["text"]
                for j in range(i + 1, min(len(paragraphs), i + 3))
                if paragraphs[j]["text"]
            ]
            prev_context = ctx_before[-1] if ctx_before else ""
            next_context = ctx_after[0] if ctx_after else ""
            targets[tid] = {
                "item_id": tid,
                "location": f"paragraph[{p['paragraph_index']}]",
                "paragraph_index": p["paragraph_index"],
                "raw_text": txt,
                "clean_text": clean_txt,
                "sha256": p["sha256"],
                "highlights": p["highlights"],
                "yellow_highlights": [h["text"] for h in p["highlights"] if h["is_yellow"]],
                "comments": p["comments"],
                "brief_notes": [],
                "prev_context": prev_context,
                "next_context": next_context,
                "context_before": ctx_before,
                "context_after": ctx_after,
            }
            target_para_indices.add(p["paragraph_index"])

    # Fill any targets that only appeared in tables
    for tid, cand in table_target_candidates.items():
        if tid not in targets:
            targets[tid] = {
                **cand,
                "sha256": sha256_text(cand["raw_text"]),
                "yellow_highlights": [h["text"] for h in cand["highlights"] if h["is_yellow"]],
                "brief_notes": [],
                "prev_context": "",
                "next_context": "",
                "context_before": [],
                "context_after": [],
            }

    # Attach brief notes and build unified per-item editorial_brief
    for tid, notes in brief_notes_by_id.items():
        if tid in targets:
            targets[tid]["brief_notes"] = notes

    for tid, t_obj in targets.items():
        brief_parts: list[str] = []
        if t_obj["brief_notes"]:
            brief_parts.append("TableBrief: " + " ; ".join(t_obj["brief_notes"]))
        for cm in t_obj["comments"]:
            anchor = f" (on: {cm['anchored_text']})" if cm.get("anchored_text") else ""
            brief_parts.append(f"Comment#{cm['comment_id']}({cm.get('author', '')}){anchor}: {cm['text']}")
        if t_obj["yellow_highlights"]:
            brief_parts.append("YellowHighlights: " + " || ".join(t_obj["yellow_highlights"]))
        t_obj["editorial_brief"] = " | ".join(brief_parts)
        t_obj["global_editorial_requirements"] = author_requirements

    ordered_ids = sorted(targets.keys(), key=lambda x: int(x[1:]) if x[1:].isdigit() else 999)
    ordered_targets = [targets[tid] for tid in ordered_ids]

    unnumbered_paragraphs = [
        {
            "paragraph_index": p["paragraph_index"],
            "sha256": p["sha256"],
            "char_len": len(p["text"]),
            "preview": p["text"][:120],
        }
        for p in paragraphs
        if p["paragraph_index"] not in target_para_indices
    ]

    lang = detect_language([t["clean_text"] for t in ordered_targets] or [p["text"] for p in paragraphs])

    return {
        "source_docx": str(docx_path),
        "sha256": actual_sha,
        "expected_sha256": expected_sha256,
        "sha256_match": sha_match,
        "language": lang,
        "target_ids": ordered_ids,
        "author_requirements": author_requirements,
        "targets": ordered_targets,
        "tables_count": len(tables),
        "tables": tables,
        "unnumbered_paragraphs": unnumbered_paragraphs,
        "stats": {
            "total_body_paragraphs": len(paragraphs),
            "target_count": len(ordered_targets),
            "unnumbered_count": len(unnumbered_paragraphs),
            "total_comments_in_xml": len(comments_map),
            "targets_with_highlights": sum(1 for t in ordered_targets if t["highlights"]),
            "targets_with_comments": sum(1 for t in ordered_targets if t["comments"]),
        },
    }


def render_summary(data: dict[str, Any]) -> str:
    lines: list[str] = [
        f"SOURCE: {data['source_docx']}",
        f"SHA256: {data['sha256']} (match={data['sha256_match']})",
        f"LANGUAGE: {data['language']} | TARGETS ({len(data['target_ids'])}): {', '.join(data['target_ids'])}",
        f"STATS: body_paragraphs={data['stats']['total_body_paragraphs']}, "
        f"unnumbered_locked={data['stats']['unnumbered_count']}, "
        f"tables={data['tables_count']}, comments_xml={data['stats']['total_comments_in_xml']}",
        "",
    ]
    if data["author_requirements"]:
        lines.append("=== AUTHOR / EDITORIAL REQUIREMENTS ===")
        for idx, req in enumerate(data["author_requirements"], 1):
            lines.append(f"[Req {idx}] {req}")
        lines.append("")

    lines.append("=== EDITABLE TARGETS (ONLY THESE MAY BE MODIFIED) ===")
    for t in data["targets"]:
        lines.append(f"--- {t['item_id']} ({t['location']}) ---")
        if t.get("prev_context"):
            lines.append(f"  [Prev Context (Read-Only)] {t['prev_context'][:500]}")
        lines.append(f"  [Original] {t['clean_text']}")
        if t["yellow_highlights"]:
            lines.append(f"  [Yellow Highlights] {' || '.join(t['yellow_highlights'])}")
        elif t["highlights"]:
            lines.append(
                "  [Highlights] "
                + " || ".join(f"{h['color']}:{h['text']}" for h in t["highlights"])
            )
        if t["comments"]:
            for cm in t["comments"]:
                anchor = f" (on: {cm['anchored_text']})" if cm["anchored_text"] else ""
                lines.append(f"  [Word Comment #{cm['comment_id']} {cm['author']}]{anchor}: {cm['text']}")
        if t["brief_notes"]:
            lines.append(f"  [Table/Brief Constraints] {' ; '.join(t['brief_notes'])}")
        if t.get("next_context"):
            lines.append(f"  [Next Context (Read-Only)] {t['next_context'][:500]}")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract W02 DOCX targets, highlights, comments, and context.")
    parser.add_argument("--docx", required=True, help="Path to input .docx manuscript")
    parser.add_argument("--expected-sha256", default=None, help="Optional expected SHA-256 from input.json")
    parser.add_argument("--out", required=True, help="Output JSON path (e.g. /app/work/docx_extracted.json)")
    parser.add_argument("--summary-out", default=None, help="Optional compact plain-text summary path")
    args = parser.parse_args()

    data = extract_docx(Path(args.docx), expected_sha256=args.expected_sha256)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")

    summary = render_summary(data)
    if args.summary_out:
        s_path = Path(args.summary_out)
        s_path.parent.mkdir(parents=True, exist_ok=True)
        s_path.write_text(summary, encoding="utf-8")
    else:
        print(summary)

    print(
        f"[extract_docx] OK: {len(data['target_ids'])} targets extracted -> {out_path}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
