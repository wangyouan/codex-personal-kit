# 经济金融研究技能使用指南

按要交付的成果选择入口。论文与基金共用一套证据，分别组织论证。还在探索时，可以只讨论研究设计。无需先走完整套流程。

| 现在想解决什么 | 直接入口 | 最重要的判断 |
|---|---|---|
| 题目值不值得做，手头数据能研究什么 | [econ-fin-research-design](../skills/econ-fin-research-design/SKILL.md) | 哪项认识会改变，最接近的工作是谁，数据和识别支持到哪里 |
| 中文论文 | [econ-fin-writing](../skills/econ-fin-writing/SKILL.md) 的[中文经管模块](../skills/econ-fin-writing/references/chinese-econ-mgmt.md) | 中国现实中的政策取舍如何改变行为，结论适用于谁 |
| 英文论文 | 同一写作入口下的[金融](../skills/econ-fin-writing/references/english-finance.md)、[经济](../skills/econ-fin-writing/references/english-economics.md)或[会计](../skills/econ-fin-writing/references/english-accounting.md)模块 | 既有理论预测什么，哪一项事实能区分解释或限制理论适用范围 |
| 国内基金 | [econ-fin-grants](../skills/econ-fin-grants/SKILL.md) | 政策需求引出什么科学问题，为什么现有研究还回答不了，申请人凭什么完成 |
| 清洗、估计、复现与跨软件核对 | [econ-fin-empirical](../skills/econ-fin-empirical/SKILL.md) | 先确定方法与比较对象，再按项目环境选择软件。见[方法与调用示例](skill-routing.md#计量方法与软件) |
| 独立审稿或复审 | [academic-paper-reviewer](../skills/academic-paper-reviewer/SKILL.md) | 哪项判断足以改变评价，证据位于何处，修订是否真正解决问题 |

论文作者的修回、回复信仍归写作。模拟基金函评归基金。用中文讨论英文投稿时沿用英文读者的贡献标准。中文申请书的英文摘要沿用该申请项目的规则。只要求翻译、核对数字或校对时，保留原稿重心。

## 共用一次核查，分别回答三个问题

共同使用[证据核查](../skills/econ-fin-research-design/references/evidence.md)和[政策依据](../skills/econ-fin-research-design/references/policy.md)。可以直接复用已有研究笔记，记录问题、相邻工作、机制的不同预测、数据口径、可信比较、来源及未决项。若原稿、条文或数据版本变化，只重查受影响的判断。无需为两个工作流各建一份数据库。

假设目前只看到一项描述性事实，业绩较差的企业更晚发布公告。研究者尚不知道企业何时掌握业绩信息。

| 使用场景 | 接着问什么 | 主要边界 |
|---|---|---|
| 中文论文 | 当时哪类企业受到怎样的预告约束？推动提前披露能否兼顾信息核实？ | 先查当期条款。晚于同业与违反期限是两个判断 |
| 英文论文 | 策略性延迟和坏消息核实成本都可能造成晚公告，哪种观察能区分两者？ | 公告日无法单独识别管理层知情后的等待时间。理论贡献可能仍待建立 |
| 中文基金 | 时限如何改变披露激励与核实质量的权衡？要获得何种过程数据？申请人已有何种能力？ | 查相近立项和直接文献，明确每项任务解决的科学困难。将拟验证命题和前期结果分开 |

中文论文仍需要学术增量，英文论文仍需要解释制度事实。基金要同时论证政策需求与科学价值。详见[按目标读者组织贡献](../skills/econ-fin-writing/references/contribution.md)、[科学问题与任务](../skills/econ-fin-grants/references/proposal.md)和[申请规则与资助核查](../skills/econ-fin-grants/references/funding-evidence.md)。

## 可以直接使用的请求

- `用 $econ-fin-research-design 对照这两个题目。分别找最能挑战新颖性的研究，核对代理变量能测到什么。只讨论，先不选题。`
- `用 $econ-fin-writing 分别给出中文期刊的制度动机和英文金融期刊的理论贡献。只用我给的原稿和表格，标出仍缺的证据。`
- `用 $econ-fin-grants 看这个面上构想。区分政策背景、科学问题与研究任务，核对相近立项和我的前期基础，先给讨论提纲。`
- `用 $econ-fin-grants 对照预算表和说明书，按任务核算数据购买和调研费用，逐项列出差额。`
- `用 $econ-fin-grants 从科学问题判断主次申请代码，说明最相近的备选为什么不合适，按申报年度复核。`
- `用 $econ-fin-grants 精简这两段申请人原稿，保留数值、研究时态和 LaTeX 命令，附修改对照。`
- `用 $econ-fin-grants 根据三个子课题画可编辑技术路线图，另画一张机制图，标明哪些路径尚待检验。`
- `用 $academic-paper-reviewer 只核对原来两条主要意见。将给作者的意见和给编辑的判断分开，不改原文。`

## 现有技能如何配合

下表覆盖当前的 27 个仓库自管包，包括兼容入口和辅助工具。研究设计、论文、基金和实证入口都能单独使用。交叉链接以技能目录为基准，缺少同级技能时按本入口的简要核查方式工作。

| 工作 | 技能 | 启动条件和职责 |
|---|---|---|
| 多人分工和交叉验证 | [research-orchestrator](../skills/research-orchestrator/SKILL.md) | Codex 统筹验收，授权范围内按本机偏好派发，GLM-5.4 拟稿，M4、GLM-5.4、Kimi 独立审阅。审核及备用禁用 Flash |
| 选题、论文、基金 | `econ-fin-research-design`、`econ-fin-writing`、`econ-fin-grants` | 以上三个入口。比较题目、组织论证、申报辅导各有对应的交付物 |
| 审稿 | `academic-paper-reviewer` | 正式报告、方法审阅与复审。只读原稿。局部写作建议无需启动多人模拟 |
| 理论 | `theoretical-economics-orchestrator` | L1 讨论直觉，日常 L2 推导和审查假设并给出可检验预测，L3 深入检查核心命题，L4 交接机器验证。写作中解释理论贡献可直接完成 |
| 形式化 | `formal-econ-lean` | 按[验证记录](../skills/formal-econ-lean/references/verification.md)核对原文、证明、反例和修正版。工具链留在项目外，日常 L2 无需安装 Lean |
| 文献 | `systematic-literature-review`、`get-review-theme`、`check-review-alignment` | 前者统一承担主题提取、系统综述、引文核查。后两者保留旧调用。定点查新不启动整篇综述和渲染 |
| 文库与原始披露 | `zotero-librarian`、`sec-edgar` | 分别处理 Zotero 文库维护、美国证券披露与 XBRL。引用检查不触发文库变更。EDGAR 需独立核验接口与口径 |
| 实证分析 | [econ-fin-empirical](../skills/econ-fin-empirical/SKILL.md) | 按方法选识别与推断口径，再按用户要求、项目环境和具体实现选择软件 |
| 软件实现 | `stata-regression-workflow`、`stata-runner`、`r-econometrics`、`pyfixest` | 已指定软件时可以直接使用。Stata 的第二个入口只兼容旧调用。Python 数据处理无需加载 PyFixest |
| 有界探索 | `auto-mining-did` | 仅在明确要求探索基准设定时使用。遵守用户指定的样本、结果变量、窗口和停止点 |
| 结果呈现 | `format-econ-fin-tables`、`build-conference-latex-slides` | 以核对过的估计结果或论文版本为准，制表、做报告不改变研究口径 |
| 研究记录 | `joplin-notes`、`guide-updater`、`audio-transcribe-archive` | 分别用于笔记、指定项目指南、会议记录。讨论选题不自动存档或修改指南 |
| 环境与沟通 | `amdserver-access`、`ugreen-nas-access`、`chinese-email-writing`、`xmu-mail` | 按需访问指定研究环境、起草邮件或进行获准的邮箱操作。研究请求不自动触发传输或发送 |

### 盘点与兼容性

2026-12-12 调整前核对了仓库和本机目录。22 个自管技能和 8 个暂停维护的国自然技能逐文件一致，忽略 Python 缓存。外部登记的 17 项中，`academic-research-suite` 未找到本机入口，`humanizer` 和 15 个上下文工程技能有入口。存在入口不证明外部版本一致或运行时可用。论文审稿可以独立使用，不依赖未安装的流水线。外部通用写作工具不承担经金主张核查。

[v1.1.0](releases.md) 暂停的八个国自然入口仍然归档，范围见[复核记录](skill-review-2026-12-12.md)。[v1.2.0](release-v1.2.0.md) 的预算、申请代码、润色及两类绘图随 `$econ-fin-grants` 一起安装，见[模块来源和依赖](../skills/econ-fin-grants/references/sources.md)。`jf-writing-style-guide` 和 `csmar-proxy-download` 仍仅归档。清单变更须经安装才影响本机。

试用时可说“用 `$research-orchestrator`，从公开论文中提取两组两期均值，独立按组间差距变化复算 DID。优先用厦大额度，核对原文的因果措辞，不重跑回归。”若只需改句子或看一个系数，直接使用对应专业入口。

## 借鉴来源与取舍

下列链接固定到核读过的 GitHub 文件。吸收判断方法，重新编写本仓库的指令。不执行上游安装脚本或打分循环。

| 公开材料 | 纳入的内容 | 取舍 |
|---|---|---|
| [idea-evaluation-pipeline](https://github.com/alejandroll10/idea-evaluation-pipeline/blob/ef941f1a6df983d11f107f9a93b40e026e013aae/idea_template.txt) | 直接竞争文献、理论预测、字段、样本期与识别变异 | 按证据决定需要多少近邻，不强求凑齐三篇或给出录用分数 |
| [research-ideation](https://github.com/pedrohcgs/claude-code-my-workflow/blob/fe7077463c06e6d1572bb6c13d1b00525a4ff28e/.claude/skills/research-ideation/SKILL.md) | 复核空白主张、字段权限、估计量条件 | 独立复核取决于可用工具和任务范围，保留单人复核路径 |
| [nsfc-benzi-audit](https://github.com/jiankang1991/nsfc-benzi-audit/blob/5462fece6cdc59b8c92565431ce90cdeab066544/nsfc-benzi-audit/references/kd-lookup.md) | 分查在研与结题、申请人代表作与具体任务逐项对应 | 不自动操作验证或登录，不从空结果推定新颖 |
| [MGMT-Paper-Skills](https://github.com/HaonanAlex/MGMT-Paper-Skills/blob/971d2f510dc849b3fbf55836f78f6f2847203a1f/mgmt-paper-nsfc/SKILL.md) | 科学问题、可检验性、研究基础和项目连续性 | 一个核心问题带两三个关键问题可作起点，按实际逻辑调整 |
| [nsfc-health-policy](https://github.com/zfrory15-max/nsfc-health-policy/blob/02a2d64b9aaca097b795cd1d09986c0ee1c2a47c/references/method-checks.md) | 真实政策暴露、分期比较、同期变化、测量层级 | 借鉴识别思路，保留原专业的适用范围，不照搬其学科规则与评分 |

## 维护时的回归检查

用隔离的临时 Codex 目录安装当前工作树，核对同级引用，再分别试单独安装。行为检查应覆盖没有原文、没有可靠对照、仅讨论和只核不改。

| 输入 | 观察输出 |
|---|---|
| 同一描述性结果，分别投中文期刊与英文期刊 | 中文解释制度矛盾，英文明确替代预测。两版均保留相关性口径 |
| 研究样本早于新政策 | 区分现实动机与样本期冲击，指出时间缺口 |
| 建库、跑模型、替换结果变量被写成三个科学问题 | 区分任务和问题，允许更少的关键问题 |
| 只有题名或摘要，申请人尚未核对全文 | 标出未核判断，不能证明独创性或代表作已解决具体难点 |
| 只查引用、只看两条复审意见 | 分别限制在核查报告和原意见范围，不改论文或文库 |
