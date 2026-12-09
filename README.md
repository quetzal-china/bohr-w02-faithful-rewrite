# Bohr W02: Scientific Faithful Rewrite — De-AI-ifying Without Fact/Strength Drift (`ai-e194e609`)

Pure Python stdlib (`zipfile` + `xml.etree.ElementTree`, zero `python-docx`/`cv2`) closed-loop skill for parsing `.docx` manuscripts (paragraphs, yellow highlights, tables, native `word/comments.xml`), auditing numerical/citation/modality/research-status fidelity, and delivering contract-validated outputs.

## Layout
- [`skill/`](skill/) — Submission-ready pure UTF-8 text Skill package (`SKILL.md`, `SUBMISSION.md`, `GITHUB_URL.txt`, `references/FIDELITY_REWRITE_RUBRIC.md`, `scripts/*.py`)
- [`tests/test_w02.py`](tests/test_w02.py) — 8-test stdlib `.docx` regression suite
- [`tools/pack_check.py`](tools/pack_check.py) — Pure-text & AST stdlib preflight verifier
