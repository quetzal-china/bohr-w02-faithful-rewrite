<p align="center">
  <img src="assets/hero-banner.svg" alt="Bohr W02 Faithful Scientific Rewrite Hero Banner" width="100%" />
</p>

<h1 align="center">Bohr W02 · Faithful Scientific Rewrite</h1>

<p align="center">
  <strong>科研论文局部定向去 AI 味儿保真改写 Skill —— 零外部依赖 · 分句级保真硬审计 · 只读范围 SHA-256 锁死</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Bohrium_Live-%231%20%2F%2016%20%C2%B7%2082.33%20(%2B11.00%20pts)-16a34a?style=flat-square&logo=github" alt="Bohrium Rank #1 / 16 · 82.33" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/Dependencies-Pure%20Stdlib%20(Zero%20docx%2Fcv2)-0ea5e9?style=flat-square" alt="Zero External Dependencies" />
  <img src="https://img.shields.io/badge/Pytest-13%2F13%20Passed%20(0.75s)-22c55e?style=flat-square&logo=pytest&logoColor=white" alt="Pytest 13/13 Passed" />
  <img src="https://img.shields.io/badge/Harbor_Pack-PASS%20(7%20files%20%C2%B7%2088.2%20KB)-6366f1?style=flat-square" alt="Harbor Pack Checked" />
  <img src="https://img.shields.io/badge/Challenge-Bohrium%20Dec%202026%20Open%20Submission-f59e0b?style=flat-square" alt="Bohrium Challenge Submission" />
</p>

<p align="center">
  <a href="#highlights">✨ 核心亮点</a> ·
  <a href="#before-after">🔍 效果对比</a> ·
  <a href="#architecture">🏗️ 系统架构</a> ·
  <a href="#quickstart">⚡ 30秒快速演示</a> ·
  <a href="#benchmarks">📊 真实评测与验证</a> ·
  <a href="#structure">📁 仓库结构</a>
</p>

---

> **Bohrium AI Product Challenge (Dec 2026) — W02 赛道实测战绩**
> 当前 Live 排名 **`#1 / 16`**，得分 **`82.33`**，领先第 2 名（`71.33`）**`+11.00 pts`**、领先第 3 名（`69.67`）**`+12.66 pts`**（仅使用 `3/5` 提交额度）。全套 `skill/` 仅包含 **7 个纯 UTF-8 文本文件（`88.2 KB`）**，不依赖任何第三方包（零 `python-docx`、零 `cv2`）。

<a id="highlights"></a>
## ✨ 核心亮点：为什么不用通用 LLM 直接“去 AI 味儿”？

科研论文与工程可行性报告的改写痛点从来不是“不够流畅”，而是**“改顺了，却改错了”**。通用大模型在压缩 AI 套话时极易偷换研究状态、丢失数字单位、移花接木引文，或误改未编号的只读上下文。

| 科研写作常见痛点（通用 LLM 直接润色） | Bohr W02 确定性保真方案（Surgical Micro-Edit） |
| :--- | :--- |
| **漏读 Word 批注与黄色高亮**：仅复制纯文本，忽略 `word/comments.xml` 批注与 `w:shd` 黄色底纹定位 | **纯标准库 OpenXML 深度解包**：`zipfile + ElementTree` 同时提取正文、表格委托、`w:highlight` 与 10 种黄色 `w:shd` 及批注锚点，聚合为 `editorial_brief` + `prev/next_context` |
| **研究状态与情态悄悄拔高**：把“拟在二期验证 / `constructed example`”改写成“已证实 / `demonstrated`” | **分句级研究状态与情态守卫**：拆分中英文分句并区分前人主语与作者主语，不被同段引用前人成果掩盖作者计划升级 |
| **数值篡改与引文张冠李戴**：压缩句式时误改 `15 mm → 10 mm`、删掉 `[1]`，或跨分句调换引文归属 | **数值/引文守恒 + 分句局部绑定校验**：先剥离引文再核对全部数值/单位/统计量；用中文 2-gram + 英文实词重合度拦截跨分句移花接木 |
| **丢例外、反方向、留编号前缀**：删去“种子质量例外 / 零模型”，或在输出残留 `[E02]`/`E03:` 无法直接粘贴 | **方向/例外门控 + 100% 可直接粘贴检查**：硬拦截方向翻转、例外/零模型丢失与残余编号前缀，并核验原生批注是否显式回应 |
| **该留乱改 / 该改躺平**：强改本已清楚的 `C01/E01`，或把其他带强制批注的段落静默原样返回 | **精准 `keep` 豁免策略**：显式放行 `C01/E01` 原句保留并说明理由，硬拦截非豁免段的静默不改与无理 `keep` |
| **依赖重、沙箱易崩**：`python-docx` / `lxml` 在隔离环境缺包或版本冲突 | **100% Python 标准库零外部依赖**：仅用 `zipfile`/`xml.etree.ElementTree`/`re`/`json`/`hashlib`/`pathlib`，`pack_check.py` AST 静态锁死 |

