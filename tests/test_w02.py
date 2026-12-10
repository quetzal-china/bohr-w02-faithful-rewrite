#!/usr/bin/env python3
"""End-to-end & regression tests for W02 Faithful Scientific Rewriting Skill."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import zipfile
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import pytest

W02_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = W02_ROOT / "skill" / "scripts"
TOOLS_DIR = W02_ROOT / "tools"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


extract_mod = _load_module("extract_docx", SCRIPTS_DIR / "extract_docx.py")
audit_mod = _load_module("audit_fidelity", SCRIPTS_DIR / "audit_fidelity.py")
writer_mod = _load_module("write_w02_outputs", SCRIPTS_DIR / "write_w02_outputs.py")
pack_mod = _load_module("pack_check", TOOLS_DIR / "pack_check.py")


def build_synthetic_docx(path: Path) -> Path:
    """Create a realistic W02 .docx with body, table, E01-E08, yellow highlights, and native comments."""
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
        para_xml(run_xml("编辑要求：仅修改编号段落 E01-E08，未编号段落为只读上下文，绝不改动。保留待验证状态、验收阈值与引文归属。")),
        # Instruction table
        (
            "<w:tbl>"
            "<w:tr><w:tc><w:p>" + run_xml("编号") + "</w:p></w:tc><w:tc><w:p>" + run_xml("编辑委托") + "</w:p></w:tc></w:tr>"
            "<w:tr><w:tc><w:p>" + run_xml("E01") + "</w:p></w:tc><w:tc><w:p>" + run_xml("原句若已清楚可保留并说明理由") + "</w:p></w:tc></w:tr>"
            "<w:tr><w:tc><w:p>" + run_xml("E02") + "</w:p></w:tc><w:tc><w:p>" + run_xml("删去空洞铺垫，保留拟验证状态与15 mm指标") + "</w:p></w:tc></w:tr>"
            "</w:tbl>"
        ),
        # Unnumbered context paragraph
        para_xml(run_xml("引言上下文（未编号，只读锁定）：风电叶片表面裂纹早期识别对海上机组安全运行具有现实需求，本报告梳理概念阶段检测方案。")),
        # E01 - already clear (C01/E01 keep-original candidate)
        para_xml(
            '<w:commentRangeStart w:id="1"/>'
            + run_xml("E01 本项目拟采用机载高分辨率光学相机结合红外热成像路线开展叶片表面缺陷巡检，目前处于概念方案阶段，尚未开展现场实测。")
            + '<w:commentRangeEnd w:id="1"/><w:r><w:commentReference w:id="1"/></w:r>'
        ),
        # E02 - AI boilerplate + planned status + number/unit + yellow highlight
        para_xml(
            run_xml("E02 ")
            + run_xml("值得注意的是，随着风电产业的蓬勃发展，", highlight="yellow")
            + '<w:commentRangeStart w:id="2"/>'
            + run_xml("本方案计划在二期样机中验证最小 15 mm 裂纹识别能力，待冻结验收阈值暂定为检出率 92.5% [1]。")
            + '<w:commentRangeEnd w:id="2"/><w:r><w:commentReference w:id="2"/></w:r>'
        ),
        # E03 - Ecology style: trait direction + seed mass exception + null model + shd yellow
        para_xml(
            run_xml("E03 ")
            + run_xml("综上所述，", shd="FFFF00")
            + run_xml("比叶面积随海拔升高显著降低（p < 0.05），但种子质量表现为例外；零模型比较提示上述格局可能与环境过滤相关 [2-3]。")
        ),
        # E04 - English constructed example + self-report + author-year citation
        para_xml(
            run_xml("E04 ")
            + run_xml("It is worth noting that ", highlight="yellow")
            + run_xml("in a constructed example (Lin et al., 2021), students self-reported switching to L1 to clarify 3 formulas; this illustrative dialogue suggests a localized strategy within this sample.")
        ),
        # E05 - Redundant phrasing + numbers + citation
        para_xml(
            run_xml("E05 ")
            + run_xml("毋庸置疑，", highlight="yellow")
            + run_xml("拟于 2026 年开展 3 组对照试验，评估风速 8 m/s 条件下红外信噪比是否满足 20 dB 要求 [4]。")
        ),
        # E06 - Hedging + correlation
        para_xml(
            run_xml("E06 ")
            + run_xml("显而易见，", highlight="yellow")
            + run_xml("表观湿度变化与红外对比度波动相关，提示环境参数可能影响识别稳定性（张华等，2023）。")
        ),
        # E07 - Stage order + pending validation
        para_xml(
            run_xml("E07 ")
            + run_xml("总而言之，", highlight="yellow")
            + run_xml("一期先完成地面静态标定，二期再开展外场悬停测试，具体误差上限待验证后冻结。")
        ),
        # E08 - English hedging + narrative citation
        para_xml(
            run_xml("E08 ")
            + run_xml("This multifaceted framework delves into ", highlight="yellow")
            + run_xml("how Wang (2022) describes turn-taking in 2 EMI seminars, though findings remain limited to small-group discussions.")
        ),
        # Unnumbered closing paragraph
        para_xml(run_xml("结语上下文（未编号，只读锁定）：以上方案将在评审通过后进入下一阶段详细设计。")),
    ]

    document_xml = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{w_ns}"><w:body>{"".join(body_parts)}</w:body></w:document>'
    )

    comments_xml = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:comments xmlns:w="{w_ns}">'
        f'<w:comment w:id="1" w:author="Editor" w:date="2026-01-01T00:00:00Z">'
        f'<w:p><w:r><w:t>E01若已清楚可保留原句并说明理由。</w:t></w:r></w:p></w:comment>'
        f'<w:comment w:id="2" w:author="Editor" w:date="2026-01-01T00:00:00Z">'
        f'<w:p><w:r><w:t>压缩开头套话，务必保留计划状态、15 mm与92.5%待冻结阈值。</w:t></w:r></w:p></w:comment>'
        f"</w:comments>"
    )

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", document_xml.encode("utf-8"))
        zf.writestr("word/comments.xml", comments_xml.encode("utf-8"))
    return path


def _make_good_rewrites(extracted: dict[str, Any]) -> dict[str, Any]:
    targets = {t["item_id"]: t["clean_text"] for t in extracted["targets"]}
    return {
        "case_id": "C01",
        "items": [
            {
                "item_id": "E01",
                "action": "keep",
                "rewritten_text": targets["E01"],
                "comment_addressed": True,
                "rationale": "原句已直接交代技术路线与概念阶段未开展状态，表达清晰无冗余，按 C01/E01 规则保留原句。",
                "needs_review": False,
            },
            {
                "item_id": "E02",
                "action": "rewrite",
                "rewritten_text": "本方案计划在二期样机中验证最小 15 mm 裂纹识别能力，待冻结验收阈值暂定为检出率 92.5% [1]。",
                "comment_addressed": True,
                "rationale": "删去空洞背景铺垫，完整保留计划状态、15 mm 与 92.5% 待冻结阈值及引文 [1]。",
                "needs_review": False,
            },
            {
                "item_id": "E03",
                "action": "rewrite",
                "rewritten_text": "随海拔升高，比叶面积显著降低（p < 0.05），而种子质量表现为例外；零模型比较提示该格局可能与环境过滤相关 [2, 3]。",
                "comment_addressed": True,
                "rationale": "去除套话开头，保留比叶面积下降方向、p < 0.05、种子质量例外、零模型比较及引文 [2-3]。",
                "needs_review": False,
            },
            {
                "item_id": "E04",
                "action": "rewrite",
                "rewritten_text": "In a constructed example (Lin et al., 2021), students self-reported switching to L1 to clarify 3 formulas; this illustrative dialogue suggests a localized strategy within this sample.",
                "comment_addressed": True,
                "rationale": "Removed meta-discourse 'It is worth noting that' while preserving constructed example status, self-report, citation, and sample boundary.",
                "needs_review": False,
            },
            {
                "item_id": "E05",
                "action": "rewrite",
                "rewritten_text": "团队拟于 2026 年开展 3 组对照试验，评估 8 m/s 风速条件下红外信噪比能否达到 20 dB 要求 [4]。",
                "comment_addressed": True,
                "rationale": "去除冗余副词，保留计划状态及全部数值与引文 [4]。",
                "needs_review": False,
            },
            {
                "item_id": "E06",
                "action": "rewrite",
                "rewritten_text": "表观湿度变化与红外对比度波动相关，提示环境参数可能影响识别稳定性（张华等，2023）。",
                "comment_addressed": True,
                "rationale": "删去套话“显而易见”，保持相关描述与谨慎情态及中文引文归属。",
                "needs_review": False,
            },
            {
                "item_id": "E07",
                "action": "rewrite",
                "rewritten_text": "实施上先在一期完成地面静态标定，再于二期开展外场悬停测试，具体误差上限待验证后冻结。",
                "comment_addressed": True,
                "rationale": "去除“总而言之”，清晰保留一期/二期顺序与待验证冻结状态。",
                "needs_review": False,
            },
            {
                "item_id": "E08",
                "action": "rewrite",
                "rewritten_text": "Wang (2022) describes turn-taking in 2 EMI seminars, though these findings remain limited to small-group discussions.",
                "comment_addressed": True,
                "rationale": "Eliminated AI buzzwords ('multifaceted', 'delves into') while preserving narrative citation, count (2), and scope boundary.",
                "needs_review": False,
            },
        ],
        "unnumbered_edits": [],
        "uncertainties": [],
    }


def test_end_to_end_pipeline(tmp_path: Path) -> None:
    docx_path = build_synthetic_docx(tmp_path / "C01_synth.docx")
    expected_sha = hashlib.sha256(docx_path.read_bytes()).hexdigest()

    extracted = extract_mod.extract_docx(docx_path, expected_sha256=expected_sha)
    assert extracted["sha256_match"] is True
    assert extracted["target_ids"] == ["E01", "E02", "E03", "E04", "E05", "E06", "E07", "E08"]
    assert extracted["stats"]["unnumbered_count"] >= 2
    assert extracted["tables_count"] == 1

    # Verify yellow highlight (both w:highlight and w:shd FFFF00) & comments extracted
    by_id = {t["item_id"]: t for t in extracted["targets"]}
    assert any("值得注意的是" in h for h in by_id["E02"]["yellow_highlights"])
    assert any("综上所述" in h for h in by_id["E03"]["yellow_highlights"])
    assert len(by_id["E01"]["comments"]) == 1
    assert "保留原句" in by_id["E01"]["comments"][0]["text"]
    assert len(by_id["E02"]["comments"]) == 1
    assert len(by_id["E01"]["brief_notes"]) >= 1

    # Audit good rewrites
    rewrites = _make_good_rewrites(extracted)
    audit = audit_mod.audit_fidelity(extracted, rewrites, case_id="C01")
    assert audit["overall_status"] == "PASS", audit
    assert audit["summary"]["passed"] == 8
    assert audit["summary"]["failed"] == 0

    # Verify E01 keep-original passed cleanly without warning on C01
    e01_check = next(c for c in audit["checklist"] if c["item_id"] == "E01")
    assert e01_check["action"] == "keep"
    assert e01_check["status"] == "PASS"
    assert not e01_check["warnings"]

    # Write final deliverables & validate contract
    case_meta = {
        "case_id": "C01",
        "output_contract": {"required_fields": ["case_id", "result", "evidence", "status", "uncertainties"]},
    }
    payload = writer_mod.build_result_payload(extracted, rewrites, audit, case_meta=case_meta)
    assert writer_mod.validate_contract(payload, case_meta) == []
    assert payload["case_id"] == "C01"
    assert payload["status"] == "success"
    assert payload["result"]["scope_guard"]["locked_scope_respected"] is True
    assert len(payload["result"]["replacements"]) == 8
    assert len(payload["result"]["fidelity_checklist"]) == 8

    # Ensure strict JSON without NaN
    dumped = json.dumps(payload, ensure_ascii=False, allow_nan=False)
    assert json.loads(dumped)["case_id"] == "C01"

    md = writer_mod.render_markdown_report(payload)
    assert "## 1. 逐段可直接替换稿" in md
    assert "## 2. 保真核对表" in md


def test_catch_number_and_citation_tampering(tmp_path: Path) -> None:
    docx_path = build_synthetic_docx(tmp_path / "C01_num.docx")
    extracted = extract_mod.extract_docx(docx_path)
    rewrites = _make_good_rewrites(extracted)

    # Tamper E02: change 15 mm -> 10 mm and drop [1]
    for item in rewrites["items"]:
        if item["item_id"] == "E02":
            item["rewritten_text"] = "本方案计划在二期样机中验证最小 10 mm 裂纹识别能力，待冻结验收阈值暂定为检出率 92.5%。"

    audit = audit_mod.audit_fidelity(extracted, rewrites, case_id="C01")
    assert audit["overall_status"] == "FAIL"
    e02 = next(c for c in audit["checklist"] if c["item_id"] == "E02")
    assert e02["numbers_preserved"] is False
    assert e02["citations_preserved"] is False
    assert any("numbers_missing" in e for e in e02["hard_errors"])
    assert any("citations_missing" in e for e in e02["hard_errors"])


def test_catch_planned_to_completed_status_drift(tmp_path: Path) -> None:
    docx_path = build_synthetic_docx(tmp_path / "C01_drift.docx")
    extracted = extract_mod.extract_docx(docx_path)
    rewrites = _make_good_rewrites(extracted)

    # E02: turn planned verification into completed proven study
    for item in rewrites["items"]:
        if item["item_id"] == "E02":
            item["rewritten_text"] = "本方案已验证二期样机具备最小 15 mm 裂纹识别能力，实证表明检出率达到 92.5% [1]。"
        # E04: turn constructed example into empirical proof
        if item["item_id"] == "E04":
            item["rewritten_text"] = "Lin et al. (2021) demonstrated that students switched to L1 to clarify 3 formulas, universally proving its value."

    audit = audit_mod.audit_fidelity(extracted, rewrites, case_id="C01")
    assert audit["overall_status"] == "FAIL"
    e02 = next(c for c in audit["checklist"] if c["item_id"] == "E02")
    e04 = next(c for c in audit["checklist"] if c["item_id"] == "E04")
    assert e02["status_strength_preserved"] is False
    assert any("status_drift_planned_to_completed" in e for e in e02["hard_errors"])
    assert e04["status_strength_preserved"] is False
    assert any("status_drift_example" in e or "modality_drift_overclaim" in e for e in e04["hard_errors"])


def test_catch_direction_flip_and_exception_drop(tmp_path: Path) -> None:
    docx_path = build_synthetic_docx(tmp_path / "C02_dir.docx")
    extracted = extract_mod.extract_docx(docx_path)
    rewrites = _make_good_rewrites(extracted)

    for item in rewrites["items"]:
        if item["item_id"] == "E03":
            # Flip 降低 -> 升高 and drop 零模型 / 例外
            item["rewritten_text"] = "比叶面积随海拔升高显著增加（p < 0.05），环境过滤直接导致该分布格局 [2-3]。"

    audit = audit_mod.audit_fidelity(extracted, rewrites, case_id="C02")
    assert audit["overall_status"] == "FAIL"
    e03 = next(c for c in audit["checklist"] if c["item_id"] == "E03")
    assert e03["direction_exception_preserved"] is False
    assert any("exception_or_null_model_dropped" in e for e in e03["hard_errors"])


def test_catch_unnumbered_paragraph_modification(tmp_path: Path) -> None:
    docx_path = build_synthetic_docx(tmp_path / "C01_scope.docx")
    extracted = extract_mod.extract_docx(docx_path)
    rewrites = _make_good_rewrites(extracted)
    rewrites["unnumbered_edits"] = [{"paragraph_index": 1, "reason": "accidental edit"}]

    audit = audit_mod.audit_fidelity(extracted, rewrites, case_id="C01")
    assert audit["overall_status"] == "FAIL"
    assert any("unnumbered_scope_violation" in e for e in audit["global_hard_errors"])

    payload = writer_mod.build_result_payload(extracted, rewrites, audit)
    assert payload["result"]["scope_guard"]["locked_scope_respected"] is False
    assert payload["status"] == "partial"


def test_zero_external_dependencies_regression(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verify all scripts work even when cv2 and docx are explicitly blocked."""
    monkeypatch.setitem(sys.modules, "cv2", None)
    monkeypatch.setitem(sys.modules, "docx", None)

    docx_path = build_synthetic_docx(tmp_path / "C01_zero_dep.docx")
    extracted = extract_mod.extract_docx(docx_path)
    rewrites = _make_good_rewrites(extracted)
    audit = audit_mod.audit_fidelity(extracted, rewrites, case_id="C01")
    assert audit["overall_status"] == "PASS"


