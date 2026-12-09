#!/usr/bin/env python3
"""Pure-stdlib output writer & contract validator for W02 Faithful Scientific Rewriting.

Emits:
1. Structured JSON result (--out, default /app/output/result.json) with unified outer fields:
   case_id, result, evidence, status, uncertainties (allow_nan=False).
2. Human-readable paste-ready Markdown report (--report-out, optional).
3. Validates output_contract if /input/case.json is provided.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REQUIRED_OUTER_KEYS = ("case_id", "result", "evidence", "status", "uncertainties")


def build_result_payload(
    extracted: dict[str, Any],
    rewrites: dict[str, Any],
    audit: dict[str, Any],
    case_meta: dict[str, Any] | None = None,
    input_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    case_id = (
        (case_meta or {}).get("case_id")
        or (input_meta or {}).get("case_id")
        or audit.get("case_id")
        or rewrites.get("case_id")
        or "UNKNOWN"
    )

    checklist = audit.get("checklist", [])
    targets_by_id = {t["item_id"]: t for t in extracted.get("targets", [])}

    replacements: list[dict[str, Any]] = []
    replacement_map: dict[str, str] = {}
    per_item_anchors: list[dict[str, Any]] = []

    for item in checklist:
        tid = item["item_id"]
        t_info = targets_by_id.get(tid, {})
        replacements.append(
            {
                "item_id": tid,
                "action": item["action"],
                "original_text": item["original_text"],
                "rewritten_text": item["rewritten_text"],
                "highlight_targets": item["highlight_targets"],
                "comment_addressed": item["comment_addressed"],
                "rationale": item["rationale"],
            }
        )
        replacement_map[tid] = item["rewritten_text"]
        per_item_anchors.append(
            {
                "item_id": tid,
                "location": t_info.get("location", ""),
                "paragraph_index": t_info.get("paragraph_index"),
                "original_sha256": t_info.get("sha256", ""),
                "yellow_highlights": t_info.get("yellow_highlights", []),
                "comment_ids": [c["comment_id"] for c in t_info.get("comments", [])],
            }
        )

    audit_summary = audit.get("summary", {})
    overall_pass = audit.get("overall_status") == "PASS"
    any_review = any(c.get("needs_review") for c in checklist)
    unnumbered_modified = audit_summary.get("unnumbered_modified", 0)

    uncertainties: list[str] = []
    for u in rewrites.get("uncertainties", []):
        if isinstance(u, str) and u.strip():
            uncertainties.append(u.strip())
    if extracted.get("sha256_match") is False:
        uncertainties.append(
            f"SHA-256 mismatch: expected {extracted.get('expected_sha256')}, "
            f"actual {extracted.get('sha256')}"
        )
    for err in audit.get("global_hard_errors", []):
        uncertainties.append(f"[AUDIT_GLOBAL_FAIL] {err}")
    for c in checklist:
        for err in c.get("hard_errors", []):
            uncertainties.append(f"[{c['item_id']}_FAIL] {err}")
        for w in c.get("warnings", []):
            uncertainties.append(f"[{c['item_id']}_WARN] {w}")

    # Deduplicate uncertainties while preserving order
    seen_u: set[str] = set()
    dedup_uncertainties: list[str] = []
    for u in uncertainties:
        if u not in seen_u:
            seen_u.add(u)
            dedup_uncertainties.append(u)

    if not checklist:
        status = "failed"
        status_reason = "No numbered targets extracted or audited."
    elif not overall_pass:
        status = "partial"
        status_reason = (
            f"Fidelity audit reported {audit_summary.get('hard_errors_count', 0)} hard error(s); "
            "review uncertainties before accepting."
        )
    elif any_review:
        status = "partial"
        status_reason = "All deterministic checks passed, but one or more items are flagged for author review."
    else:
        status = "success"
        status_reason = (
            f"All {audit_summary.get('total_targets', len(checklist))} numbered targets processed "
            "and passed deterministic fidelity & scope checks."
        )

    payload: dict[str, Any] = {
        "case_id": case_id,
        "result": {
            "language": extracted.get("language", "unknown"),
            "replacements": replacements,
            "replacement_map": replacement_map,
            "fidelity_checklist": checklist,
            "scope_guard": {
                "editable_targets": extracted.get("target_ids", []),
                "unnumbered_paragraphs_count": audit_summary.get(
                    "unnumbered_locked_count",
                    len(extracted.get("unnumbered_paragraphs", [])),
                ),
                "unnumbered_modified": unnumbered_modified,
                "locked_scope_respected": unnumbered_modified == 0
                and not any(
                    "unnumbered_scope_violation" in e for e in audit.get("global_hard_errors", [])
                ),
            },
        },
        "evidence": {
            "source_docx": extracted.get("source_docx", ""),
            "source_sha256": extracted.get("sha256", ""),
            "expected_sha256": extracted.get("expected_sha256"),
            "sha256_match": extracted.get("sha256_match"),
            "extracted_target_ids": extracted.get("target_ids", []),
            "audit_overall_status": audit.get("overall_status", "UNKNOWN"),
            "audit_summary": audit_summary,
            "per_item_anchors": per_item_anchors,
            "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
        "status": status,
        "status_reason": status_reason,
        "uncertainties": dedup_uncertainties,
    }
    return payload


def validate_contract(payload: dict[str, Any], case_meta: dict[str, Any] | None) -> list[str]:
    errors: list[str] = []
    for key in REQUIRED_OUTER_KEYS:
        if key not in payload:
            errors.append(f"Missing required outer key: {key}")

    res = payload.get("result")
    if not isinstance(res, dict):
        errors.append("result must be a JSON object")
    else:
        if not isinstance(res.get("replacements"), list):
            errors.append("result.replacements must be a list")
        if not isinstance(res.get("fidelity_checklist"), list):
            errors.append("result.fidelity_checklist must be a list")

    # Check case.json output_contract if present
    contract = (case_meta or {}).get("output_contract")
    if isinstance(contract, dict):
        req_fields = contract.get("required_fields") or contract.get("required_keys") or []
        for rf in req_fields:
            if rf not in payload:
                errors.append(f"output_contract missing required field: {rf}")

    return errors


def render_markdown_report(payload: dict[str, Any]) -> str:
    ev = payload["evidence"]
    res = payload["result"]
    sg = res["scope_guard"]

    lines: list[str] = [
        f"# W02 保真改写交付报告 — {payload['case_id']}",
        "",
        f"- **Status**: `{payload['status']}` — {payload.get('status_reason', '')}",
        f"- **Source DOCX**: `{ev['source_docx']}` (SHA-256: `{ev['source_sha256']}`, match={ev['sha256_match']})",
        f"- **Editable Targets ({len(sg['editable_targets'])})**: {', '.join(sg['editable_targets'])}",
        f"- **Scope Guard**: locked unnumbered paragraphs = `{sg['unnumbered_paragraphs_count']}`, "
        f"modified = `{sg['unnumbered_modified']}`, respected = `{sg['locked_scope_respected']}`",
        "",
        "## 1. 逐段可直接替换稿（Drop-in Replacements）",
        "",
    ]

    for rep in res["replacements"]:
        lines.append(f"### {rep['item_id']} (`{rep['action']}`)")
        if rep["highlight_targets"]:
            lines.append(f"- **定位高亮**: {' | '.join(rep['highlight_targets'])}")
        lines.append(f"- **替换稿**:")
        lines.append("")
        lines.append(rep["rewritten_text"])
        lines.append("")
        if rep["rationale"]:
            lines.append(f"- **改写/保留说明**: {rep['rationale']}")
        lines.append("")

    lines.extend(
        [
            "## 2. 保真核对表（Fidelity Checklist）",
            "",
            "| 编号 | 动作 | 数值保真 | 引文保真 | 状态/力度保真 | 方向/例外保真 | 移除AI套话 | 核对状态 | 待复核 |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
    )
    for c in res["fidelity_checklist"]:
        removed_str = ", ".join(c["ai_patterns_removed"]) if c["ai_patterns_removed"] else "-"
        lines.append(
            f"| {c['item_id']} | {c['action']} | "
            f"{'OK' if c['numbers_preserved'] else 'FAIL'} | "
            f"{'OK' if c['citations_preserved'] else 'FAIL'} | "
            f"{'OK' if c['status_strength_preserved'] else 'FAIL'} | "
            f"{'OK' if c['direction_exception_preserved'] else 'FAIL'} | "
            f"{removed_str} | {c['status']} | {'Yes' if c['needs_review'] else 'No'} |"
        )
    lines.append("")

    if payload["uncertainties"]:
        lines.append("## 3. 不确定性与待复核项（Uncertainties）")
        lines.append("")
        for u in payload["uncertainties"]:
            lines.append(f"- {u}")
        lines.append("")
    else:
        lines.append("## 3. 不确定性与待复核项（Uncertainties）")
        lines.append("")
        lines.append("- 无未解决的确定性核对告警。")
        lines.append("")

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Write W02 final JSON result and Markdown report.")
    parser.add_argument("--extracted", required=True, help="Path to docx_extracted.json")
    parser.add_argument("--rewrites", required=True, help="Path to rewrites.json")
    parser.add_argument("--audit", required=True, help="Path to fidelity_audit.json")
    parser.add_argument("--case-json", default=None, help="Optional /input/case.json path")
    parser.add_argument("--input-json", default=None, help="Optional case input.json path")
    parser.add_argument("--out", required=True, help="Output result.json path")
    parser.add_argument("--report-out", default=None, help="Optional Markdown report path")
    args = parser.parse_args()

    extracted = json.loads(Path(args.extracted).read_text(encoding="utf-8"))
    rewrites = json.loads(Path(args.rewrites).read_text(encoding="utf-8"))
    audit = json.loads(Path(args.audit).read_text(encoding="utf-8"))
    case_meta = (
        json.loads(Path(args.case_json).read_text(encoding="utf-8"))
        if args.case_json and Path(args.case_json).exists()
        else None
    )
    input_meta = (
        json.loads(Path(args.input_json).read_text(encoding="utf-8"))
        if args.input_json and Path(args.input_json).exists()
        else None
    )

    payload = build_result_payload(extracted, rewrites, audit, case_meta=case_meta, input_meta=input_meta)
    contract_errors = validate_contract(payload, case_meta)
    if contract_errors:
        print(f"[write_w02_outputs] CONTRACT ERROR: {contract_errors}", file=sys.stderr)
        return 1

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")

    if args.report_out:
        r_path = Path(args.report_out)
        r_path.parent.mkdir(parents=True, exist_ok=True)
        r_path.write_text(render_markdown_report(payload), encoding="utf-8")

    print(
        f"[write_w02_outputs] OK: case={payload['case_id']} status={payload['status']} -> {out_path}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
