# 直接派发与错误切换

本页的命令适用于 `delegate.py`。已授权的短简报优先按 [OpenCode MCP](opencode-mcp.md) 直接调用，不把 MCP 目的地放进本脚本的备用链。先按[技能入口](../SKILL.md#所有研究项目的默认分工)拆分任务。已授权主力机的高价值公开或合成任务优先使用 GPT。其余工作由 Codex 判断是否有适合[主力机直连 SCNet](scnet-direct.md)或[AMD OpenCode 工作区](amd-opencode.md)的独立子任务。两条路径仅接收审核过的公开内容或合成样例。SCNet 只用赠额，失败即停止该请求。[单笔冻结](scnet-direct.md#故障分流)不影响其他独立任务。`scnet-max` 与 `scnet-glm-flash` 仅供 `disabled` 和 `--independent-of` 使用，不加入常规目的地、`routine` 或备用链。前者家族未知时停止独立审核，后者排除 GLM 家族。

独立长推理先选[可验收的 Harness](#长任务分段与验收)。主力机[OpenAI 赠额入口](openai-api.md) 独立于本脚本。以下限制适用于 `delegate.py`。`openai-astra` 和 `openai-terra` 只可作为本机 `disabled` 项或复核前序来源，`codex` 仅作前序来源。三者统一按 OpenAI 平台和 GPT 家族排除。默认顺序、`--providers`、`routine` 及备用链均不新增 OpenAI。

[本机 OpenCode](local-opencode.md) 专用的 `xmu-kimi-pro`、`xmu-doubao-pro`、`xmu-qwen-max`、`xmu-doubao-turbo`、`xmu-glm53` 在 `delegate.py` 中仅用于 `disabled` 和 `--independent-of`。均属厦大平台，分别归入 Kimi、豆包、千问、豆包和 GLM 家族。不得作为直连目的地，不能加入普通材料授权或备用链。

## 资料权限

- 普通工作直接用 `routine`。本人未发表的文稿、标书和一般往来可按本机授权分工。只发完成任务所需的简报。模型调用不会把文稿公开发布，但会把简报传给选定的服务，服务商可能留存内容。
- 先检查将要交给模型的实际内容，包括列名、文件路径和上下文。学生约见可用“学生甲、周三下午”等代称拟稿，本机再补姓名和地址。成绩明细、可关联身份的评价和学校账号留在本机。对受限微观数据，可给出获准的字段说明、合成样例或汇总量，在本机运行代码。保密审稿或另有禁传约定时遵照原要求。
- `local` 只走本机 Ollama，手工调用省略 `--scope` 时也只走本机。不得向任何模型粘贴凭据。脚本对明显的密钥赋值、认证头和私钥标记返回 `credential_detected`，不自动判断个人身份、授权范围和保密义务。
- 仅限校内和本机用 `campus`。基础执行依次选校内 `xmu` 和本机千问，审核等非基础任务只走本机。校园 API 地址不保证其余模型都部署在校内。
- `public` 用于允许公开传输的任务，按本机偏好或默认顺序直接尝试。仅有指定服务许可时用 `approved` 并明确提供 `--providers`。名单是严格有序的白名单，不追加默认备用。只获 Google 许可时可列 `agy-helium`，如需多个档位逐个列出。
- `--role` 默认是 `execute`。显式选择渠道时也要指定正确角色，代码审阅用 `code-review`。`routine`、`local`、`campus` 须指定 `--output` 新文件，其他受限答复也应使用该选项。每次仅处理一份简报，不向外部模型开放项目或工具。

## 本机偏好

脚本每次读取 `$CODEX_HOME/research-orchestrator.json`，未设置 `CODEX_HOME` 时使用 `~/.codex/research-orchestrator.json`。文件可省略。仅在用户要求持久调整时修改，保留其他角色和停用项。配置留在本机，不写入凭据或额度数值。

```json
{
  "disabled": ["agy-claude", "claude-deepseek"],
  "public": {
    "execute": ["xmu-m4", "codebuddy", "agy-helium"],
    "writing": ["xmu-glm", "codebuddy-glm", "codebuddy-kimi"]
  }
}
```

`public` 记录角色顺序，每个角色可重排或缩短下表的候选名单，未列出的角色沿用默认顺序。`disabled` 适用于所有范围、备用和诊断。显式名单命中停用项会整次拒绝，返回 `provider_disabled`。配置无效时返回 `invalid_preferences`，自动名单为空时返回 `no_route`。

`routine` 在同一目录另读 `research-orchestrator.routine.json`。只有用户指定可用于普通材料的渠道才写入，以下仅为格式示例。

```json
{"providers": ["xmu-m4", "xmu-glm", "xmu-deepseek", "xmu-kimi-flash", "codebuddy-kimi", "codebuddy-glm", "codebuddy", "agy-neon", "agy-helium"]}
```

自动派发按角色顺序过滤，首选与备用都受名单约束。显式 `--providers` 也不能越界。个人 DeepSeek Pro 不可加入。文件缺失或名单为空时只用本机千问。本机千问仍受 `disabled` 约束。若用户限制本次材料只能给某个服务，用 `approved` 严格列出获准渠道。名单不随技能同步，版本切换脚本保留这些文件。回退到不支持新渠道的版本前，准备该版本兼容的两份配置，核对是否有后续授权变更，再按对应备份恢复。

改动后用 `delegate.py --scope routine --role execute` 等命令预览受影响角色，不加 `--check` 或 `--apply`。预览不查询额度。常规任务照常直接执行。

## 角色默认主备顺序

先按工作内容分档。已知列和规则的去重、分组、排序走 `organize`。需要判断口径、构造跨期权重或处理多表关系时再用 `data`。改写程序走 `code`，评价现有程序走 `code-review`，算式复核走 `check`。对于前后相继的编写和审核，给审核者原始规格和候选产物，不附执行者的自我评价。

`agy-helium` 和 `agy-helium-high` 都指向 High。切换档位不能算独立复核。连续抽取规则明确的同构记录可用 `bulk`，把歧义项单列给 Helium，避免逐条启动 CLI。多份合并时保持原始编号和来源，并遵守单份简报的大小及权限限制。

| 角色 | 从左到右，首次成功即停 |
|---|---|
| `execute` 常规执行 | 厦大 M4 → CodeBuddy M4 → Helium High |
| `organize` 整理 | 厦大 GLM-5.4 → Helium Medium → Helium High |
| `extract` 基础摘录 | 厦大 GLM-5.4 → Helium Low → Helium Medium |
| `bulk` 同构批量任务 | 厦大 DeepSeek Flash → 厦大 Kimi K3.2 Flash → Helium Low → 本机千问 |
| `code` 编程 | 厦大 M4 → Helium High → CodeBuddy M4 → CodeBuddy Kimi |
| `data` 复杂数据 | 厦大 M4 → Helium High → CodeBuddy M4 → Helium XHigh |
| `review` 论文审阅 | CodeBuddy Kimi → Helium High → Neon High → CodeBuddy M4 → CodeBuddy GLM-5.4 |
| `code-review` 代码审阅 | CodeBuddy GLM-5.4 → Helium High → CodeBuddy M4 → CodeBuddy Kimi |
| `check` 数值复算 | 厦大 M4 → 厦大 GLM-5.4 → CodeBuddy M4 → CodeBuddy GLM-5.4 → Helium High |
| `theory` 理论与反例 | Neon High → CodeBuddy Kimi → CodeBuddy M4 |
| `writing` 中文 | 厦大 GLM-5.4 → CodeBuddy GLM-5.4 → CodeBuddy Kimi → CodeBuddy M4 |
| `email` 只拟稿 | 厦大 GLM-5.4 → CodeBuddy GLM-5.4 → Helium High |
| `english` 英文 | CodeBuddy Kimi → Neon High |

Flash 只允许用于 `execute`、`organize`、`extract`、`bulk` 四类基础任务。审核、复算、写作、数据分析和代码任务无论自动还是显式主备，均在读取材料前排除 Flash。

## 交叉审核

常规任务无需双审。需要复核时，用 `review`、`code-review`、`theory` 或 `check` 检查原始证据与候选成果。若有外部执行者，将其返回的实际 `provider` 传给 `--independent-of`，不要照抄预定首选。脚本会从主备候选中同时剔除前序任务用过的所有平台和模型家族。显式名单、停用项和资料权限先行，过滤后不另加渠道。没有前序编号时脚本无法判断独立性。

- 厦大 M4 写代码，厦大 GLM 与 CodeBuddy M4 分别因同平台和同家族被排除。`code-review` 和 `check` 默认先选 CodeBuddy GLM-5.4，再选 AGY Helium High。
- 厦大 Kimi Flash 做摘录后，CodeBuddy Kimi Pro 也属于 Kimi 家族。校内 GLM 与其他 GLM 同族。AGY 的 Neon 和 Helium 同平台。个人 DeepSeek 两种调用方式共用同一平台。
- 复核用相同的原始要求、数据口径与证据，不附 Codex 的预判或其他审核意见。同时需要复算与两次独立审核时，优先在本机用程序复算，检查比较基准、零值、缺失值与合并键。若使用模型复算且后续审核也须与复算独立，排除名单还应包含该模型的实际渠道。

需要两份独立意见时，下面的例子假定原稿由厦大 GLM-5.4 起草。给两位审核者相同的原始简报，各自作答。第一轮未成功时先处理失败原因，避免重复发送。

```powershell
$first = & $python -B -X utf8 $worker --scope routine --role review --independent-of xmu-glm --input evidence.txt --output review1.txt --apply | ConvertFrom-Json
if ($first.status -eq 'success') {
    & $python -B -X utf8 $worker --scope routine --role review --independent-of "xmu-glm,$($first.provider)" --input evidence.txt --output review2.txt --apply
}
```

备用切换不会多产一份审阅。若无跨平台且不同家族的获准候选，报告 `no_route`，保留已完成的核查，说明缺口。对照原文、代码与计算裁决分歧，不能按票数决定。

## 调用

在本地工作区使用 PowerShell 7 和 Python 3.10+。`$python` 为本机解释器，`$worker` 为本技能下的 `scripts/delegate.py`。输入 UTF-8 简报最多 16 KiB，省略文件名时从标准输入读。不要把凭据或简报内容放在命令行参数里。

## 长任务分段与验收

独立理论设计用 `theory`，论文或代码长审用 `review`、`code-review`，长推理复算用 `check --long`。这些角色默认只保留本机偏好和权限交集内的 CLI，含备用。无合格候选时返回 `no_route`，由 Codex 在原范围核查并说明缺口。仅用户明确指定、已获授权的例外才用显式名单直连。不可借普通写作或执行角色绕过。其他角色的 `--long` 只调预算。SCNet 短结构化提取与按 ID 续跑不变。

1. 能完整表述的公开或合成短简报优先用 [MCP](opencode-mcp.md)。需要较长输入且另获授权时使用[本机 CLI](local-opencode.md)，每段独立 `--job-dir`。需要其他观点或普通授权材料可用获准的 AGY CLI，按编号用 `delegate.py --output` 写不同文件。需要核对多个公开或合成文件时，可另选 [AMD 工作区](amd-opencode.md) 的 `diagnose`，保持严格验主机、授权模型和免费保护。换入口不会改变来源家族或解除供应商上限。
2. 先列独立问题、证据版本和分段交付清单。为每段固定任务 ID 和输入摘要，发送前记录开始，独立保存结果与终态。恢复只发从未开始的段。可用时保留会话或作业号，AMD 仅从已验收成功的 job 按原范围续接新步骤。失败、锁忙、超时、流断、未决或缺段都停下核实，不自动续写、改 ID 重发或跨入口补发。
3. 记录渠道、实际模型、请求上限、可见的终止原因与错误阶段。沿用已有回执和成本审计，不另查余额、估算费用或逐任务报账。OpenAI Responses 检查 `status`、`incomplete_details` 和最终消息，Batch 逐条验收。兼容接口看 `finish_reason`，Claude 看 `stop_reason`，Gemini 看 `finishReason`。长度终止与正常结束分开，推理可能占生成预算。HTTP 200、CLI 零退出或工具完成均不足以证明正文完整。
4. 先看持久化文件，再看预览。分开记录超时、短读、服务端长度上限和格式校验失败。`invalid` 可来自协议、内容或解析失败，缺少原始结束字段就记未知。逐段核对编号、必填字段、末尾标记与推导闭合；CLI 未提供终态时注明并做内容核验。缺项不得宣称完成。

离线教学例。给两段分别约定末行 `END A`、`END B`。终端只显示 A 时，先在两个保存文件中找标记并核对各段证据。B 文件齐全说明预览省略。若 B 只有半段且返回 `length`，记录 B 生成受限。若只有 `invalid`，保留现场，原因待核。

以下预览不读取简报、不发请求。比较普通复算、长复算和同平台排除后的候选。若无合格候选，预期返回 `no_route`。

```powershell
& $python -B $worker --scope routine --role check
& $python -B $worker --scope routine --role check --long
& $python -B $worker --scope routine --role theory --independent-of agy-neon
```

## 输出预算

| 任务角色 | 厦大请求上限（token） | 单个候选等待时间 |
|---|---:|---:|
| `extract`、`bulk` | 4,096 | 150 秒 |
| `execute`、`organize`、`email`、`check` | 8,192 | 300 秒 |
| `writing`、`english`、`code`、`data` | 16,384 | 600 秒 |
| `review`、`code-review`、`theory`，或任意角色加 `--long` | 32,768 | 1,200 秒 |

预算按实际候选分别计算，换模型时保留角色和资料范围。CodeBuddy 和 Helium XHigh 的默认等待时间至少 240 秒。`--timeout` 可覆盖单个候选的等待时间（1–1,200 秒），外层任务也要留足时间。`--xmu-max-tokens` 只调整名单中的厦大候选（1–32,768），显式参数优先于 `--long`。预览或结果中 `max_tokens` 为 `null` 表示沿用客户端或模型本身的输出设置，CodeBuddy、AGY 和本机千问均不套用厦大上限。个人 DeepSeek 仍限 2,048 且仅可点名使用。

厦大请求预算达到 8,192 时使用流式传输，要求正常结束且内容通过检查后才交付。流式报文最多 24 MiB，拼接后正文最多 8 MiB。服务端仍可能有更低限制，推理也可能占用输出量。`routes` 给出每次请求的上限、等待时间和实际耗时。慢模型可能在达到上限前超时。不要从用量推断可见字数。

遇到 `truncated` 时查看 `truncation`。`output_limit` 表示生成长度受限，`response_size` 表示超出接收大小，`short_read` 表示传输不全，`continuation` 表示检测到续写或多条独立回答。有用量时附上输出计数。超时和截断都停止，不自动续写或切换。

CLI 返回成功但 `finish_reason_confirmed` 为 `false` 时，客户端没有明确报告正常结束。长任务可在简报中要求末行标记。逐项核对保存文件中的编号、结尾和关键推导后再交付。标记或内容缺失时报告不完整，不要直接重发。调用前无需查额度或运行预览。

```powershell
# 直接交付执行结果
& $python -B -X utf8 $worker --scope public --input task.txt --output result.txt --apply
# 生成代码。由 Codex 检查后在本地按授权运行
& $python -B -X utf8 $worker --scope public --role code --input spec.txt --output candidate.py --apply
# 长篇写作，保留写作角色和原有模型偏好
& $python -B -X utf8 $worker --scope public --role writing --long --input brief.txt --output draft.txt --apply
# 仅将许可的简报交给 Google，指定高推理档
& $python -B -X utf8 $worker --scope approved --role data --providers agy-helium-xhigh --input task.txt --output answer.txt --apply
# 本机处理涉及个人信息的邮件草稿
& $python -B -X utf8 $worker --scope local --role email --input mail.txt --output draft.txt --apply
# 原代码由厦大 M4 生成。仅允许这两个候选审核，第一位成功即停
& $python -B -X utf8 $worker --scope approved --role code-review --providers codebuddy-glm,agy-helium --independent-of xmu-m4 --input excerpt.txt --output review.txt --apply
```

## 本地表格执行

`--table` 用于 `execute`、`data`、`organize`。只允许 UTF-8 逗号分隔 CSV，可带 BOM。上限 8 MiB、10 万数据行、128 列和 100 万个数据单元格。表头非空唯一，编码为 JSON 后不超过 4 KiB。仅将表头、规则和独立的 `--input` 任务说明交给模型，合计不超过 16 KiB。确认列名和简报本身可以发往所选服务，不要把数据行粘进说明。

```powershell
# task.txt 中可写“按 id 去重保留首行，按 team 汇总 amount，并将行数命名为 rows，按 team 升序”
& $python -B -X utf8 $worker --scope public --table input.csv --input task.txt --output result.csv --apply
```

模型只生成 JSON 操作方案，本地代码校验后执行，拒绝任意代码、额外字段和公式型单元格。先按键保留第一条，随后筛列或分组，最后稳定升序排列。原始列按文本排序，汇总列按数字排序。金额十进制求和，忽略空白并保留零，全组缺失则留空。行数包含缺失。输出为新的 UTF-8 BOM CSV。检查状态、输入行数、去重数和输出文件，复算关键值。不能处理的任务改走 Codex 核实的本地脚本。

不加 `--apply` 时只预览路由，不读简报。新文件已存在时拒绝覆盖。使用 `--output` 时终端只显示状态和计数，答复留在文件中。

## 个人 DeepSeek Pro

个人账户按调用计费，只在用户明确选用且资料准许交给 DeepSeek 时列入 `--providers`。默认顺序不消耗个人余额。可用以下命令之一，普通简报优先直连。

```powershell
& $python -B -X utf8 $worker --scope approved --role review --providers deepseek-pro --input $briefPath --apply
& $python -B -X utf8 $worker --scope approved --role code --providers claude-deepseek --input $briefPath --apply
```

- 两个入口共用 `deepseek-v4-pro` 和同一账户，不能互为备用，也不能算两位独立审核者。若获准在个人额度用尽时改由厦大 M4 执行，可用 `--providers deepseek-pro,xmu-m4`。直连收到 HTTP 402 时按额度不足切换。无法确认的 CLI 错误停止派发。
- 仅从 `DEEPSEEK_API_KEY` 或 Windows 当前用户加密保存的 `~/.gemini/config/local/deepseek.credential.xml` 读取个人凭据。直连使用 [DeepSeek 官方接口](https://api-docs.deepseek.com/zh-cn/)，单次最多 2048 个输出 token。
- `claude-deepseek` 使用 `~/.local/bin` 中原生安装的 Claude Code 和 [DeepSeek 兼容接口](https://api-docs.deepseek.com/zh-cn/quick_start/agent_integrations/claude_code/)。仅对子进程设置地址和令牌。在临时目录做单轮文本核查，禁用工具和会话持久化，不授予项目读写权限。回复来自 DeepSeek Pro。

## 失败处理

- 厦大返回 `insufficient_quota` 等明确的账户额度不足错误时，跳过本次其余厦大入口，记录 `skipped_quota`，直接转向名单内其他服务。AGY 明确额度不足时，跳过同一额度池的其余候选，含其他 Helium 档位。CodeBuddy 仅在明确额度不足、限流或模型不可用时尝试下一项。认证失败、权限不足或不明错误立即停止。新任务从指定首选重新开始，不缓存额度状态。
- 仅限流、模型未开放或明确不可用时，尝试下一模型，可继续用同一平台的其他模型。HTTP 429 可能表示限流，不能仅凭这个数字判断整个账户用完。按[厦大接入文档](https://token.xmu.edu.cn/docs)区分错误码。模型正常回答里提到“额度不足”不会触发重发。
- 每个候选至多尝试一次。认证失败、超时、截断、工具越权、请求结果不明或保存失败时停止，避免重复处理。`no_route` 时 Codex 在原权限内接手，无法合规完成则说明缺口。
- JSON 结果的 `routes` 记录尝试、`platform`、`family` 和跳过原因。预览和失败项中的 `model` 只是请求值。成功前须核对响应或 CLI 事件中的模型标识。元数据只代表服务报告的身份，不能验证底层权重。答复带 `provider`、`text` 及可得的 token 数，指定 `--output` 时以 `saved` 替代正文。核实原文、算式和代码后才能采纳。

## 渠道配置

- `xmu-m4`、`xmu-glm`、`xmu-deepseek`、`xmu-kimi-flash`、`xmu` 分别对应 `mm-m4`、`glm-5.4`、`deepseek-v4.1-flash`、`kimi-k3.2-flash`、`glm-5.3-flash-local`。按[学校使用说明](https://news.xmu.edu.cn/info/1003/542802.htm)限制提交内容。仅 `xmu` 可作为 `campus` 的校内服务。优先使用本机环境变量 `XMU_TOKEN_API_KEY`，Windows 也可从同用户 DPAPI 保护的 `~/.gemini/config/local/xmu-token.credential.xml` 读取。密钥、登录和配置不随技能同步。
- Google Antigravity 的 `agy-helium` 是 High。四档均可以 `agy-helium-low`、`agy-helium-medium`、`agy-helium-high`、`agy-helium-xhigh` 指定。禁止在同一名单中重复列两个 High 别名。脚本核对 CLI 的 init 模型标识。`agy-neon` 对应 Neon High。兼容旧入口 `agy-claude`、`agy-gemini`，分别用 `claude-sonnet-5-5-low` 和 `gemini-4-neon-low`。会话设置 `useG1Credits=false`，使用[单轮输入](https://antigravity.google/docs/cli/headless/)及[权限规则](https://antigravity.google/docs/permissions/)。
- CodeBuddy 论文审核优先 `codebuddy-kimi`（`kimi-k3.1-pro`），代码审核优先 `codebuddy-glm`（`glm-5.4`），`codebuddy`（`minimax-m4`）可作备用。`codebuddy-free`（`hy4flash-free`）只允许明确指定的简单摘录或批量分类，不能作为审核主备。Windows 使用已安装的 npm 入口及 Node。关闭内置工具、额外 MCP 和会话持久化。按流式事件核对模型和最终结果，无法确认模型时停止。临时目录不能隔离用户级配置、钩子或供应商留存。
- `ollama` 仅访问 `127.0.0.1:11434`。发送材料前确认是本地 GGUF 标签 `qwen3.5:9b-q4_K_M`，拒绝云端标识，不代下载。

## 仅在用户要求时诊断

用户只问模型或额度时，单独用 `--check` 读取 AGY 用量和厦大模型目录，必要时用 `--providers` 限定查询渠道。这个模式不读简报，不生成内容，不决定后续请求能否执行。厦大模型目录不返回余额，CodeBuddy 无可靠余额时报告未知。普通复算使用 `--role check --apply`，不运行诊断。
