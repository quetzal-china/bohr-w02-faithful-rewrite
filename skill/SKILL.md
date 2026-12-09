---
name: bohr-w02-faithful-rewrite
description: Faithful scientific manuscript rewriting for flagged Word passages (E01-E09). Parses .docx body, tables, yellow highlights, and native comments with pure Python stdlib, eliminates AI-style prose while preserving facts, numbers, citations, research status, claim strength, and locked unnumbered scope, and verifies every rewrite with a deterministic fidelity audit before emitting unified JSON and Markdown deliverables.
---

# W02 Faithful Scientific Rewriting Skill

Use this Skill whenever a task provides a scientific Word manuscript (`.docx`) with numbered editing targets (`E01`–`E08` or `E09`), yellow highlights, and/or native Word comments, and requires drop-in de-AI rewrites plus a traceable fidelity checklist under the unified outer fields (`case_id`, `result`, `evidence`, `status`, `uncertainties`).

All bundled scripts use **Python standard library only** (`zipfile`, `xml.etree.ElementTree`, `re`, `json`, `hashlib`, `pathlib`) — never depend on `python-docx` or external packages.

## Step 0: Mandatory Input & Contract Inspection

Before touching any text, inspect the runtime workspace and case inputs:
1. Read `/input/case.json` (if present) to confirm `case_id`, input paths, and `output_contract`.
2. Read `/input/task.md`, `environment/resources.yaml`, `common/task-instruction.txt`, and `common/output-requirements.md` (wherever staged in the container).
3. Read the case `input.json` (e.g., `cases/C01/input.json`) to obtain the exact `.docx` relative path, expected `material.sha256`, and any `case_specific_instruction` (such as the C01/E01 keep-original rule).
4. Load `references/FIDELITY_REWRITE_RUBRIC.md` for the six fidelity red lines, keep-vs-rewrite decision rules, and bilingual de-AI patterns.

## Step 1: Extract DOCX Structure, Highlights & Comments

Run `scripts/extract_docx.py` on the case `.docx` file:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 scripts/extract_docx.py \
  --docx <path_to_case.docx> \
  --expected-sha256 <sha256_from_input_json> \
  --out /app/work/docx_extracted.json \
  --summary-out /app/work/docx_summary.txt
```

Read `/app/work/docx_summary.txt` (and `/app/work/docx_extracted.json` if table details or extended context are needed). Verify:
- `sha256_match` is `true` (if `false`, record the mismatch in `uncertainties`).
- Every numbered target (`E01`–`E08` for fixed cases; `E01`–`E09` for public dev case) is extracted with its `clean_text`, `yellow_highlights`, `comments`, `brief_notes`, and surrounding `context_before`/`context_after`.
- All unnumbered paragraphs are recorded as read-only locked context and MUST NOT be edited.

## Step 2: Diagnose & Draft Faithful Rewrites (Surgical Micro-Edit + Discourse Cohesion)

For each numbered target (`E01`..`E08`/`E09`) in order, follow `references/FIDELITY_REWRITE_RUBRIC.md`:
1. **Read full aggregated brief (`editorial_brief` + `prev_context` + `next_context`)**:
   - Check every attached Word comment, table/brief constraint, and yellow highlight before drafting.
   - **Surgical Micro-Edit + Discourse Cohesion**: focus edits on the yellow-highlighted problems and commented defects; preserve the author's disciplinary register and seamless transition with `prev_context` and `next_context`. Do NOT gratuitously shatter well-formed sentences or rewrite clean clauses just to look different.
2. **Decide action (`keep` | `light_edit` | `rewrite`)**:
   - **Prefer `keep` for already-clear targets (especially `C01/E01`)**: if the original sentence already conveys the technical route/status clearly without AI fluff, set `action: "keep"` with `rewritten_text == original_text` and state why in `rationale` (or use `light_edit` only when it genuinely increases information density without semantic drift).
   - For AI-flawed targets, remove empty grand openings, redundant trend restatements, mechanical parallelism, and meta-discourse (`值得注意的是`, `综上所述`, `不仅如此`, `为……提供了重要参考`, `it is worth noting that`, `plays a pivotal role`, `delve into`, `underscores the importance of`) while keeping every substantive proposition intact.
3. **Drop-in Replacement & Six Fidelity Red Lines**:
   - Output **100% drop-in pasteable text** — NEVER leave `[E01]` / `E01:` prefixes in `rewritten_text`.
   - Preserve every number, percentage, unit, year, statistical symbol, comparison baseline, and necessary sub-item/exception.
   - Preserve every citation (`[1]`, `[1-3]`, `(Author et al., 2023)`) attached to its exact original claim.
   - Never upgrade plans, conceptual proposals, pending-freeze thresholds, hypotheses, or constructed examples into completed/empirical conclusions.
   - Never upgrade descriptive/correlational/self-reported claims into causal or universal claims, and never flip directions or drop null-model/exception anchors.
   - Explicitly confirm every attached Word comment is addressed (`comment_addressed: true` + concrete `rationale`). Never invent missing facts; flag ambiguities in `uncertainties` and `needs_review: true`.

Write your candidate rewrites to `/app/work/rewrites.json`:

```json
{
  "case_id": "C01",
  "items": [
    {
      "item_id": "E01",
      "action": "keep",
      "rewritten_text": "...",
      "comment_addressed": true,
      "rationale": "原句已直接交代技术路线与未开展状态，无冗余套话，保留原句以避免语义漂移。",
      "needs_review": false
    }
  ],
  "unnumbered_edits": [],
  "uncertainties": []
}
```

## Step 3: Deterministic Fidelity Audit

Run `scripts/audit_fidelity.py` in strict mode:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 scripts/audit_fidelity.py \
  --extracted /app/work/docx_extracted.json \
  --rewrites /app/work/rewrites.json \
  --case-id <CASE_ID> \
  --out /app/work/fidelity_audit.json \
  --strict
```

