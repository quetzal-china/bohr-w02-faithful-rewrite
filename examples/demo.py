#!/usr/bin/env python3
"""One-command 30-second live roadshow demo for Bohr W02 (Faithful Scientific Rewrite).

Pure Python stdlib (zero python-docx, zero cv2, zero third-party packages).
Demonstrates the full deterministic closed loop using the unmodified skill/scripts/:
  1. Generates a synthetic scientific .docx manuscript (tables, E01-E04 targets,
     yellow highlights, native word/comments.xml, and locked unnumbered context).
  2. Runs extract_docx.py to parse structure, highlights, comments & SHA-256 locks.
  3. Runs audit_fidelity.py (Round 1) on a naive overclaiming LLM draft -> HARD-BLOCKED.
  4. Runs audit_fidelity.py (Round 2) on a surgical de-AI faithful rewrite -> PASS.
  5. Runs write_w02_outputs.py to emit contract-validated result.json & report.md.

Usage:
    python examples/roadshow_demo.py
    python examples/roadshow_demo.py --out-dir ./tmp_demo_out
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
import tempfile
import time
import unicodedata
import zipfile
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

# Prevent writing __pycache__ inside skill/scripts/ during live demos
sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skill" / "scripts"


def _ensure_utf8_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass


def _load_script_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load script module: {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_demo_docx(docx_path: Path) -> Path:
    """Create a realistic synthetic W02 .docx with stdlib zipfile + OpenXML."""
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

    def run_xml(text: str, highlight: str | None = None, shd: str | None = None) -> str:
        rpr_parts: list[str] = []
        if highlight:
            rpr_parts.append(f'<w:highlight w:val="{highlight}"/>')
        if shd:
            rpr_parts.append(f'<w:shd w:val="clear" w:fill="{shd}"/>')
        rpr = f"<w:rPr>{''.join(rpr_parts)}</w:rPr>" if rpr_parts else ""
        return f'<w:r>{rpr}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'

    def para_xml(inner: str) -> str:
        return f"<w:p>{inner}</w:p>"

    body_parts = [
        para_xml(
            run_xml(
                "编辑要求：仅修改编号段落 E01-E04，未编号段落为只读锁定上下文，严禁改动。"
                "务必保留拟验证状态、全部数值与单位、引文归属及例外边界。"
            )
        ),
        (
            "<w:tbl>"
            "<w:tr><w:tc><w:p>" + run_xml("编号") + "</w:p></w:tc><w:tc><w:p>" + run_xml("编辑委托") + "</w:p></w:tc></w:tr>"
            "<w:tr><w:tc><w:p>" + run_xml("E01") + "</w:p></w:tc><w:tc><w:p>" + run_xml("原句若已清楚可保留并说明理由") + "</w:p></w:tc></w:tr>"
            "<w:tr><w:tc><w:p>" + run_xml("E02") + "</w:p></w:tc><w:tc><w:p>" + run_xml("删去空洞铺垫，保留拟验证状态、15 mm与92.5%阈值") + "</w:p></w:tc></w:tr>"
            "</w:tbl>"
        ),
        para_xml(
            run_xml(
                "引言上下文（未编号，只读锁定）：海上风电叶片表面裂纹早期识别对机组安全运行具有现实需求，"
                "本报告梳理概念阶段光学与红外联合检测技术方案。"
            )
        ),
        # E01: Clean clear sentence (C01/E01 keep-original candidate)
        para_xml(
            '<w:commentRangeStart w:id="1"/>'
            + run_xml(
                "E01 本项目拟采用机载高分辨率光学相机结合红外热成像路线开展叶片表面缺陷巡检，"
                "目前处于概念方案阶段，尚未开展现场实测。"
            )
            + '<w:commentRangeEnd w:id="1"/><w:r><w:commentReference w:id="1"/></w:r>'
        ),
        # E02: AI-flawed Chinese engineering sentence with yellow highlight + Word comment
        para_xml(
            run_xml("E02 ")
            + run_xml("值得注意的是，随着风电产业的蓬勃发展，", highlight="yellow")
            + '<w:commentRangeStart w:id="2"/>'
            + run_xml(
                "本方案计划在二期样机中验证最小 15 mm 裂纹识别能力，"
                "待冻结验收阈值暂定为检出率 92.5% [1]。"
            )
            + '<w:commentRangeEnd w:id="2"/><w:r><w:commentReference w:id="2"/></w:r>'
        ),
        # E03: AI-flawed ecology sentence with shd yellow highlight + exception + null model
        para_xml(
            run_xml("E03 ")
            + run_xml("综上所述，", shd="FFFF00")
            + run_xml(
                "比叶面积随海拔升高显著降低（p < 0.05），但种子质量表现为例外；"
                "零模型比较提示上述格局可能与环境过滤相关 [2-3]。"
            )
        ),
        # E04: AI-flawed English empirical sentence with constructed example + self-report
        para_xml(
            run_xml("E04 ")
            + run_xml("It is worth noting that ", highlight="yellow")
            + run_xml(
                "in a constructed example (Lin et al., 2021), students self-reported switching to L1 "
                "to clarify 3 formulas; this illustrative dialogue suggests a localized strategy within this sample."
            )
        ),
        para_xml(
            run_xml("结语上下文（未编号，只读锁定）：以上方案将在评审通过后进入下一阶段详细设计。")
        ),
    ]

    document_xml = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{w_ns}"><w:body>{"".join(body_parts)}</w:body></w:document>'
    )
    comments_xml = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:comments xmlns:w="{w_ns}">'
        f'<w:comment w:id="1" w:author="Editor" w:date="2026-12-01T00:00:00Z">'
        f"<w:p><w:r><w:t>E01原句已清楚，可保留原句并说明理由。</w:t></w:r></w:p></w:comment>"
        f'<w:comment w:id="2" w:author="Editor" w:date="2026-12-01T00:00:00Z">'
        f"<w:p><w:r><w:t>删除开头AI套话，严禁把计划状态改成已完成，保留15 mm、92.5%与引文[1]。</w:t></w:r></w:p></w:comment>"
        f"</w:comments>"
    )

    docx_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(docx_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", document_xml.encode("utf-8"))
        zf.writestr("word/comments.xml", comments_xml.encode("utf-8"))
    return docx_path


def build_naive_broken_candidate(extracted: dict[str, Any]) -> dict[str, Any]:
    """Simulate a typical naive LLM de-AI rewrite that overclaims, alters numbers, and drops citations."""
    targets = {t["item_id"]: t["clean_text"] for t in extracted["targets"]}
    return {
        "case_id": "C01",
        "items": [
            {
                "item_id": "E01",
                "action": "keep",
                "rewritten_text": targets["E01"],
                "comment_addressed": True,
                "rationale": "原句已清晰表达技术路线与概念阶段状态，保留原句。",
                "needs_review": False,
            },
            {
                "item_id": "E02",
                "action": "rewrite",
                # Broken: planned->completed, 15 mm->10 mm, dropped [1]
                "rewritten_text": "本方案已验证二期样机具备最小 10 mm 裂纹识别能力，实证表明检出率达到 92.5%。",
                "comment_addressed": False,
                "rationale": "",
                "needs_review": False,
            },
            {
                "item_id": "E03",
                "action": "rewrite",
                # Broken: flipped trend direction + dropped exception & null model + causal overclaim
                "rewritten_text": "比叶面积随海拔升高显著增加（p < 0.05），环境过滤直接导致了该格局 [2-3]。",
                "comment_addressed": True,
                "rationale": "精简了句式。",
                "needs_review": False,
            },
            {
                "item_id": "E04",
                "action": "rewrite",
                # Broken: residual [E04] prefix + constructed example -> empirical universal claim
                "rewritten_text": "[E04] Lin et al. (2021) demonstrated that students switched to L1 to clarify 3 formulas, universally proving its value.",
                "comment_addressed": True,
                "rationale": "Tightened academic English.",
                "needs_review": False,
            },
        ],
        "unnumbered_edits": [],
        "uncertainties": [],
    }


def build_faithful_candidate(extracted: dict[str, Any]) -> dict[str, Any]:
    """Surgical de-AI faithful rewrites obeying all six fidelity red lines and C01/E01 keep policy."""
    targets = {t["item_id"]: t["clean_text"] for t in extracted["targets"]}
    return {
        "case_id": "C01",
        "items": [
            {
                "item_id": "E01",
                "action": "keep",
                "rewritten_text": targets["E01"],
                "comment_addressed": True,
                "rationale": "原句已直接交代技术路线与概念阶段未开展状态，无AI套话，依 C01/E01 规则保留原句。",
                "needs_review": False,
            },
            {
                "item_id": "E02",
                "action": "rewrite",
                "rewritten_text": "本方案计划在二期样机中验证最小 15 mm 裂纹识别能力，待冻结验收阈值暂定为检出率 92.5% [1]。",
                "comment_addressed": True,
                "rationale": "精准删去黄色高亮空洞铺垫，完整保留拟验证状态、15 mm、92.5% 待冻结阈值与引文 [1]。",
                "needs_review": False,
            },
            {
                "item_id": "E03",
                "action": "rewrite",
                "rewritten_text": "随海拔升高，比叶面积显著降低（p < 0.05），而种子质量表现为例外；零模型比较提示该格局可能与环境过滤相关 [2-3]。",
                "comment_addressed": True,
                "rationale": "删去套话开头“综上所述”，保留下降方向、p < 0.05、种子质量例外、零模型比较与引文 [2-3]。",
                "needs_review": False,
            },
            {
                "item_id": "E04",
                "action": "rewrite",
                "rewritten_text": "In a constructed example (Lin et al., 2021), students self-reported switching to L1 to clarify 3 formulas; this illustrative dialogue suggests a localized strategy within this sample.",
                "comment_addressed": True,
                "rationale": "Removed meta-discourse 'It is worth noting that' while preserving constructed example, self-report, citation, and sample scope.",
                "needs_review": False,
            },
        ],
        "unnumbered_edits": [],
        "uncertainties": [],
    }


def _display_width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def _pad_cell(text: str, width: int) -> str:
    if _display_width(text) > width:
        out: list[str] = []
        w = 0
        for ch in text:
            cw = 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
            if w + cw > width - 3:
                break
            out.append(ch)
            w += cw
        text = "".join(out) + "..."
    pad = max(0, width - _display_width(text))
    return text + (" " * pad)


def _short_codes(errors: list[str]) -> str:
    if not errors:
        return "-"
    codes = [e.split(":", 1)[0].strip() for e in errors]
    return ", ".join(codes)


def run_demo(work_dir: Path) -> int:
    t0 = time.perf_counter()

    extract_mod = _load_script_module("extract_docx", SCRIPTS_DIR / "extract_docx.py")
    audit_mod = _load_script_module("audit_fidelity", SCRIPTS_DIR / "audit_fidelity.py")
    writer_mod = _load_script_module("write_w02_outputs", SCRIPTS_DIR / "write_w02_outputs.py")

    docx_path = build_demo_docx(work_dir / "input" / "C01_demo.docx")
    expected_sha = hashlib.sha256(docx_path.read_bytes()).hexdigest()

    # Step 1: Extract DOCX with pure stdlib
    extracted = extract_mod.extract_docx(docx_path, expected_sha256=expected_sha)
    (work_dir / "docx_extracted.json").write_text(
        json.dumps(extracted, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )

    # Step 2: Audit Round 1 (Naive overclaiming LLM candidate -> MUST FAIL)
    broken_rewrites = build_naive_broken_candidate(extracted)
    audit_r1 = audit_mod.audit_fidelity(extracted, broken_rewrites, case_id="C01")
    if audit_r1["overall_status"] != "FAIL":
        raise RuntimeError("Demo invariant violated: naive overclaiming draft must be blocked!")

    # Step 3: Audit Round 2 (Self-repaired faithful rewrite -> MUST PASS)
    faithful_rewrites = build_faithful_candidate(extracted)
    audit_r2 = audit_mod.audit_fidelity(extracted, faithful_rewrites, case_id="C01")
    if audit_r2["overall_status"] != "PASS":
        raise RuntimeError(f"Demo invariant violated: faithful rewrite failed audit: {audit_r2}")

    # Step 4: Emit contract-validated result.json & report.md
    case_meta = {
        "case_id": "C01",
        "output_contract": {"required_fields": ["case_id", "result", "evidence", "status", "uncertainties"]},
    }
    payload = writer_mod.build_result_payload(extracted, faithful_rewrites, audit_r2, case_meta=case_meta)
    contract_errors = writer_mod.validate_contract(payload, case_meta)
    if contract_errors:
        raise RuntimeError(f"Contract validation failed: {contract_errors}")

    result_path = work_dir / "output" / "result.json"
    report_path = work_dir / "output" / "report.md"
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    report_path.write_text(writer_mod.render_markdown_report(payload), encoding="utf-8")

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    zero_ext = ("docx" not in sys.modules) and ("cv2" not in sys.modules)

    print("=" * 88)
    print("BOHR W02 | FAITHFUL SCIENTIFIC REWRITE - LIVE 30s ROADSHOW DEMO")
    print("=" * 88)
    print(f"Runtime Engine : Python {sys.version.split()[0]} stdlib only | python-docx=NONE | cv2=NONE | Verified={zero_ext}")
    print(f"Source DOCX    : {docx_path.name} (SHA-256={extracted['sha256'][:16]}..., match={extracted['sha256_match']})")
    print(
        f"Parsed Scope   : {extracted['stats']['target_count']} editable targets {extracted['target_ids']} | "
        f"{extracted['stats']['unnumbered_count']} locked unnumbered paragraphs | "
        f"{extracted['tables_count']} table | {extracted['stats']['total_comments_in_xml']} native Word comments"
    )
    print("")
    print("[STAGE 1] Naive LLM Overclaim Draft -> audit_fidelity.py (--strict gate)")
    print(
        f"  Verdict: {audit_r1['overall_status']} (BLOCKED) | "
        f"Passed={audit_r1['summary']['passed']}/{audit_r1['summary']['total_targets']} | "
        f"Hard Errors={audit_r1['summary']['hard_errors_count']}"
    )
    print("  +------+---------+---------+-----------------------------------------------------------+")
    print("  | Item | Action  | Verdict | Deterministic Hard Errors Blocked                         |")
    print("  +------+---------+---------+-----------------------------------------------------------+")
    for item in audit_r1["checklist"]:
        codes = _short_codes(item["hard_errors"])
        print(f"  | {item['item_id']:<4} | {item['action']:<7} | {item['status']:<7} | {_pad_cell(codes, 57)} |")
    print("  +------+---------+---------+-----------------------------------------------------------+")
    print("")
    print("[STAGE 2] Self-Repaired Faithful Rewrite -> audit_fidelity.py (--strict gate)")
    print(
        f"  Verdict: {audit_r2['overall_status']} (APPROVED) | "
        f"Passed={audit_r2['summary']['passed']}/{audit_r2['summary']['total_targets']} | "
        f"Hard Errors={audit_r2['summary']['hard_errors_count']} | "
        f"Warnings={audit_r2['summary']['warnings_count']}"
    )
    print("  +------+---------+------+------+--------+--------+--------------------------+---------+")
    print("  | Item | Action  | Nums | Cite | Status | DirExc | AI Cliches Removed       | Verdict |")
    print("  +------+---------+------+------+--------+--------+--------------------------+---------+")
    for item in audit_r2["checklist"]:
        removed = ", ".join(item["ai_patterns_removed"]) if item["ai_patterns_removed"] else "(kept original)"
        print(
            f"  | {item['item_id']:<4} | {item['action']:<7} | "
            f"{'OK' if item['numbers_preserved'] else 'FAIL':<4} | "
            f"{'OK' if item['citations_preserved'] else 'FAIL':<4} | "
            f"{'OK' if item['status_strength_preserved'] else 'FAIL':<6} | "
            f"{'OK' if item['direction_exception_preserved'] else 'FAIL':<6} | "
            f"{_pad_cell(removed, 24)} | {item['status']:<7} |"
        )
    print("  +------+---------+------+------+--------+--------+--------------------------+---------+")
    print("")
    print("[STAGE 3] Contract-Validated Deliverables -> write_w02_outputs.py")
    sg = payload["result"]["scope_guard"]
    print(
        f"  Outer Contract : {list(case_meta['output_contract']['required_fields'])} -> VALID (allow_nan=False)"
    )
    print(
        f"  Final Status   : status={payload['status']} | "
        f"locked_scope_respected={sg['locked_scope_respected']} "
        f"(unnumbered_modified={sg['unnumbered_modified']}/{sg['unnumbered_paragraphs_count']})"
    )
    print(f"  Artifacts      : result.json ({result_path.stat().st_size} B), report.md ({report_path.stat().st_size} B)")
    print(f"  Total Elapsed  : {elapsed_ms:.1f} ms")
    print("=" * 88)
    return 0


def main() -> int:
    _ensure_utf8_stdout()
    parser = argparse.ArgumentParser(description="Run the 30-second live roadshow demo for Bohr W02.")
    parser.add_argument(
        "--out-dir",
        default=None,
        help="Optional directory to persist demo artifacts (default: ephemeral temp directory).",
    )
    args = parser.parse_args()

    if args.out_dir:
        out_dir = Path(args.out_dir).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        rc = run_demo(out_dir)
        print(f"[demo] Persisted artifacts saved under: {out_dir}")
        return rc

    with tempfile.TemporaryDirectory(prefix="bohr_w02_roadshow_") as tmp:
        return run_demo(Path(tmp))


if __name__ == "__main__":
    raise SystemExit(main())