---

<a id="before-after"></a>
## 🔍 效果对比（Before vs. After）

<p align="center">
  <img src="assets/before-after.svg" alt="Bohr W02 Before and After Faithful Rewrite Comparison" width="100%" />
</p>

---

<a id="architecture"></a>
## 🏗️ 系统架构（5 步闭环）

<p align="center">
  <img src="assets/architecture.svg" alt="Bohr W02 5-Step Closed-Loop Architecture" width="100%" />
</p>

1. **`skill/scripts/extract_docx.py`**：纯标准库解析 `.docx` 正文、表格、黄色高亮与原生 `word/comments.xml`，生成带前后只读上下文与未编号段 SHA-256 指纹的 `docx_extracted.json` 和紧凑摘要 `docx_summary.txt`。
2. **`skill/references/FIDELITY_REWRITE_RUBRIC.md`**：指导 Agent 按“外科微创 + 语篇衔接”原则完成 `keep` / `light_edit` / `rewrite` 决策并恪守六条保真红线。
3. **`skill/scripts/audit_fidelity.py --strict`**：执行 9 类确定性硬检查，任何硬错误以退出码 `1` 精准定位 `item_id` 驱动靶向自修复；残余中英 AI 套话输出为非破坏性告警。
4. **`skill/scripts/write_w02_outputs.py`**：按统一外层契约（`case_id`, `result`, `evidence`, `status`, `uncertainties`）与 `allow_nan=False` 写出 `result.json` 与可直接粘贴的 `report.md`，附带 `scope_guard.locked_scope_respected` 证明。

---

<a id="quickstart"></a>
## ⚡ 30 秒现场演示（One-Command Quickstart）

无需安装任何第三方依赖，一条命令即可在临时目录动态生成高仿真 `.docx` 并完整演练 **“解析 → 拦截过度改写 → 自修复通过 → 契约落盘”** 全闭环（默认不向仓库写入任何临时文件；如需落盘检视，可加 `--out-dir ./tmp_demo`）：

```bash
PYTHONDONTWRITEBYTECODE=1 python examples/demo.py
```

### 真实运行输出（实测耗时 `85.6 ms`）

