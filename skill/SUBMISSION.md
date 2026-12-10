# W02｜科研写作｜保真改写：AI 特征如何改得更好 — 提交说明

## 好任务

本 Skill 面向科研论文与技术报告的**“局部定向去 AI 味儿保真改写”**任务：编辑或作者已在完整 Word（`.docx`）原稿中圈定需要处理的编号段落（如 `E01`–`E08` 或 `E09`），并通过黄色高亮与原生批注标明问题句段及编辑委托；作者需要一版**可直接粘贴替换原文的学术成稿**以及**逐项可回查的保真核对表**。

- **适用对象与场景**：中文/英文工程可行性报告、自然科学论文、应用语言学/教育学实证稿件等科研文档的定向段落改写与润色。
- **典型输入**：含正文、表格、黄色高亮定位（`w:highlight` / `w:shd`）与原生 Word 批注（`word/comments.xml`）的 `.docx` 原稿，以及 `input.json`、公共任务说明与输出契约。
- **期望产出**：符合统一外层字段（`case_id`、`result`、`evidence`、`status`、`uncertainties`）的机器可读结果 `/app/output/result.json`（内置逐段替换稿、保真核对表与只读范围守卫），以及便于人工核验的 Markdown 报告 `/app/output/report.md`。
- **明确不处理的情况**：不改动未编号的只读上下文段落；不在缺证据时编造数据、实验结果或引文；不替代作者对尚未冻结的指标、争议结论做科研裁定（此类项会如实记入 `uncertainties` 并标为待复核）。
- **任务价值**：通用大模型直接“去 AI 味儿”极易在压缩套话时误删数字/单位、移位引文，或把“拟验证方案/构造示例/相关性描述”拔高为“已完成实证/因果结论”。本任务将结构化解析、保真改写准则与确定性审计闭环结合，直接解决科研写作改写中的“改顺了但改错了”痛点。

## 好作品

本 Skill 包采用**纯 Python 标准库零外部依赖**架构（仅使用 `zipfile`、`xml.etree.ElementTree`、`re`、`json`、`hashlib`、`pathlib`），包含 1 个入口说明、1 份中英双语保真改写准则库和 3 个确定性脚本：

1. **`SKILL.md`（入口编排）**：定义 Step 0（强制读取 `/input/case.json`、`task.md`、`input.json` 与 `resources.yaml`）及 5 步执行闭环、状态语义（`success` / `partial` / `unable_to_judge` / `failed`）与异常处理。
2. **`scripts/extract_docx.py`（DOCX 结构与批注解析器）**：直接解包 `.docx` 解析 `word/document.xml` 与 `word/comments.xml`，完整提取正文、表格、黄色高亮片段、原生批注作者/正文/锚定文本，并将文档顶部作者要求、表格委托、挂载批注、黄色高亮及每个编号段的前后只读上下文（`prev_context` / `next_context`）聚合到每条候选条目（`editorial_brief`），计算 `.docx` 与未编号锁定段 SHA-256，输出紧凑 JSON 与纯文本摘要。
3. **`references/FIDELITY_REWRITE_RUBRIC.md`（中英双语保真准则与正反例库）**：沉淀六条保真红线、“外科微创 + 语篇衔接”改写原则（优先对黄色高亮与批注病灶精准收紧、保持原学科语体与前后段衔接、不无故大拆句子）、何时优先采用 `keep`（如 `C01/E01`）vs `light_edit` vs `rewrite` 的判别规则，以及中英去 AI 味儿改写正反例。
4. **`scripts/audit_fidelity.py`（确定性保真审计引擎）**：逐段与按分句比对原文与改写稿，执行 9 类确定性核查：① 目标编号齐全与未编号段落零改动守卫；② **严格 `keep` 豁免守卫**（仅放行 `C01/E01` 显式豁免，绝不静默把未改写的目标段转为 `keep`，有强制高亮/批注委托时拦截无理保留）；③ **可直接替换性前缀检查**（严禁残留 `[E01]`/`E01:` 前缀）；④ **原生 Word 批注回应核验**（有批注的段落须显式回应 `comment_addressed` 并给出 `rationale`）；⑤ 全部数值/百分比/单位/年份/统计量零增删；⑥ 中英文数字编号与作者-年份引文零增删；⑦ **分句级局部归属绑定校验**（防止数值或引文被张冠李戴移花接木到不同主张分句）；⑧ **分句级研究状态与情态力度漂移检测**（按句拆分核查作者主体状态，不被同段引用前人已完成成果掩盖，拦截“计划/拟/示例/可能”升级为“已证明/已完成/必然导致”）；⑨ 方向翻转与例外/零模型丢失检测，以及扩充的中英高频 AI 套话残留扫描（对 `action != keep` 给出精准告警，不替代语义判断）。发现任一硬错误即返回非零退出码，驱动模型按精确 `item_id` 自修复。
5. **`scripts/write_w02_outputs.py`（交付生成与契约校验器）**：汇总解析锚点、替换稿与核对表，校验 `output_contract` 与统一外层字段，严格以 `allow_nan=False` 输出 `result.json` 与可读 `report.md`。