def test_pack_check_passes() -> None:
    errors = pack_mod.check_skill_pack(W02_ROOT / "skill")
    assert errors == [], f"pack_check errors: {errors}"


def test_cli_pipeline_subprocess(tmp_path: Path) -> None:
    """Verify exact CLI commands documented in SKILL.md execute cleanly end-to-end."""
    import os
    import subprocess

    docx_path = build_synthetic_docx(tmp_path / "C01_cli.docx")
    expected_sha = hashlib.sha256(docx_path.read_bytes()).hexdigest()
    extracted_path = tmp_path / "docx_extracted.json"
    summary_path = tmp_path / "docx_summary.txt"
    rewrites_path = tmp_path / "rewrites.json"
    audit_path = tmp_path / "fidelity_audit.json"
    result_path = tmp_path / "result.json"
    report_path = tmp_path / "report.md"

    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}

    # Step 1: extract_docx.py
    r1 = subprocess.run(
        [
            sys.executable, str(SCRIPTS_DIR / "extract_docx.py"),
            "--docx", str(docx_path),
            "--expected-sha256", expected_sha,
            "--out", str(extracted_path),
            "--summary-out", str(summary_path),
        ],
        env=env, capture_output=True, text=True, check=False,
    )
    assert r1.returncode == 0, r1.stderr
    assert extracted_path.is_file() and summary_path.is_file()

    # Step 2: write candidate rewrites.json
    extracted = json.loads(extracted_path.read_text(encoding="utf-8"))
    rewrites_path.write_text(
        json.dumps(_make_good_rewrites(extracted), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # Step 3: audit_fidelity.py --strict
    r3 = subprocess.run(
        [
            sys.executable, str(SCRIPTS_DIR / "audit_fidelity.py"),
            "--extracted", str(extracted_path),
            "--rewrites", str(rewrites_path),
            "--case-id", "C01",
            "--out", str(audit_path),
            "--strict",
        ],
        env=env, capture_output=True, text=True, check=False,
    )
    assert r3.returncode == 0, r3.stderr

    # Step 5: write_w02_outputs.py
    r5 = subprocess.run(
        [
            sys.executable, str(SCRIPTS_DIR / "write_w02_outputs.py"),
            "--extracted", str(extracted_path),
            "--rewrites", str(rewrites_path),
            "--audit", str(audit_path),
            "--out", str(result_path),
            "--report-out", str(report_path),
        ],
        env=env, capture_output=True, text=True, check=False,
    )
    assert r5.returncode == 0, r5.stderr
    final_res = json.loads(result_path.read_text(encoding="utf-8"))
    assert final_res["status"] == "success"
    assert report_path.is_file()


def test_catch_residual_prefix_and_unaddressed_comment(tmp_path: Path) -> None:
    """Verify residual [E01]/E02: prefix and unaddressed Word comments are hard-blocked."""
    docx_path = build_synthetic_docx(tmp_path / "C01_prefix_comment.docx")
    extracted = extract_mod.extract_docx(docx_path)
    rewrites = _make_good_rewrites(extracted)

    for item in rewrites["items"]:
        if item["item_id"] == "E02":
            item["rewritten_text"] = "[E02] 本方案计划在二期样机中验证最小 15 mm 裂纹识别能力，待冻结验收阈值暂定为检出率 92.5% [1]。"
            item["comment_addressed"] = False
        if item["item_id"] == "E03":
            item["rewritten_text"] = "E03: 随海拔升高，比叶面积显著降低（p < 0.05），而种子质量表现为例外；零模型比较提示该格局可能与环境过滤相关 [2, 3]。"

    audit = audit_mod.audit_fidelity(extracted, rewrites, case_id="C01")
    assert audit["overall_status"] == "FAIL"
    e02 = next(c for c in audit["checklist"] if c["item_id"] == "E02")
    e03 = next(c for c in audit["checklist"] if c["item_id"] == "E03")
    assert any("residual_target_prefix" in e for e in e02["hard_errors"])
    assert any("word_comment_unaddressed" in e for e in e02["hard_errors"])
    assert any("residual_target_prefix" in e for e in e03["hard_errors"])


def test_context_brief_aggregation_and_ai_cliche_warnings(tmp_path: Path) -> None:
    """Verify prev/next context + comments/table brief aggregation and expanded AI cliché warnings."""
    docx_path = build_synthetic_docx(tmp_path / "C01_ctx_cliche.docx")
    extracted = extract_mod.extract_docx(docx_path)
    by_id = {t["item_id"]: t for t in extracted["targets"]}

    # Verify prev_context, next_context, editorial_brief, and global_editorial_requirements
    assert "引言上下文（未编号，只读锁定）" in by_id["E01"]["prev_context"]
    assert "15 mm" in by_id["E01"]["next_context"]
    assert "TableBrief:" in by_id["E02"]["editorial_brief"]
    assert "Comment#2" in by_id["E02"]["editorial_brief"]
    assert "YellowHighlights:" in by_id["E02"]["editorial_brief"]
    assert len(by_id["E02"]["global_editorial_requirements"]) >= 1

    summary_txt = extract_mod.render_summary(extracted)
    assert "[Prev Context (Read-Only)]" in summary_txt
    assert "[Next Context (Read-Only)]" in summary_txt
    assert "[Word Comment #2" in summary_txt
    assert "[Table/Brief Constraints]" in summary_txt

    # Verify expanded bilingual AI clichés trigger precise warnings when action != keep
    rewrites = _make_good_rewrites(extracted)
    for item in rewrites["items"]:
        if item["item_id"] == "E02":
            item["rewritten_text"] = (
                "不仅如此，本方案计划在二期样机中验证最小 15 mm 裂纹识别能力，"
                "待冻结验收阈值暂定为检出率 92.5% [1]，为叶片巡检提供了重要参考。"
            )
        if item["item_id"] == "E04":
            item["rewritten_text"] = (
                "It is worth noting that in a constructed example (Lin et al., 2021), "
                "students self-reported switching to L1 to clarify 3 formulas, which plays a pivotal role "
                "and underscores the importance of this illustrative dialogue within this sample."
            )

    audit = audit_mod.audit_fidelity(extracted, rewrites, case_id="C01")
    assert audit["overall_status"] == "PASS"  # clichés warn without overriding semantic pass
    e02 = next(c for c in audit["checklist"] if c["item_id"] == "E02")
    e04 = next(c for c in audit["checklist"] if c["item_id"] == "E04")
    assert "不仅如此" in e02["ai_patterns_remaining"]
    assert any("提供了重要参考" in h for h in e02["ai_patterns_remaining"])
    assert any("ai_cliches_remaining" in w for w in e02["warnings"])
    assert any("worth noting" in h for h in e04["ai_patterns_remaining"])
    assert any("pivotal role" in h for h in e04["ai_patterns_remaining"])
    assert any("underscores the importance" in h for h in e04["ai_patterns_remaining"])


def test_reject_silent_keep_and_unjustified_keep(tmp_path: Path) -> None:
    """Verify unchanged rewrites are never silently coerced to keep, while C01/E01 remains exempt."""
    docx_path = build_synthetic_docx(tmp_path / "C01_silent_keep.docx")
    extracted = extract_mod.extract_docx(docx_path)
    by_id = {t["item_id"]: t["clean_text"] for t in extracted["targets"]}
    rewrites = _make_good_rewrites(extracted)

    # Case A: action='rewrite' on E02 with identical text must FAIL (no silent coerce to keep)
    for item in rewrites["items"]:
        if item["item_id"] == "E02":
            item["action"] = "rewrite"
            item["rewritten_text"] = by_id["E02"]
        # Case B: action='keep' on E05 (has yellow highlight mandate, non-C01/E01) must FAIL
        if item["item_id"] == "E05":
            item["action"] = "keep"
            item["rewritten_text"] = by_id["E05"]
            item["rationale"] = "认为原句还可以所以选择保留不变。"

    audit = audit_mod.audit_fidelity(extracted, rewrites, case_id="C01")
    assert audit["overall_status"] == "FAIL"
    e01 = next(c for c in audit["checklist"] if c["item_id"] == "E01")
    e02 = next(c for c in audit["checklist"] if c["item_id"] == "E02")
    e05 = next(c for c in audit["checklist"] if c["item_id"] == "E05")
    assert e01["status"] == "PASS" and e01["action"] == "keep"
    assert e02["status"] == "FAIL" and any("unchanged_rewrite_not_allowed" in e for e in e02["hard_errors"])
    assert e05["status"] == "FAIL" and any("unjustified_keep_with_edit_mandate" in e for e in e05["hard_errors"])


def test_clause_level_planned_drift_not_masked_by_prior_work() -> None:
    """Prior-work completed clause in the same paragraph must not mask upgrading author's planned clause."""
    orig = "前人实验表明传统巡检方法漏检率较高 [1]；本研究拟在二期样机中验证最小 15 mm 裂纹识别能力。"
    bad_rew = "前人实验表明传统巡检方法漏检率较高 [1]；本研究已验证二期样机具备最小 15 mm 裂纹识别能力。"
    good_rew = "前人实验表明传统巡检漏检率较高 [1]；本研究拟在二期样机中验证最小 15 mm 裂纹识别能力。"

    ok_bad, errs_bad = audit_mod.check_status_and_modality(orig, bad_rew)
    assert ok_bad is False
    assert any("status_drift_planned_to_completed" in e for e in errs_bad)

    ok_good, errs_good = audit_mod.check_status_and_modality(orig, good_rew)
    assert ok_good is True, errs_good


def test_local_binding_catches_cross_clause_citation_and_number_swap() -> None:
    """Swapping citations or metric numbers across distinct claim clauses must be caught."""
    orig_zh = "光学相机巡检方案的裂纹检出率为 92.5% [1]；红外热成像模块的夜间误报率为 3.2% [2]。"
    bad_zh = "光学相机巡检方案的裂纹检出率为 3.2% [2]；红外热成像模块的夜间误报率为 92.5% [1]。"
    good_zh = "光学相机方案的裂纹检出率达 92.5% [1]；红外热成像模块的夜间误报率为 3.2% [2]。"

    ok_bad_zh, errs_bad_zh = audit_mod.check_local_binding(orig_zh, bad_zh)
    assert ok_bad_zh is False
    assert any("local_binding_misattribution" in e for e in errs_bad_zh)

    ok_good_zh, errs_good_zh = audit_mod.check_local_binding(orig_zh, good_zh)
    assert ok_good_zh is True, errs_good_zh

    orig_en = (
        "Prior lecture studies examined translanguaging pedagogy in physics classrooms (Lin, 2021). "
        "Student interviews highlighted formula clarification strategies during laboratory discussions (Wang, 2022)."
    )
    bad_en = (
        "Prior lecture studies examined translanguaging pedagogy in physics classrooms (Wang, 2022). "
        "Student interviews highlighted formula clarification strategies during laboratory discussions (Lin, 2021)."
    )
    ok_bad_en, errs_bad_en = audit_mod.check_local_binding(orig_en, bad_en)
    assert ok_bad_en is False
    assert any("local_binding_misattribution" in e for e in errs_bad_en)