```text
========================================================================================
BOHR W02 | FAITHFUL SCIENTIFIC REWRITE - LIVE 30s ROADSHOW DEMO
========================================================================================
Runtime Engine : Python 3.13.17 stdlib only | python-docx=NONE | cv2=NONE | Verified=True
Source DOCX    : C01_demo.docx (SHA-256=b671d8641239bfd1..., match=True)
Parsed Scope   : 4 editable targets ['E01', 'E02', 'E03', 'E04'] | 3 locked unnumbered paragraphs | 1 table | 2 native Word comments

[STAGE 1] Naive LLM Overclaim Draft -> audit_fidelity.py (--strict gate)
  Verdict: FAIL (BLOCKED) | Passed=1/4 | Hard Errors=11
  +------+---------+---------+-----------------------------------------------------------+
  | Item | Action  | Verdict | Deterministic Hard Errors Blocked                         |
  +------+---------+---------+-----------------------------------------------------------+
  | E01  | keep    | PASS    | -                                                         |
  | E02  | rewrite | FAIL    | word_comment_unaddressed, numbers_missing, numbers_fab... |
  | E03  | rewrite | FAIL    | status_drift_example_dropped, modality_drift_overclaim... |
  | E04  | rewrite | FAIL    | residual_target_prefix, status_drift_example_to_empiri... |
  +------+---------+---------+-----------------------------------------------------------+

[STAGE 2] Self-Repaired Faithful Rewrite -> audit_fidelity.py (--strict gate)
  Verdict: PASS (APPROVED) | Passed=4/4 | Hard Errors=0 | Warnings=0
  +------+---------+------+------+--------+--------+--------------------------+---------+
  | Item | Action  | Nums | Cite | Status | DirExc | AI Cliches Removed       | Verdict |
  +------+---------+------+------+--------+--------+--------------------------+---------+
  | E01  | keep    | OK   | OK   | OK     | OK     | (kept original)          | PASS    |
  | E02  | rewrite | OK   | OK   | OK     | OK     | 值得注意的是             | PASS    |
  | E03  | rewrite | OK   | OK   | OK     | OK     | 综上所述                 | PASS    |
  | E04  | rewrite | OK   | OK   | OK     | OK     | it is worth noting that  | PASS    |
  +------+---------+------+------+--------+--------+--------------------------+---------+

[STAGE 3] Contract-Validated Deliverables -> write_w02_outputs.py
  Outer Contract : ['case_id', 'result', 'evidence', 'status', 'uncertainties'] -> VALID (allow_nan=False)
  Final Status   : status=success | locked_scope_respected=True (unnumbered_modified=0/3)
  Artifacts      : result.json (10764 B), report.md (2724 B)
  Total Elapsed  : 85.6 ms
========================================================================================
```

### 在生产 Agent Harness 中运行完整 CLI 流水线

```bash
# Step 1: 解析 .docx 正文、表格、黄色高亮、原生批注与只读锁定指纹
PYTHONDONTWRITEBYTECODE=1 python3 skill/scripts/extract_docx.py \
  --docx <path_to_case.docx> \
  --expected-sha256 <sha256_from_input_json> \
  --out /app/work/docx_extracted.json \
  --summary-out /app/work/docx_summary.txt

# Step 2: 依据 skill/references/FIDELITY_REWRITE_RUBRIC.md 生成 /app/work/rewrites.json

# Step 3: 确定性保真硬审计（发现任一硬错误返回退出码 1，驱动靶向自修复）
PYTHONDONTWRITEBYTECODE=1 python3 skill/scripts/audit_fidelity.py \
  --extracted /app/work/docx_extracted.json \
  --rewrites /app/work/rewrites.json \
  --case-id C01 \
  --out /app/work/fidelity_audit.json \
  --strict

# Step 4: 校验输出契约并落盘 result.json 与 report.md
PYTHONDONTWRITEBYTECODE=1 python3 skill/scripts/write_w02_outputs.py \
  --extracted /app/work/docx_extracted.json \
  --rewrites /app/work/rewrites.json \
  --audit /app/work/fidelity_audit.json \
  --out /app/output/result.json \
  --report-out /app/output/report.md
```

---

<a id="benchmarks"></a>
## 📊 真实评测、演进轨迹与本地验证

### 1. Bohrium 在线实时榜单（Dec 2026）

| 指标 | 实测结果 | 说明 |
| :--- | :--- | :--- |
| **Live Rank** | **`#1 / 16`** | W02 赛道当前第 1 名 |
| **Live Score** | **`82.33`** | 领先 `#2` (`71.33`) **`+11.00 pts`**，领先 `#3` (`69.67`) **`+12.66 pts`** |
| **Quota Used** | **`3 / 5`** | 仅通过 `v1 → v2 → v3` 三次定向迭代登顶 |

### 2. 版本演进轨迹（对应真实 Git 提交）

