# 个人技能分工与试用

先看要交付什么，再选对应工具。用户指定的软件、文件、样本、归档位置及停止点优先。一个任务有多个交付时，只在需要的阶段交接。读取说明不启动实证、发送邮件、编辑文库或归档。

所有研究项目，包括本机项目，先由 [research-orchestrator](../skills/research-orchestrator/SKILL.md) 按子任务判断。符合资料要求、能独立验收且确需访问文件或运行测试的任务优先交给 [AMD OpenCode](../skills/research-orchestrator/references/amd-opencode.md)，无需用户点名。研究判断和真实数据处理继续走原分工。仅作判断时不连接服务器。

已授权主力机拆分新任务时，优先把可公开传输或合成的高难度子问题交给 [GPT 赠额入口](../skills/research-orchestrator/references/openai-api.md)。已授权的短简报优先用 [OpenCode MCP](../skills/research-orchestrator/references/opencode-mcp.md) 的 `openai-astra`。只有另行授权的[本机 CLI](../skills/research-orchestrator/references/local-opencode.md) 使用 `--provider openai-auto --grant-only`。按任务选定一个实际模型，Astra 做理论反例、识别审查、数值复算和疑难代码，Terra 做复杂证据提取与歧义判读。独立且可等待的同类复杂记录优先原生 Batch。仅限无付费来源的原授权，禁止查余额、付费回退和重发。备用机和服务器不部署。

常规公开或合成短简报优先按上文 MCP 入口选 `scnet-max`。[直连](../skills/research-orchestrator/references/scnet-direct.md)与批处理保留原有范围。SCNet-Max 承担有明确验收标准的小型编程、编写测试和公开资料结构化，GLM-5.3-Flash 仅做低风险分类整理。只用赠额，保留各端保护和内部结算，无自动备用。普通未公开材料不送 SCNet。

GPT 与 Codex 同平台同家族。需要异平台复核时，用真实前序来源同时排除同平台和同家族。例如对 Astra 的公开识别分析可用厦大 Kimi Pro 和 `--independent-of openai-astra`。若前序包含 Codex，也一并列出。本机临时停用、普通稿件授权和原有批量任务均保持不变。

## 近期跨机分工 20261230-v1

启用[这份临时配置](../config/research-20261230-v1.psd1)后，研究项目按设备已获授权的入口执行，直至用户另行调整。Codex 组织任务、判断和验收。适合 SCNet 的任务按上文分派。厦大 M4、GLM-5.4 和两种 Flash 分别负责复杂编程与数据、提取整理和批量摘录。Antigravity 留给研究讨论、复杂判断、独立复核或需要另一种观点的场合。常规中英文写作优先由 Codex 完成。rc8 的 `english` 仍是外派角色，仅需另一种英文表达时才选。正式审核使用复核角色和实际前序来源。

用户统一分配额度并通知变更。执行进程不主动查账，不做逐项用量或花费统计与汇报，不增设余量门槛。日常跳过参考文档里的管理诊断和人工用量核对。已有免费保护、授权检查、自动结算、异常停用和审计能力全部保留。无授权的入口跳过，SCNet 失败不重发。不会因此停下无关工作。

### SCNet 故障由技能维护对话统一处理

所有项目遵循[故障分流规则](../rules/scnet-incidents.md)。只报模型、设备入口、失败时间、错误阶段或代码、发送状态和必要的脱敏证据。项目不自行查账、重测、解锁或补发。Windows 直连的 `hold=frozen` 仅影响本笔，其他独立任务可继续使用原模型。若触发安全停用则暂停该入口。已启用近期分工的设备也按下方命令更新一次。安装器会把同一份规则加入本机全局指导，不复制任何故障记录。

### 另一台设备的同步与回退

