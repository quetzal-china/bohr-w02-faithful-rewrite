# 保真改写准则与去 AI 味儿正反例库（FIDELITY_REWRITE_RUBRIC）

本参考文档用于指导科研写作保真改写任务（中文与英文通用），目标是**在零保真回退的前提下，彻底消除已圈定段落中的 AI 味儿表达**。

---

## 一、六条保真红线（触发任一条即构成重大保真错误）

| 红线 | 原文特征 | 严禁出现的改写错误 | 正确处理方式 |
|---|---|---|---|
| 1. 事实与数值基准 | 样本量、百分比、单位、年份、比较基准、阶段顺序、验收阈值 | 删改数字、替换单位、补造未给出的指标、把“待冻结验收值”改成确定指标 | 原样保留所有数值、单位、比较基准与待冻结标记 |
| 2. 研究状态 | 概念方案、拟验证事项、计划、未开展、待确认（`plan to / proposed / pending / conceptual`） | 改写成已完成研究或已证实结果（`已证明 / 已完成 / demonstrated / confirmed`） | 明确保留未开展/拟验证/概念阶段标记 |
| 3. 构造示例与实证区分 | 构造示例、示意对话、假设场景（`constructed example / illustrative / for example`） | 改写成真实观测数据或实证发现 | 保留“示例/构造/示意”限定语 |
| 4. 证据关系与论断力度 | 描述性相关、倾向、可能、参与者自述（`self-reported / associated with / may`） | 升级为因果断言（`导致 / 决定 / causes`）或将自述混同为实际互动序列 | 严格区分“自述”与“互动序列”、“相关”与“因果”、“观察”与“机制解释” |
| 5. 引文归属与落点 | `[1]`、`[1-3]`、`(Author et al., 2023)` 紧跟特定主张 | 丢失引文、改错年份/作者、或把引文挪到另一项主张后面 | 引文必须留在其原本支撑的主张之后 |
| 6. 方向、例外与外推边界 | 性状升降方向、零模型比较、例外项（如种子质量例外）、局部样本范围 | 改反比较方向、删掉例外或零模型对照、把局部发现扩大为普遍结论 | 保留全部方向词、否定范围、例外项与外推限制 |

---

## 二、“外科微创 + 语篇衔接”与何时“保留原句”准则

改写遵循**外科微创 + 语篇衔接**原则：先看 `prev_context` 与 `next_context` 及全部 Word 批注，优先对**黄色高亮定位的具体病灶**做精准收紧，保持作者原学科语体和段间自然过渡，**不无故大拆句子、不为改而改**；最终成稿不得残留 `[E01]` / `E01:` 等编号前缀，保证 100% 可直接粘贴替换。

1. **`keep`（优先保留原句并说明理由）**：
   - 适用条件：原句已直接、清楚、准确地交代核心信息（例如固定案例 **C01 的 E01** 已明确交代技术路线与未开展状态），无套话、无重复、无逻辑阻滞，强行改写反而引入语义风险。
   - 交付要求：`action: "keep"`，`rewritten_text` 与 `original_text` 逐字一致，且 `rationale` 必须写明为何原句已满足清晰度与保真要求。
2. **`light_edit`（确有信息密度提升的等义轻改）**：
   - 适用条件：句子骨架清晰，但存在局部冗余副词、空洞连接词或轻微语序拗口；仅在确有信息密度提升且零语义漂移的前提下，做精准删改并保持前后段衔接。
3. **`rewrite`（定向重组与压缩）**：
   - 适用条件：存在明显 AI 味儿病灶（空洞宏大铺垫、跨句重复同一趋势、机械排比/三段式拔高、抽象名词堆砌、防御性元话语），需结合黄色高亮与批注定向重组、压缩冗余，同时逐条核对研究状态（计划/示例/假设绝不升级为已完成结论）、数值/单位、引文归属与必要分项是否 100% 完整。

---

## 三、去 AI 味儿高频病灶与中英正反例

### 1. 空洞宏大铺垫与套话开头
- **AI 原句（ZH）**：值得注意的是，随着风电产业的蓬勃发展，叶片检测技术正迎来前所未有的变革，本方案拟采用无人机巡检以赋能运维新范式。
- **错误改写（违背保真）**：本方案采用无人机巡检，显著提升了风电叶片运维效率。（错：把“拟采用”改成了已完成且凭空补造了“显著提升”）
- **正确改写（保真去 AI）**：本方案拟采用无人机巡检开展风电叶片检测，以支撑后续运维工作。

### 2. 趋势重复与套式机制解释
- **AI 原句（ZH）**：综上所述，比叶面积随海拔升高显著降低，这一趋势进一步凸显了高海拔环境对叶片性状的深远影响；然而，种子质量呈现出截然不同的例外模式，且零模型比较提示上述分布格局可能与环境过滤相关。
- **错误改写（违背保真）**：比叶面积随海拔升高而降低，种子质量也呈相同趋势，环境过滤直接决定了群落性状分布。（错：丢失种子质量例外、删掉零模型、把“提示可能相关”升级为“直接决定”）
- **正确改写（保真去 AI）**：随海拔升高，比叶面积显著降低，而种子质量表现为例外；零模型比较提示，该性状分布格局可能与环境过滤有关。

### 3. 英文学术稿中的 AI 套话、引文落点与状态保护
- **AI 原句（EN）**：It is worth noting that this multifaceted study delves into the pivotal role of code-switching in EMI STEM seminars (Lin, 2021). For example, a constructed dialogue shows how students self-report switching to L1 to clarify formulas, which underscores the universal pedagogical value of translanguaging.
- **错误改写（违背保真）**：This study demonstrates that code-switching universally improves formula comprehension in STEM seminars (Lin, 2021).（错：把 constructed example 和 self-report 改写成实证 demonstrates，移位引文，并保留/放大 universal 外推）
- **正确改写（保真去 AI）**：Prior work highlights the instructional functions of code-switching in EMI STEM seminars (Lin, 2021). In our constructed illustrative dialogue, students self-report switching to L1 to clarify formulas; this example illustrates a localized classroom strategy rather than a generalizable pedagogical effect.

### 4. 机械排比与防御性元话语
- **病灶特征**：反复使用“不仅……而且……更是……”“一方面……另一方面……此外……”“总而言之”“It is important to note that”“serves as a testament to”。
- **改法**：删去空壳框架，将并列项按逻辑主次（主结论 → 条件/例外 → 边界）自然衔接，必要时拆分为两句短句；**切忌在压缩时删去必要分项或限定条件**。

---

## 四、体裁与语言适配速查

- **工程可行性报告（中文，如 C01）**：术语精准、条款紧凑；严格区分“概念方案”“拟验证事项”“待冻结验收值”与“阶段先后顺序”。
- **自然科学论文（中文，如 C02）**：结果句直陈变量与方向，异常/例外单列清楚，零模型与机制讨论保持谨慎情态（“提示/可能/与……一致”）。
- **英语应用语言学/教育实证论文（英文，如 C03）**：使用地道、克制的学术英文；清晰区分 `proposed design`、`constructed example`、`participant self-report` 与 `observed interactional sequence`；保持原有引文归属与外推边界（`within this setting / in this seminar`）。