The audit deterministically checks:
- Target completeness (`E01`–`E08`/`E09`) & zero modification of unnumbered paragraphs.
- Exact preservation of all numeric tokens/units and literature citations.
- Research status & modality drift (planned/example/hedging -> completed/causal/universal).
- Comparison direction flips and dropped exception/null-model anchors.
- Residual AI clichés (reported as warnings for manual inspection, never overriding semantic fidelity).

## Step 4: Targeted Self-Repair Loop

If `audit_fidelity.py` exits with code 1 (`overall_status == "FAIL"`):
1. Inspect each failing `item_id` and its exact `hard_errors` in `/app/work/fidelity_audit.json`.
2. Also inspect any `warnings` (such as remaining AI clichés) and eliminate them where safe without harming fidelity.
3. Update `/app/work/rewrites.json` and re-run Step 3 until `overall_status == "PASS"` (0 hard errors).

## Step 5: Emit Final Deliverables & Verify Contract

Run `scripts/write_w02_outputs.py`:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 scripts/write_w02_outputs.py \
  --extracted /app/work/docx_extracted.json \
  --rewrites /app/work/rewrites.json \
  --audit /app/work/fidelity_audit.json \
  --case-json /input/case.json \
  --input-json <path_to_input.json> \
  --out /app/output/result.json \
  --report-out /app/output/report.md
```

Verify `/app/output/result.json` contains all unified outer fields (`case_id`, `result`, `evidence`, `status`, `uncertainties`), valid JSON with no `NaN`/`Infinity`, complete drop-in `replacements`, full `fidelity_checklist`, and `scope_guard.locked_scope_respected == true`.

## Status Semantics, Error Handling & Reuse

- `status = "success"`: all numbered targets extracted, rewritten/kept per policy, and passed all deterministic checks with 0 `needs_review` items.
- `status = "partial"`: deterministic check warnings/failures remain or one or more items require author confirmation (details listed in `uncertainties`).
- `status = "unable_to_judge"` / `"failed"`: input `.docx` missing, unreadable, or contains no identifiable numbered targets; report exact reason in `status_reason` and `uncertainties` without fabricating outputs.
- **Reproducibility & Reuse**: works out-of-the-box on any Chinese, English, or mixed scientific `.docx` with `E01`–`E99` tags, yellow highlights, and native comments; no external libraries, no network calls, and deterministic SHA-256 provenance tracking.