两机使用同一份仓库文件。由一端维护，另一端只在本地安装。此配置随仓库分发，普通安装、导出和技能快照切换都不会自行改变临时偏好。先在仓库根目录用 PowerShell 7 预览，确认当前设备没有待保留的技能差异后再应用。离线校验默认使用用户目录下 Anaconda 的 `codex` 环境，找不到时使用当前 `python`。环境在其他位置时，两条命令都加 `-ResearchPython` 指定该环境的解释器路径。

```powershell
.\scripts\install.ps1 -SkillName research-orchestrator -ResearchProfile 20261230-v1 -DryRun
.\scripts\install.ps1 -SkillName research-orchestrator -ResearchProfile 20261230-v1 -Apply
```

安装器将研究指导合入本机 `AGENTS.md`，将角色顺序与已有 `research-orchestrator.json` 中的候选取交集，保留停用项。没有共同候选或本机指导区块已改时先解决差异。既有 `routine` 授权单独生效。不同设备可用渠道可以不同。不要复制另一台设备的偏好文件、白名单、凭据、账本或授权，不因安装取得 SCNet 直连或 AMD 权限。

再预览应为零改动。新会话读取指导，之后的派发读取本机偏好。可用本机已配置的 Python 运行 `delegate.py --scope routine --role code` 离线预览，不加 `--apply` 或 `--check`。如需回退，核对安装后有无新编辑，从安装器打印的本机备份目录按文件还原，新增文件只撤销本次新增内容。单独切换 rc8 快照不会撤销此配置。

## 日常入口