**复用方式**：将本 Skill 挂载至任意兼容 Agent Harness（如 `/skills/weekly-skill`），只需传入目标 `.docx` 与对应 `input.json`，即可复用于中文、英文或双语科研手稿（支持 `E01`–`E99` 编号段落）。

## 好效果

由于官方固定案例 `.docx` 文件留在评测沙箱内、不在公开包中发放，我们在本地使用纯标准库动态构造了高仿真中英双语 `.docx` 测试夹具（含编辑要求、任务表、未编号只读上下文、`E01`–`E08` 编号段落、`w:highlight` 与 `w:shd` 黄色高亮、以及 `word/comments.xml` 原生批注），对整个 Skill 闭环完成了自动化验证：

- **端到端闭环验证**：验证 `extract_docx.py -> audit_fidelity.py -> write_w02_outputs.py` 全链路跑通，`E01`–`E08` 编号、黄色高亮、原生批注与只读锁定段全部准确提取；`C01/E01` 原句保留策略无误报通过；最终输出通过 `output_contract` 与 `allow_nan=False` 校验。
- **负面用例拦截验证**：
  - 篡改数值（`15 mm -> 10 mm`）与丢失引文 `[1]`：确定性拦截并返回 `FAIL`；
  - 研究状态与力度漂移（将“计划验证”改写为“已验证/实证表明”，将英文 `constructed example` 改写为 `demonstrated / universally proving`）：确定性拦截；
  - 趋势方向翻转与丢失例外/零模型锚点（删去“种子质量例外”与“零模型”）：确定性拦截；
  - 未编号段落被意外修改：触发 `unnumbered_scope_violation` 并自动将 `locked_scope_respected` 置为 `false`、状态降级为 `partial`；
  - 改写稿残留 `[E02]`/`E03:` 编号前缀或忽略原段挂载的 Word 批注：确定性拦截（`residual_target_prefix` / `word_comment_unaddressed`）；
  - 非 `C01/E01` 未改写段落静默回退或带强制修改委托却填 `keep`：确定性拦截（`unchanged_rewrite_not_allowed` / `unjustified_keep_with_edit_mandate`）；
  - 同段引用前人已完成成果掩盖作者计划升级（分句级检测）以及跨分句张冠李戴调换数值/引文（局部绑定检测）：确定性拦截（`status_drift_planned_to_completed` / `local_binding_misattribution`）；
  - 前后只读上下文（`prev_context`/`next_context`）、表格委托与批注聚合提取，以及中英高频 AI 套话残留精准告警（`不仅如此`、`为……提供了重要参考`、`it is worth noting that`、`plays a pivotal role`、`underscores the importance of`）：全部验证通过。
- **零外部依赖与打包合规验证**：在 `sys.modules["cv2"] = None` 且 `sys.modules["docx"] = None` 的隔离回归测试及 CLI 子进程端到端调用下全部通过；`pytest -v` 全部 13 项测试通过，`pack_check.py` 打包合规检查通过（7 个文件，零 `__pycache__`/`.pyc`/二进制文件，全部为 UTF-8 文本）。
- **已知限制**：确定性脚本能够精确守住数值、引文、显式状态/情态漂移与锁定范围，但无法替代大模型对深层语义等价性、隐含引文归属偏移及文风自然度的细粒度判断；遇到原稿信息本身缺失或前后冲突时，脚本与流程会将其记入 `uncertainties` 交由作者复核，而不做猜测性补写。