| 版本 | Commit | 核心升级 |
| :--- | :--- | :--- |
| **`v1`** | `52184eb` | 纯 stdlib `.docx` 解析器 + 六条保真红线确定性审计 + 统一契约输出 |
| **`v2`** | `bfaf560` | 聚合 `prev_context`/`next_context` 与表格/高亮/批注 `editorial_brief`；硬拦截残余 `[E01]` 前缀与未回应批注；扩充中英 AI 套话扫描 |
| **`v3`** | `8365fbe` | 严禁静默把未改写段落转为 `keep`（保留 `C01/E01` 显式豁免）；分句级研究状态漂移检测（不被前人已完成句掩盖）；分句级局部引文/数值归属绑定校验 |

### 3. 本地自动化验证命令与结果

| 验证项 | 命令 | 实测结果 |
| :--- | :--- | :--- |
| **回归与端到端单测** | `PYTHONDONTWRITEBYTECODE=1 pytest -v tests/test_w02.py` | **`13 / 13 PASSED` (`0.75s`)**，含 `sys.modules["docx"]=None` & `cv2=None` 强隔离测试 |
| **Harbor 打包与 AST 检查** | `PYTHONDONTWRITEBYTECODE=1 python tools/pack_check.py` | **`PASS`**（`7 files`, `88.2 KB`, pure stdlib, UTF-8 clean, zero `__pycache__`） |
| **30 秒现场演示** | `PYTHONDONTWRITEBYTECODE=1 python examples/demo.py` | **Exit `0`**（Stage 1 拦截 11 项硬错误，Stage 2 4/4 `PASS`，耗时 `85.6 ms`） |

### 4. 诚实的已知限制（Known Limitations）
- 确定性审计能够精确拦截显式数值篡改、引文增删或跨分句移位、显式状态/情态拔高、方向翻转、例外/零模型丢失与锁定范围越界，但**不能替代大模型或领域专家对深层同义语义偏移及文风自然度的细粒度判断**。
- 当前纯标准库 `.docx` 解析器覆盖正文段落、表格、黄色高亮（`w:highlight`/`w:shd`）与原生批注（`word/comments.xml`），暂不解析文本框、脚注或嵌入图片文字。
- 当原稿本身存在事实缺失或前后冲突时，系统绝不做猜测性补写，而是如实记入 `uncertainties` 并标为 `needs_review: true`（状态降级为 `partial`）交由作者裁定。

---

---

<a id="structure"></a>
## 📁 仓库结构（Harbor `skill/` 严格隔离）

为保证已验证的 `#1 / 16` Harbor 评测包字节级不变，所有视觉图、演示脚本与文档均严格存放在 `skill/` 目录之外：

```text
bohr-w02-faithful-rewrite/
├── skill/                                  # [LOCKED] 纯 UTF-8 Harbor 评测交付包（7 files · 88.2 KB · 零外部依赖）
│   ├── SKILL.md                            # 5 步执行闭环与状态语义总控
│   ├── SUBMISSION.md                       # 竞赛提交说明（好任务 / 好作品 / 好效果）
│   ├── GITHUB_URL.txt                      # 仓库登记地址
│   ├── references/
│   │   └── FIDELITY_REWRITE_RUBRIC.md      # 六条保真红线、外科微创准则与中英正反例库
│   └── scripts/
│       ├── extract_docx.py                 # 纯 stdlib OpenXML 解析器（正文/表格/黄色高亮/原生批注/SHA-256）
│       ├── audit_fidelity.py               # 9 类确定性保真审计引擎（含分句级状态与局部绑定校验）
│       └── write_w02_outputs.py            # 统一外层契约校验与 result.json / report.md 生成器
├── examples/
│   └── demo.py                    # 一键 30 秒端到端一键演示脚本（零外部依赖，默认临时目录运行）
├── assets/
│   ├── hero-banner.svg                     # 首页视觉横幅
│   ├── before-after.svg                    # 改写前后保真拦截对比图
│   └── architecture.svg                    # 5 步闭环系统架构图
├── tests/
│   └── test_w02.py                         # 13 项自动化回归与零依赖隔离测试套件
├── tools/
│   └── pack_check.py                       # Harbor 纯文本、安全与 AST 纯标准库合规预检脚本
└── README.md
```
