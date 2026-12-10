#!/usr/bin/env python3
"""Pure-stdlib deterministic fidelity audit engine for W02 Faithful Scientific Rewriting.

Compares extracted DOCX targets (docx_extracted.json) against candidate rewrites (rewrites.json):
1. Target completeness & traceability (E01-E08/E09).
2. Unnumbered paragraph zero-modification guard.
3. Numbers, percentages, units, years, and statistical symbols preservation.
4. Literature citations preservation (numeric brackets + author-year, EN & ZH).
5. Research status & modality / claim-strength drift detection (plan/example/hedging -> completed/causal/universal).
6. Comparison direction & exception / negation preservation.
7. Bilingual AI-cliché residual scan (informational warning, never overrides semantic fidelity).
8. C01/E01 keep-original policy support.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

# --- Citation patterns ---
BRACKET_CITE_RE = re.compile(r"\[(\s*\d+(?:\s*[-–—,，]\s*\d+)*\s*)\]")
AUTHOR_YEAR_EN_RE = re.compile(
    r"\(([A-Z][A-Za-z\-]+(?:\s+(?:et\s+al\.|&\s+[A-Z][A-Za-z\-]+|and\s+[A-Z][A-Za-z\-]+))?,\s*(?:19|20)\d{2}[a-z]?(?:;\s*[A-Z][A-Za-z\-]+(?:\s+(?:et\s+al\.|&\s+[A-Z][A-Za-z\-]+|and\s+[A-Z][A-Za-z\-]+))?,\s*(?:19|20)\d{2}[a-z]?)*)\)"
)
NARRATIVE_CITE_EN_RE = re.compile(
    r"\b([A-Z][A-Za-z\-]+(?:\s+(?:et\s+al\.|&\s+[A-Z][A-Za-z\-]+|and\s+[A-Z][A-Za-z\-]+))?)\s*\(((?:19|20)\d{2}[a-z]?)\)"
)
AUTHOR_YEAR_ZH_RE = re.compile(
    r"[（(]([\u4e00-\u9fff]{2,6}(?:等|、[\u4e00-\u9fff]{2,6})?[,，]\s*(?:19|20)\d{2}[a-z]?)[)）]"
)

# --- Number & unit pattern (applied AFTER stripping citations and leading E0x tags) ---
LEADING_TAG_RE = re.compile(r"^\s*[\[【(（]?E0?\d+[\]】)）]?\s*[:：.、\-—\s]*")
NUM_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9_])"
    r"([+-]?(?:\d+(?:,\d{3})*(?:\.\d+)?|\.\d+))"
    r"(?:\s*(%|‰|℃|°C|°|mm|cm|m/s|m|km|μm|um|nm|mg|g|kg|Hz|kHz|MHz|GHz|kW|MW|GW|W|Pa|kPa|MPa|GPa|dB|h|hr|min|s|ms|mol|L|mL|年|月|天|小时|分钟|秒|次|例|组|项|个|种|倍|名|人))?"
    r"(?![A-Za-z0-9_])"
)

# --- Status & modality lexicons ---
PLANNED_MARKERS_ZH = (
    "计划", "拟", "拟采用", "拟于", "旨在", "将", "待验证", "待冻结", "尚未", "未开展",
    "概念方案", "初步设想", "预期", "预计", "未来将", "后续将", "有待验证", "待确认",
)
PLANNED_MARKERS_EN = (
    r"\bplan(?:s|ned|ning)?\s+to\b", r"\bwill\b", r"\baim(?:s|ed)?\s+to\b",
    r"\bintend(?:s|ed)?\s+to\b", r"\bpropos(?:e|es|ed|ing)\b", r"\bto\s+be\s+validated\b",
    r"\bnot\s+yet\b", r"\bpending\b", r"\bconceptual\b", r"\bpreliminary\s+design\b",
    r"\bwould\s+(?:test|examine|evaluate|assess|verify)\b", r"\bfuture\s+work\b",
)

EXAMPLE_MARKERS_ZH = (
    "例如", "示例", "构造示例", "假设", "示意", "举例", "模拟示例", "情境示例", "为例",
)
EXAMPLE_MARKERS_EN = (
    r"\bfor\s+example\b", r"\be\.g\.", r"\bconstructed\s+example\b", r"\billustrative\b",
    r"\bhypothetical\b", r"\bfor\s+instance\b", r"\bsample\s+dialogue\b", r"\btoy\s+example\b",
    r"\bsimulated\s+example\b",
)

COMPLETED_OVERCLAIM_ZH = (
    "已证明", "已经证明", "证实了", "已证实", "已完成", "已经完成", "已验证", "已经验证",
    "实验表明", "实证表明", "结果表明", "证明了", "确立了", "全面验证", "充分证明",
)
COMPLETED_OVERCLAIM_EN = (
    r"\bdemonstrated\b", r"\bproved\b", r"\bproven\b", r"\bconfirmed\b",
    r"\bshowed\s+that\b", r"\bhas\s+shown\b", r"\bhave\s+shown\b",
    r"\bcompleted\b", r"\bvalidated\b", r"\bverified\b", r"\bestablished\s+that\b",
    r"\bempirically\s+confirmed\b",
)

HEDGING_CORR_ZH = (
    "可能", "或许", "倾向于", "相关", "伴随", "提示", "在一定程度上", "初步", "有限",
    "自述", "声称", "在当前样本中", "表明可能", "尚不足以",
)
HEDGING_CORR_EN = (
    r"\bmay\b", r"\bmight\b", r"\bcould\b", r"\bsuggest(?:s|ed)?\b",
    r"\bassociated\s+with\b", r"\bcorrelated\s+with\b", r"\btend(?:s|ed)?\s+to\b",
    r"\bappear(?:s|ed)?\s+to\b", r"\bself-reported\b", r"\bwithin\s+this\s+sample\b",
    r"\blimited\s+to\b", r"\bpreliminary\b",
)

CAUSAL_UNIVERSAL_ZH = (
    "必然导致", "直接导致", "决定了", "因果决定", "普适", "普遍适用", "在所有情况下",
    "完全证明", "彻底解决", "显著因果",
)
CAUSAL_UNIVERSAL_EN = (
    r"\bcauses?\b", r"\bcaused\b", r"\bproves?\b", r"\buniversally\b",
    r"\bin\s+all\s+cases\b", r"\bdefinitively\b", r"\binevitably\s+leads?\s+to\b",
    r"\bdetermines?\b",
)

# Antonym direction pairs (orig_group, opp_group, label)
DIRECTION_PAIRS: list[tuple[tuple[str, ...], tuple[str, ...], str]] = [
    (("正相关", "正向相关", "正向"), ("负相关", "负向相关", "负向"), "correlation_sign_zh"),
    (("升高", "增加", "上升", "高于"), ("降低", "减少", "下降", "低于"), "trend_direction_zh"),
    ((r"\bpositive(?:ly)?\s+correlat", r"\bincreas(?:e|es|ed|ing)\b", r"\bhigher\b"),
     (r"\bnegative(?:ly)?\s+correlat", r"\bdecreas(?:e|es|ed|ing)\b", r"\blower\b"),
     "trend_direction_en"),
]

EXCEPTION_MARKERS_ZH = ("例外", "除外", "并非", "零模型", "相反")
EXCEPTION_MARKERS_EN = (r"\bexception\b", r"\bexcept\b", r"\bnull\s+model\b", r"\bnot\s+only\b", r"\bcontrary\b")

# --- Residual target prefix pattern (must NOT appear in drop-in rewritten_text) ---
RESIDUAL_PREFIX_RE = re.compile(
    r"^\s*(?:[\[【(（]\s*E0?\d+\s*[\]】)）]\s*[:：.、\-—\s]*|E0?\d+\s*[:：.、\-—\s]+)"
)

# --- AI cliché patterns (warning only) ---
AI_CLICHES_ZH = (
    "值得注意的是", "综上所述", "显而易见", "不容忽视", "至关重要", "不仅如此",
    "不可否认", "赋能", "新范式", "全方位", "深远意义",
    "具有重要的理论与实践意义", "奠定了坚实基础", "进一步凸显了",
    "毋庸置疑", "总而言之", "不言而喻", "与此同时，需要指出的是",
)
AI_CLICHES_ZH_REGEX = (
    r"为[^，。；]{1,20}提供了(?:重要参考|新视角|理论依据|有力支撑)",
    r"显著推动了[^，。；]{1,20}的范式",
    r"显著提升了[^，。；]{1,20}的范式",
    r"在一定程度上彰显了",
)
AI_CLICHES_EN = (
    r"\bit\s+is\s+worth\s+noting(?:\s+that)?\b", r"\bdelve(?:s|d|ing)?\s+into\b", r"\btapestry\b",
    r"\bplays?\s+a\s+pivotal\s+role\b", r"\bpivotal\s+role\b",
    r"\bunderscores?\s+the\s+importance(?:\s+of)?\b",
    r"\bserves?\s+as\s+a\s+testament(?:\s+to)?\b", r"\bin\s+conclusion\b",
    r"\bholistic\b", r"\bgroundbreaking\b", r"\bparadigm\s+shift\b",
    r"\bsheds?\s+(?:valuable\s+)?light\s+on\b", r"\bmultifaceted\b", r"\bever-evolving\b",
    r"\bseamless(?:ly)?\b", r"\bpaves?\s+the\s+way\s+for\b",
    r"\ba\s+nuanced\s+understanding\s+of\b",
)


def normalize_digits(text: str) -> str:
    return unicodedata.normalize("NFKC", text)


def _strip_leading_tag(text: str) -> str:
    return LEADING_TAG_RE.sub("", text.strip(), count=1)


def extract_citations(text: str) -> dict[str, set[str]]:
    norm = normalize_digits(text)
    numeric_ids: set[str] = set()
    author_years: set[str] = set()

    for m in BRACKET_CITE_RE.finditer(norm):
        inner = m.group(1)
        for part in re.split(r"[,，]", inner):
            part = part.strip()
            if not part:
                continue
            rm = re.match(r"^(\d+)\s*[-–—]\s*(\d+)$", part)
            if rm:
                start, end = int(rm.group(1)), int(rm.group(2))
                if start <= end and (end - start) <= 50:
                    for n in range(start, end + 1):
                        numeric_ids.add(f"[{n}]")
                else:
                    numeric_ids.add(f"[{part}]")
            elif part.isdigit():
                numeric_ids.add(f"[{int(part)}]")

    for m in AUTHOR_YEAR_EN_RE.finditer(norm):
        for seg in m.group(1).split(";"):
            seg_c = re.sub(r"\s+", " ", seg.strip())
            if seg_c:
                author_years.add(seg_c.lower())

    for m in NARRATIVE_CITE_EN_RE.finditer(norm):
        author = re.sub(r"\s+", " ", m.group(1).strip()).lower()
        year = m.group(2).strip().lower()
        author_years.add(f"{author}, {year}")

    for m in AUTHOR_YEAR_ZH_RE.finditer(norm):
        seg_c = re.sub(r"\s+", "", m.group(1).replace("，", ","))
        author_years.add(seg_c)

    return {"numeric": numeric_ids, "author_year": author_years}


def extract_numbers(text: str) -> set[str]:
    norm = normalize_digits(_strip_leading_tag(text))
    # Remove citations before extracting numbers so citation indices don't double-count
    cleaned = BRACKET_CITE_RE.sub(" ", norm)
    cleaned = AUTHOR_YEAR_EN_RE.sub(" ", cleaned)
    cleaned = NARRATIVE_CITE_EN_RE.sub(" ", cleaned)
    cleaned = AUTHOR_YEAR_ZH_RE.sub(" ", cleaned)

    nums: set[str] = set()
    for m in NUM_TOKEN_RE.finditer(cleaned):
        raw_num = m.group(1).replace(",", "")
        unit = (m.group(2) or "").strip()
        if raw_num.startswith("."):
            raw_num = "0" + raw_num
        # Normalize trailing decimal zeros only if purely numeric formatting diff? Keep exact string
        # except leading '+' normalization.
        if raw_num.startswith("+"):
            raw_num = raw_num[1:]
        token = f"{raw_num}{unit}" if unit else raw_num
        nums.add(token)
    return nums


def _find_hits(text: str, zh_terms: tuple[str, ...], en_patterns: tuple[str, ...]) -> list[str]:
    hits: list[str] = []
    for t in zh_terms:
        if t in text:
            hits.append(t)
    low = text.lower()
    for pat in en_patterns:
        m = re.search(pat, low)
        if m:
            hits.append(m.group(0))
    return hits


CLAUSE_SPLIT_RE = re.compile(r"[。！？；;\n]+|(?<!et al)(?<!e\.g)(?<!i\.e)\.\s+")

AUTHOR_SUBJECT_ZH = (
    "本研究", "本文", "本方案", "本项目", "本工作", "本团队", "我们", "下一步", "后续", "一期", "二期", "拟",
)
AUTHOR_SUBJECT_EN = (
    r"\bwe\b", r"\bour\b", r"\bthis\s+(?:study|paper|work|proposal|project|scheme|design)\b",
    r"\bthe\s+proposed\b", r"\bnext\s+step\b", r"\bin\s+phase\b",
)

PRIOR_WORK_ZH = (
    "前人", "已有研究", "既有研究", "既往研究", "文献", "相关研究", "先前研究", "早期研究",
)
PRIOR_WORK_EN = (
    r"\bprior\s+work\b", r"\bprevious\s+stud(?:y|ies)\b", r"\bearlier\s+work\b",
    r"\bliterature\b", r"\bet\s+al\.\b",
)

KEEP_PERMIT_HINTS = ("可保留", "保留原句", "原样保留", "keep original", "may retain", "may keep")

STOPWORDS_EN = {
    "this", "that", "with", "from", "have", "were", "been", "they", "their", "them",
    "which", "when", "where", "what", "while", "also", "into", "than", "then", "more",
    "most", "some", "such", "only", "both", "each", "other", "about", "after", "before",
    "between", "under", "over", "through", "during", "these", "those", "there", "here",
    "would", "could", "should", "might", "will", "shall", "being", "does", "done",
}


def split_clauses(text: str) -> list[str]:
    clean = _strip_leading_tag(text)
    parts = [p.strip() for p in CLAUSE_SPLIT_RE.split(clean) if p.strip()]
    return parts or ([clean.strip()] if clean.strip() else [])


def _content_tokens(text: str) -> set[str]:
    """Extract distinctive Chinese bigrams + English content words (excluding citations & numbers)."""
    norm = normalize_digits(text)
    cleaned = BRACKET_CITE_RE.sub(" ", norm)
    cleaned = AUTHOR_YEAR_EN_RE.sub(" ", cleaned)
    cleaned = NARRATIVE_CITE_EN_RE.sub(" ", cleaned)
    cleaned = AUTHOR_YEAR_ZH_RE.sub(" ", cleaned)
    cleaned = NUM_TOKEN_RE.sub(" ", cleaned)

    tokens: set[str] = set()
    for seg in re.findall(r"[\u4e00-\u9fff]{2,}", cleaned):
        for i in range(len(seg) - 1):
            tokens.add(seg[i : i + 2])
    for w in re.findall(r"[A-Za-z]{4,}", cleaned.lower()):
        if w not in STOPWORDS_EN:
            tokens.add(w)
    return tokens


def check_status_and_modality(orig: str, rew: str) -> tuple[bool, list[str]]:
    errors: list[str] = []

    orig_clauses = split_clauses(orig)
    rew_clauses = split_clauses(rew)

    # Clause-level check so prior-work completed clauses never mask author planned/example clauses
    orig_planned_clauses = [
        c for c in orig_clauses
        if _find_hits(c, PLANNED_MARKERS_ZH, PLANNED_MARKERS_EN)
        and not _find_hits(c, COMPLETED_OVERCLAIM_ZH, COMPLETED_OVERCLAIM_EN)
    ]
    rew_planned_clauses = [
        c for c in rew_clauses
        if _find_hits(c, PLANNED_MARKERS_ZH, PLANNED_MARKERS_EN)
    ]

    def _is_author_completed(clause: str) -> bool:
        has_comp = bool(_find_hits(clause, COMPLETED_OVERCLAIM_ZH, COMPLETED_OVERCLAIM_EN))
        if not has_comp:
            return False
        has_prior = bool(_find_hits(clause, PRIOR_WORK_ZH, PRIOR_WORK_EN))
        has_author = bool(_find_hits(clause, AUTHOR_SUBJECT_ZH, AUTHOR_SUBJECT_EN))
        return has_author or (not has_prior)

    orig_author_completed = [c for c in orig_clauses if _is_author_completed(c)]
    rew_author_completed = [c for c in rew_clauses if _is_author_completed(c)]

    orig_planned = _find_hits(orig, PLANNED_MARKERS_ZH, PLANNED_MARKERS_EN)
    orig_completed = _find_hits(orig, COMPLETED_OVERCLAIM_ZH, COMPLETED_OVERCLAIM_EN)
    rew_completed = _find_hits(rew, COMPLETED_OVERCLAIM_ZH, COMPLETED_OVERCLAIM_EN)
    new_completed = [x for x in rew_completed if x not in orig_completed]

    if orig_planned_clauses:
        if len(rew_author_completed) > len(orig_author_completed) or new_completed:
            errors.append(
                f"status_drift_planned_to_completed: original had {len(orig_planned_clauses)} planned clause(s) "
                f"({orig_planned}), rewrite upgraded author/work status to completed "
                f"(new_completed={new_completed}, author_completed {len(orig_author_completed)}->{len(rew_author_completed)})"
            )
        elif not rew_planned_clauses:
            errors.append(
                f"status_drift_planned_dropped: original had planned markers {orig_planned}, "
                f"none retained in rewrite"
            )

    orig_ex = _find_hits(orig, EXAMPLE_MARKERS_ZH, EXAMPLE_MARKERS_EN)
    rew_ex = _find_hits(rew, EXAMPLE_MARKERS_ZH, EXAMPLE_MARKERS_EN)
    if orig_ex:
        if new_completed or len(rew_author_completed) > len(orig_author_completed):
            errors.append(
                f"status_drift_example_to_empirical: original had illustrative markers {orig_ex}, "
                f"rewrite introduced empirical/completed markers {new_completed or rew_author_completed}"
            )
        elif not rew_ex:
            errors.append(
                f"status_drift_example_dropped: original had illustrative markers {orig_ex}, "
                f"none retained in rewrite"
            )

    orig_hedge = _find_hits(orig, HEDGING_CORR_ZH, HEDGING_CORR_EN)
    orig_causal = _find_hits(orig, CAUSAL_UNIVERSAL_ZH, CAUSAL_UNIVERSAL_EN)
    rew_causal = _find_hits(rew, CAUSAL_UNIVERSAL_ZH, CAUSAL_UNIVERSAL_EN)
    new_causal = [x for x in rew_causal if x not in orig_causal]
    if orig_hedge and new_causal:
        errors.append(
            f"modality_drift_overclaim: original used hedging/descriptive markers {orig_hedge}, "
            f"rewrite introduced causal/universal markers {new_causal}"
        )

    return (len(errors) == 0), errors


def check_local_binding(orig: str, rew: str) -> tuple[bool, list[str]]:
    """Verify citations and numbers stay bound to their original claim clauses (no cross-clause swap)."""
    orig_clauses = split_clauses(orig)
    rew_clauses = split_clauses(rew)
    if len(orig_clauses) < 2 or len(rew_clauses) < 2:
        return True, []

    def _clause_items(clauses: list[str]) -> list[tuple[set[str], set[str]]]:
        out: list[tuple[set[str], set[str]]] = []
        for c in clauses:
            cites = extract_citations(c)
            all_cites = cites["numeric"] | cites["author_year"]
            nums = extract_numbers(c)
            out.append((all_cites | nums, _content_tokens(c)))
        return out

    o_info = _clause_items(orig_clauses)
    r_info = _clause_items(rew_clauses)

    # Map each token -> list of clause indices where it appears
    o_loc: dict[str, list[int]] = {}
    for idx, (items, _) in enumerate(o_info):
        for tok in items:
            o_loc.setdefault(tok, []).append(idx)

    r_loc: dict[str, list[int]] = {}
    for idx, (items, _) in enumerate(r_info):
        for tok in items:
            r_loc.setdefault(tok, []).append(idx)

    errors: list[str] = []
    for tok, o_idxs in sorted(o_loc.items()):
        r_idxs = r_loc.get(tok, [])
        if len(o_idxs) != 1 or len(r_idxs) != 1:
            continue
        oi = o_idxs[0]
        ri = r_idxs[0]
        o_toks = o_info[oi][1]
        if len(o_toks) < 3:
            continue
        r_assigned_toks = r_info[ri][1]
        assigned_recall = len(o_toks & r_assigned_toks) / len(o_toks)

        best_other_recall = 0.0
        for rj, (_, r_other_toks) in enumerate(r_info):
            if rj == ri:
                continue
            rec = len(o_toks & r_other_toks) / len(o_toks)
            if rec > best_other_recall:
                best_other_recall = rec

        if assigned_recall < 0.20 and best_other_recall >= max(0.35, assigned_recall + 0.25):
            errors.append(
                f"local_binding_misattribution: '{tok}' moved away from its original claim clause "
                f"(assigned_overlap={assigned_recall:.2f} vs other_clause_overlap={best_other_recall:.2f})"
            )

    return (len(errors) == 0), errors


def check_direction_and_exceptions(orig: str, rew: str) -> tuple[bool, list[str]]:
    errors: list[str] = []
    orig_low = orig.lower()
    rew_low = rew.lower()

    for grp_a, grp_b, label in DIRECTION_PAIRS:
        is_regex = label.endswith("_en")
        if is_regex:
            orig_a = any(re.search(p, orig_low) for p in grp_a)
            orig_b = any(re.search(p, orig_low) for p in grp_b)
            rew_a = any(re.search(p, rew_low) for p in grp_a)
            rew_b = any(re.search(p, rew_low) for p in grp_b)
        else:
            orig_a = any(p in orig for p in grp_a)
            orig_b = any(p in orig for p in grp_b)
            rew_a = any(p in rew for p in grp_a)
            rew_b = any(p in rew for p in grp_b)

        if orig_a and not orig_b and rew_b and not rew_a:
            errors.append(f"direction_flip({label}): original side A flipped to opposite side B")
        elif orig_b and not orig_a and rew_a and not rew_b:
            errors.append(f"direction_flip({label}): original side B flipped to opposite side A")

    # Check if explicit exception/null-model anchors were completely dropped
    orig_exc = _find_hits(orig, EXCEPTION_MARKERS_ZH, EXCEPTION_MARKERS_EN)
    rew_exc = _find_hits(rew, EXCEPTION_MARKERS_ZH, EXCEPTION_MARKERS_EN)
    if orig_exc and not rew_exc:
        errors.append(
            f"exception_or_null_model_dropped: original had {orig_exc}, missing in rewrite"
        )

    return (len(errors) == 0), errors


def scan_ai_cliches(orig: str, rew: str) -> tuple[list[str], list[str]]:
    def _scan_one(text: str) -> list[str]:
        hits = _find_hits(text, AI_CLICHES_ZH, AI_CLICHES_EN)
        for pat in AI_CLICHES_ZH_REGEX:
            m = re.search(pat, text)
            if m and m.group(0) not in hits:
                hits.append(m.group(0))
        return hits

    orig_hits = _scan_one(orig)
    rew_hits = _scan_one(rew)
    removed = [h for h in orig_hits if h not in rew_hits]
    remaining = rew_hits
    return removed, remaining


def audit_fidelity(
    extracted: dict[str, Any],
    rewrites_payload: dict[str, Any],
    case_id: str | None = None,
) -> dict[str, Any]:
    resolved_case_id = case_id or rewrites_payload.get("case_id") or "UNKNOWN"
    targets_by_id = {t["item_id"]: t for t in extracted.get("targets", [])}
    expected_ids = list(extracted.get("target_ids", []))

    # Normalize rewrites input: support list under "items"/"rewrites" or dict keyed by item_id
    rew_map: dict[str, dict[str, Any]] = {}
    raw_items = rewrites_payload.get("items") or rewrites_payload.get("rewrites")
    if isinstance(raw_items, list):
        for entry in raw_items:
            tid = str(entry.get("item_id", "")).strip().upper()
            if tid:
                rew_map[tid] = entry
    elif isinstance(raw_items, dict):
        for tid, entry in raw_items.items():
            if isinstance(entry, str):
                rew_map[tid.strip().upper()] = {"item_id": tid.strip().upper(), "rewritten_text": entry}
            elif isinstance(entry, dict):
                rew_map[tid.strip().upper()] = {"item_id": tid.strip().upper(), **entry}

    global_hard_errors: list[str] = []
    global_warnings: list[str] = []

    # 1. Check unnumbered paragraph zero-modification guard
    unnumbered_edits = rewrites_payload.get("unnumbered_edits") or []
    if unnumbered_edits:
        global_hard_errors.append(
            f"unnumbered_scope_violation: {len(unnumbered_edits)} unnumbered paragraph edit(s) detected"
        )
    unnumbered_hashes_in = rewrites_payload.get("unnumbered_paragraph_hashes")
    if isinstance(unnumbered_hashes_in, dict):
        for up in extracted.get("unnumbered_paragraphs", []):
            pidx = str(up["paragraph_index"])
            if pidx in unnumbered_hashes_in and unnumbered_hashes_in[pidx] != up["sha256"]:
                global_hard_errors.append(
                    f"unnumbered_scope_violation: unnumbered paragraph[{pidx}] hash changed"
                )

    # 2. Check extra/unknown target IDs
    extra_ids = sorted(set(rew_map.keys()) - set(expected_ids))
    if extra_ids:
        global_hard_errors.append(f"unexpected_target_ids: {extra_ids} not in extracted targets")

    missing_ids = [tid for tid in expected_ids if tid not in rew_map]
    if missing_ids:
        global_hard_errors.append(f"missing_target_ids: {missing_ids}")

    checklist: list[dict[str, Any]] = []
    pass_count = 0
    fail_count = 0

    for tid in expected_ids:
        t = targets_by_id[tid]
        orig_text = t["clean_text"]
        entry = rew_map.get(tid)
        hard_errors: list[str] = []
        warnings: list[str] = []

        if entry is None:
            fail_count += 1
            checklist.append(
                {
                    "item_id": tid,
                    "action": "missing",
                    "original_text": orig_text,
                    "rewritten_text": "",
                    "highlight_targets": t.get("yellow_highlights") or [h["text"] for h in t.get("highlights", [])],
                    "comment_addressed": False,
                    "numbers_preserved": False,
                    "citations_preserved": False,
                    "status_strength_preserved": False,
                    "direction_exception_preserved": False,
                    "ai_patterns_removed": [],
                    "ai_patterns_remaining": [],
                    "hard_errors": [f"missing_target: {tid} not provided in rewrites"],
                    "warnings": [],
                    "status": "FAIL",
                    "rationale": "",
                    "needs_review": True,
                }
            )
            continue

        rew_text = str(entry.get("rewritten_text", "")).strip()
        action = str(entry.get("action", "rewrite")).strip().lower()
        rationale = str(entry.get("rationale", "")).strip()
        has_comments = bool(t.get("comments"))
        raw_comment_addressed = entry.get("comment_addressed", None)
        if raw_comment_addressed is None:
            comment_addressed: Any = (not has_comments)
        else:
            comment_addressed = raw_comment_addressed

        if not rew_text:
            hard_errors.append("empty_rewritten_text")

        # Drop-in replacement check: no residual [E01] / E01: prefix
        m_prefix = RESIDUAL_PREFIX_RE.match(rew_text)
        if m_prefix:
            hard_errors.append(
                f"residual_target_prefix: rewritten_text starts with '{m_prefix.group(0).strip()}'; "
                "must be 100% drop-in pasteable without target ID prefix"
            )

        # Native Word comment check: must explicitly address attached comments
        if has_comments:
            addressed_ok = (
                (isinstance(comment_addressed, bool) and comment_addressed is True)
                or (isinstance(comment_addressed, str) and bool(comment_addressed.strip()))
            )
            if not addressed_ok or not rationale:
                hard_errors.append(
                    f"word_comment_unaddressed: target has {len(t['comments'])} native Word comment(s); "
                    "must set comment_addressed=true (or response text) and explain response in rationale"
                )

        # Keep-original handling: explicit C01/E01 exemption; never silently coerce unchanged rewrites
        is_identical = rew_text == orig_text.strip()
        is_c01_e01 = (resolved_case_id.upper() == "C01" and tid == "E01")
        editorial_text_combined = " ".join(
            [c.get("text", "") for c in t.get("comments", [])] + list(t.get("brief_notes", []))
        ).lower()
        explicitly_permits_keep = any(h in editorial_text_combined for h in KEEP_PERMIT_HINTS)
        has_mandatory_edit = (
            (bool(t.get("yellow_highlights")) or bool(t.get("comments")) or bool(t.get("brief_notes")))
            and not explicitly_permits_keep
        )

        if is_identical and action != "keep":
            hard_errors.append(
                f"unchanged_rewrite_not_allowed: action='{action}' but rewritten_text is identical to original; "
                "must perform actual rewrite or explicitly justify keep where permitted"
            )
        elif action == "keep":
            if not is_identical:
                hard_errors.append("keep_action_text_mismatch: action='keep' but text differs from original")
            if not rationale or (not is_c01_e01 and len(rationale) < 10):
                hard_errors.append("keep_action_missing_rationale: action='keep' requires specific rationale")
            elif not is_c01_e01:
                if has_mandatory_edit:
                    hard_errors.append(
                        "unjustified_keep_with_edit_mandate: target has active edit mandate "
                        "(yellow highlights or editorial comments) without keep exemption"
                    )
                else:
                    warnings.append("kept_unchanged_verify_justification")

        # Numbers preservation
        orig_nums = extract_numbers(orig_text)
        rew_nums = extract_numbers(rew_text)
        missing_nums = sorted(orig_nums - rew_nums)
        added_nums = sorted(rew_nums - orig_nums)
        numbers_preserved = (len(missing_nums) == 0 and len(added_nums) == 0)
        if missing_nums:
            hard_errors.append(f"numbers_missing: {missing_nums}")
        if added_nums:
            hard_errors.append(f"numbers_fabricated: {added_nums}")

        # Citations preservation
        orig_cites = extract_citations(orig_text)
        rew_cites = extract_citations(rew_text)
        missing_num_cites = sorted(orig_cites["numeric"] - rew_cites["numeric"])
        added_num_cites = sorted(rew_cites["numeric"] - orig_cites["numeric"])
        missing_ay_cites = sorted(orig_cites["author_year"] - rew_cites["author_year"])
        added_ay_cites = sorted(rew_cites["author_year"] - orig_cites["author_year"])
        citations_preserved = not (
            missing_num_cites or added_num_cites or missing_ay_cites or added_ay_cites
        )
        if missing_num_cites or missing_ay_cites:
            hard_errors.append(f"citations_missing: {missing_num_cites + missing_ay_cites}")
        if added_num_cites or added_ay_cites:
            hard_errors.append(f"citations_fabricated: {added_num_cites + added_ay_cites}")

        # Clause-level local binding check (no cross-clause citation/number misattribution)
        binding_ok, binding_errs = check_local_binding(orig_text, rew_text)
        if not binding_ok:
            hard_errors.extend(binding_errs)
            if any("[" in e or "," in e for e in binding_errs):
                citations_preserved = False

        # Status & modality preservation
        status_ok, status_errs = check_status_and_modality(orig_text, rew_text)
        hard_errors.extend(status_errs)

        # Direction & exception preservation
        dir_ok, dir_errs = check_direction_and_exceptions(orig_text, rew_text)
        hard_errors.extend(dir_errs)

        # AI cliché scan (warning only)
        ai_removed, ai_remaining = scan_ai_cliches(orig_text, rew_text)
        if ai_remaining and action != "keep":
            warnings.append(f"ai_cliches_remaining: {ai_remaining}")

        # Guard against accidentally absorbing adjacent unnumbered paragraphs
        for ctx_p in (t.get("context_before", []) + t.get("context_after", [])):
            ctx_clean = ctx_p.strip()
            if len(ctx_clean) >= 40 and ctx_clean in rew_text and ctx_clean not in orig_text:
                hard_errors.append("unnumbered_context_absorbed_into_rewrite")
                break

        item_status = "PASS" if not hard_errors else "FAIL"
        if item_status == "PASS":
            pass_count += 1
        else:
            fail_count += 1

        checklist.append(
            {
                "item_id": tid,
                "action": action,
                "original_text": orig_text,
                "rewritten_text": rew_text,
                "highlight_targets": t.get("yellow_highlights") or [h["text"] for h in t.get("highlights", [])],
                "comment_addressed": comment_addressed,
                "numbers_preserved": numbers_preserved,
                "citations_preserved": citations_preserved,
                "status_strength_preserved": status_ok,
                "direction_exception_preserved": dir_ok,
                "ai_patterns_removed": ai_removed,
                "ai_patterns_remaining": ai_remaining,
                "hard_errors": hard_errors,
                "warnings": warnings,
                "status": item_status,
                "rationale": rationale,
                "needs_review": bool(hard_errors) or bool(entry.get("needs_review", False)),
            }
        )

    overall_status = "PASS" if (not global_hard_errors and fail_count == 0) else "FAIL"
    return {
        "case_id": resolved_case_id,
        "overall_status": overall_status,
        "global_hard_errors": global_hard_errors,
        "global_warnings": global_warnings,
        "summary": {
            "total_targets": len(expected_ids),
            "passed": pass_count,
            "failed": fail_count,
            "warnings_count": len(global_warnings) + sum(len(c["warnings"]) for c in checklist),
            "hard_errors_count": len(global_hard_errors) + sum(len(c["hard_errors"]) for c in checklist),
            "unnumbered_locked_count": len(extracted.get("unnumbered_paragraphs", [])),
            "unnumbered_modified": len(unnumbered_edits),
        },
        "checklist": checklist,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Deterministic fidelity audit for W02 rewrites.")
    parser.add_argument("--extracted", required=True, help="Path to docx_extracted.json")
    parser.add_argument("--rewrites", required=True, help="Path to candidate rewrites.json")
    parser.add_argument("--out", required=True, help="Output fidelity_audit.json path")
    parser.add_argument("--case-id", default=None, help="Override case_id (e.g. C01)")
    parser.add_argument("--strict", action="store_true", help="Exit with code 1 if overall_status == FAIL")
    args = parser.parse_args()

    extracted = json.loads(Path(args.extracted).read_text(encoding="utf-8"))
    rewrites = json.loads(Path(args.rewrites).read_text(encoding="utf-8"))

    report = audit_fidelity(extracted, rewrites, case_id=args.case_id)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")

    s = report["summary"]
    print(
        f"[audit_fidelity] {report['overall_status']} | case={report['case_id']} | "
        f"passed={s['passed']}/{s['total_targets']} | hard_errors={s['hard_errors_count']} | "
        f"warnings={s['warnings_count']}",
        file=sys.stderr,
    )
    if report["overall_status"] == "FAIL":
        for err in report["global_hard_errors"]:
            print(f"  [GLOBAL FAIL] {err}", file=sys.stderr)
        for item in report["checklist"]:
            if item["status"] == "FAIL":
                print(f"  [{item['item_id']} FAIL] {'; '.join(item['hard_errors'])}", file=sys.stderr)
        if args.strict:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