| 想做什么 | 首选 | 分界 |
|---|---|---|
| 分工、交叉复核、切换备用模型 | [research-orchestrator](../skills/research-orchestrator/SKILL.md) | 普通工作含本人未发表研究，按[本机授权与偏好](../skills/research-orchestrator/references/routing.md#本机偏好)直接分工。高度敏感材料不外发，校内或指定服务限制优先。按[交叉审核规则](../skills/research-orchestrator/references/routing.md#交叉审核)同时排除已用平台和模型家族，由 Codex 对照原始证据验收 |
| 比较研究问题、文献新意、数据可行性 | [econ-fin-research-design](../skills/econ-fin-research-design/SKILL.md) | 讨论机制可停在构想，正式模型交给理论技能 |
| 中文或英文论文、回复审稿人 | [econ-fin-writing](../skills/econ-fin-writing/SKILL.md) | 中文强调制度与政策，英文强调理论预测和证据。原样翻译不重构主张 |
| 基金选题、科学问题、研究基础和内部评阅 | [econ-fin-grants](../skills/econ-fin-grants/SKILL.md) | 同一选题可复用论文的事实，另核对年度指南、相近立项、政策需求和申请人积累 |
| 预算核算、申请代码、标书润色、技术路线图、机制图 | [econ-fin-grants 的五个模块](../skills/econ-fin-grants/SKILL.md#根据申请人当前需要选择) | 可单独调用，绘图也适用于开题和论文。只安装主入口即可 |
| 实证、清洗、方法选择、估计或复现 | [econ-fin-empirical](../skills/econ-fin-empirical/SKILL.md) | 没指定工具时自行选择。只审查代码或看日志时不重跑 |
| 正式审稿、复审 | [academic-paper-reviewer](../skills/academic-paper-reviewer/SKILL.md) | 审稿只读，给作者的报告与给编辑的意见按要求分开 |
| 理论模型、均衡、证明 | [theoretical-economics-orchestrator](../skills/theoretical-economics-orchestrator/SKILL.md) | 日常默认 L2，查假设、边界和可检验预测。局部推导不创建项目，完整项目按指定阶段交付 |
| Lean 形式化、机器证明 | [formal-econ-lean](../skills/formal-econ-lean/SKILL.md) | 明确要求或 L4 核心命题才启动。区分数学证明、原文忠实度与经济含义 |
| 主题提取、系统综述或核对正文引用 | [systematic-literature-review](../skills/systematic-literature-review/SKILL.md) | 区分 scope、review、alignment。查错不自动修文，少量近邻核查留在研究设计 |
| 文库分类、去重、元数据检查 | [zotero-librarian](../skills/zotero-librarian/SKILL.md) | 仅阅读参考文献不变更文库 |
| 美国上市公司原始披露、申报表和 XBRL | [sec-edgar](../skills/sec-edgar/SKILL.md) | 核对原始文件版本和时点，后续数据合并与估计另处理 |
| 基于已有结果制表、转换与检查 | [format-econ-fin-tables](../skills/format-econ-fin-tables/SKILL.md) | 审表只报告差异，缺组间检验不补跑 |
| 学术会议 Beamer 幻灯片、讲稿 | [build-conference-latex-slides](../skills/build-conference-latex-slides/SKILL.md) | 只要讲稿时不改幻灯片，远端更新与归档按授权操作 |
| 中文邮件的措辞与语气 | [chinese-email-writing](../skills/chinese-email-writing/SKILL.md) | 有足够原文时直接拟稿，不访问邮箱 |
| 厦大邮箱查询与操作 | [xmu-mail](../skills/xmu-mail/SKILL.md) | “查来信并拟回复”可以读信和拟稿，发送需另有授权 |
| 会议或面谈音频 | [audio-transcribe-archive](../skills/audio-transcribe-archive/SKILL.md) | 本机转录、校对、归档及人员状态维护分别按任务处理 |
| 查笔记或维护笔记 | [joplin-notes](../skills/joplin-notes/SKILL.md) | 更新现有笔记优先定位原条目，查读不写入 |
| 沉淀到指定的项目指南 | [guide-updater](../skills/guide-updater/SKILL.md) | 一次写作反馈不自动推广到其他项目 |
| 在 AMD 服务器上直接运行作业或查数据 | [amdserver-access](../skills/amdserver-access/SKILL.md) | 沿用现有 SSH 和项目数据权限，严格核验主机密钥和主机名。查询、传输与交给模型处理分别核对授权 |
| 交给 AMD 服务器上的 OpenCode 处理 | [research-orchestrator 的 AMD 命令](../skills/research-orchestrator/references/amd-opencode.md) | 沿用严格 SSH 校验，先审查全部内容，仅限公开或合成材料。短简报用 `amd_oc.py`，只走厦大。指定 UTF-8 文件副本用 `amd_workspace.py` 做 `diagnose` 或 `agent`，建议和补丁交回本机，不自动应用 |
| 绿联 NAS 文件与共享盘 | [ugreen-nas-access](../skills/ugreen-nas-access/SKILL.md) | 在已有授权范围内定位 SMB 数据，项目缓存和日志留本地 |

AMD 工作区由 Codex 按任务主动选模型。具备断言的小型实现和测试优先考虑[仅用赠额的 SCNet-Max](../skills/research-orchestrator/references/amd-opencode.md#免费额度保护)，复杂跨文件问题优先厦大 M4，中文日志诊断可用 GLM。SCNet-Max 无需用户点名，控制脚本仍要求显式模型和 `--scnet-free-only`。免费条件不满足即停，不切付费或重发。两条命令独立于 `routine`。厦大任务后续复核按实际返回的 `provider` 排除已用平台和模型家族。SCNet-Max 的模型家族未经核实，不能据此认定复核独立。

论文、基金与共用选题核查的实例见[研究指南](research-skills.md)。

## 计量方法与软件

| 需要什么 | 先确认 | 软件差异与交付 |
|---|---|---|
| [面板、固定效应与 PPML](../skills/econ-fin-empirical/references/panel.md) | 剩余变异、权重、分离、簇数 | 新常规高维固定效应可优先 Stata，已有 R 或 Python 项目沿用原实现 |
| [DID](../skills/econ-fin-empirical/references/did.md) | 暴露、对照、提前反应、目标效应 | 不同包对未处理组编码、参照期和聚合的处理不同 |
| [IV](../skills/econ-fin-empirical/references/iv.md) | 工具来源、排除限制、第一阶段、弱识别 | 核对实际估计行、诊断统计量及默认方差修正 |
| [RDD](../skills/econ-fin-empirical/references/rdd.md) | 阈值、处理方向、依从性与局部支持 | 对齐 h、b、核与阶数，核对偏差校正和稳健区间 |
| [合成控制、合成 DID、DML、因果森林](../skills/econ-fin-empirical/references/extensions.md) | 供体资格、处理结构或样本切分与目标人群 | 按实现核对方法适用范围，避免用相似命令替换估计对象 |
| [跨软件复现](../skills/econ-fin-empirical/references/reconciliation.md) | 原程序、样本和对照基准 | 依次定位样本、点估计、协方差和呈现差异 |

三个软件入口仍可直接使用。[stata-regression-workflow](../skills/stata-regression-workflow/SKILL.md) 负责 do 文件、命令、批处理和日志。[r-econometrics](../skills/r-econometrics/SKILL.md) 负责 R 包、公式与诊断。[pyfixest](../skills/pyfixest/SKILL.md) 负责 Python 中 PyFixest 支持的模型。普通 Python 数据构造不依赖它。明确要求搜索 DID 候选时，另用 [auto-mining-did](../skills/auto-mining-did/SKILL.md) 记录允许的维度、预算和全部候选。指定多组结果或比较几种估计量本身不代表授权搜索。

**可以直接试用**

- `用 $econ-fin-empirical 看这份县级面板适合哪种 DID，政策分期覆盖。先只解释哪些时期还能识别，不跑。`
- `按原 do 文件的 IV 口径在 R 复现。先查有效样本，再对照第一阶段和聚类标准误。不新增检验。`
- `按给定阈值做模糊断点，软件你选。分别报告第一阶段和局部处理效应，注明有效样本、带宽和区间口径。`
- `只查这张表与原日志是否一致，列出无法核对的数字，不改表。`

## 兼容、外部与暂停条目

当前清单为 **27 个自管包、17 个外部引用、10 个归档项**。前三个旧调用保留原执行路径与显式调用策略。外部引用保持原版本，旧国自然源码已移到 [archive](../archive/)。清单登记与本机可调用情况需要分开核对。

| 组别 | 名称与用途 |
|---|---|
| 兼容入口（计入自管） | `stata-runner` 指向 Stata 主入口。`get-review-theme`、`check-review-alignment` 分别对应文献入口的 scope、alignment |
| 外部写作与科研 | `humanizer` 仅供通用表达调整。`academic-research-suite` 已登记，本次未发现安装入口，个人工作流无需依赖它 |
| 上下文 | `context-fundamentals` 基础、`context-degradation` 诊断、`context-compression` 压缩、`context-optimization` 优化 |
| 记忆与文件 | `filesystem-context` 文件上下文、`memory-systems` 记忆系统、`latent-briefing` 智能体交接。与 Joplin 业务笔记、研究数据归档分开 |
| 智能体开发 | `project-development` 项目设计、`tool-design` 工具设计、`multi-agent-patterns` 协作架构设计、`harness-engineering` 运行框架、`hosted-agents` 托管执行 |
| 智能体评估与行为 | `evaluation`、`advanced-evaluation` 用于系统评测和模型评分，`bdi-mental-states` 用于智能体信念与意图建模。期刊审稿、基金自查分别走专用入口 |
| 旧国自然 | `nsfc-abstract`、`nsfc-justification-writer`、`nsfc-research-content-writer`、`nsfc-research-foundation-writer`、`nsfc-qc`、`nsfc-reviewers`、`nsfc-ref-alignment`、`nsfc-length-aligner` 继续暂停安装及回备。本机旧入口已收入 [v1.0.0 快照](releases.md)。基金申请使用 `$econ-fin-grants` |
| 仅归档 | `jf-writing-style-guide` 的常用写作任务由论文技能覆盖。`csmar-proxy-download` 保留下载流程记录，未启用 |

详细记录见[技能清单](skill-inventory.md)与[计量对照记录](empirical-checks.md)。
