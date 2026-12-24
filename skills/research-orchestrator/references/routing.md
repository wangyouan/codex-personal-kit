# 直接派发与错误切换

## 资料权限

- `local` 是默认范围，只走本机 Ollama。仅限校内和本机用 `campus`。该范围基础执行依次选校内 `xmu` 和本机千问，审核等非基础任务只走本机。校内地址不保证其余模型都部署在校内。材料禁止离开校内时不可改走外部服务。
- `public` 用于允许公开传输的任务，按本机偏好或默认顺序直接尝试。仅有指定服务许可时用 `approved` 并明确提供 `--providers`。名单是严格有序的白名单，不追加默认备用。只获 Google 许可时可列 `agy-helium`，如需多个档位逐个列出。
- `--role` 默认是 `execute`。显式选择渠道时也要指定正确角色，避免把审核当执行。原来的代码检查改用 `code-review`。本地及限校内任务须指定 `--output` 新文件，其他受限答复也应使用该选项。每次仅处理一份简报，默认不向外部模型开放项目或工具。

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

`public` 仅对公开任务的自动派发生效。每个角色可重排或缩短下表的候选名单，未列出的角色沿用默认顺序。`disabled` 适用于所有范围、备用和诊断。显式名单命中停用项会整次拒绝，返回 `provider_disabled`。配置无效时返回 `invalid_preferences`，自动名单为空时返回 `no_route`。先修复配置或由 Codex 在原权限内处理。不要为绕过限制改用其他入口。

改动后用 `delegate.py --scope public --role execute` 等命令预览受影响角色，不加 `--check` 或 `--apply`。预览不查询额度。常规任务照常直接执行。

## 公开简报的默认主备顺序

先按工作内容分档。已知列和规则的去重、分组、排序走 `organize`。需要判断口径、构造跨期权重或处理多表关系时再用 `data`。改写程序走 `code`，评价现有程序走 `code-review`，算式复核走 `check`。对于前后相继的编写和审核，给审核者原始规格和候选产物，不附执行者的自我评价。

`agy-helium` 和 `agy-helium-high` 都指向 High。切换档位不能算独立复核。连续抽取规则明确的同构记录可用 `bulk`，把歧义项单列给 Helium，避免逐条启动 CLI。多份合并时保持原始编号和来源，并遵守单份简报的大小及权限限制。

| 角色 | 从左到右，首次成功即停 |
|---|---|
| `execute` 常规执行 | Helium High → 厦大 M4 → CodeBuddy M4 |
| `organize` 整理 | Helium Medium → Helium High → 厦大 GLM-5.4 |
| `extract` 基础摘录 | Helium Low → Helium Medium → 厦大 GLM-5.4 |
| `bulk` 大批量低成本分类 | 厦大 DeepSeek Flash → Helium Low → 本机千问 |
| `code` 编程 | Helium High → CodeBuddy M4 → 厦大 M4 → Kimi |
| `data` 复杂数据 | Helium XHigh → CodeBuddy M4 → 厦大 M4 |
| `review` 论文审阅 | CodeBuddy M4 → CodeBuddy GLM-5.4 → Kimi → Neon High |
| `code-review` 代码审阅 | CodeBuddy M4 → CodeBuddy GLM-5.4 → Kimi → 厦大 M4 |
| `check` 数值复算 | 厦大 M4 → 厦大 GLM-5.4 → CodeBuddy M4 |
| `theory` 理论与反例 | Neon High → Kimi → CodeBuddy M4 → 厦大 M4 |
| `writing` 中文 | CodeBuddy GLM-5.4 → 厦大 GLM-5.4 → CodeBuddy M4 → Kimi |
| `email` 只拟稿 | CodeBuddy GLM-5.4 → Helium High → 厦大 GLM-5.4 |
| `english` 英文 | Kimi → Neon High |

Flash 只允许用于 `execute`、`organize`、`extract`、`bulk` 四类基础任务。审核、复算、写作、数据分析和代码任务无论自动还是显式主备，均在读取材料前排除 Flash。私密内容无法派给强模型时由 Codex 本地处理。

## 调用

在本地工作区使用 PowerShell 7 和 Python 3.10+。`$python` 为本机解释器，`$worker` 为本技能下的 `scripts/delegate.py`。输入 UTF-8 简报最多 16 KiB，省略文件名时从标准输入读。不要把凭据或简报内容放在命令行参数里。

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
# 分别向两个获准模型独立派发，双审要做两次
& $python -B -X utf8 $worker --scope approved --role review --providers codebuddy --input excerpt.txt --output m4.txt --apply
& $python -B -X utf8 $worker --scope approved --role review --providers codebuddy-glm --input excerpt.txt --output glm.txt --apply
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

- 厦大返回 `insufficient_quota` 等明确的账户额度不足错误时，跳过本次其余厦大入口，记录 `skipped_quota`，直接转向名单内其他服务。AGY 明确额度不足时，跳过同一额度池的其余候选，含其他 Helium 档位。CodeBuddy 拒绝时尝试下一项。新任务从指定首选重新开始，不缓存额度状态。
- 仅限流、模型未开放或明确不可用时，尝试下一模型，可继续用同一平台的其他模型。HTTP 429 可能表示限流，不能仅凭这个数字判断整个账户用完。按[厦大接入文档](https://token.xmu.edu.cn/docs)区分错误码。模型正常回答里提到“额度不足”不会触发重发。
- 每个候选至多尝试一次。认证失败、超时、截断、工具越权、请求结果不明或保存失败时停止，避免重复处理。`no_route` 时 Codex 在原权限内接手，无法合规完成则说明缺口。
- JSON 结果的 `routes` 记录尝试和跳过原因。答复带 `provider`、`text` 及可得的 token 数，指定 `--output` 时以 `saved` 替代正文。核实原文、算式和代码后才能采纳。

## 渠道配置

- `xmu-m4`、`xmu-glm`、`xmu-deepseek`、`xmu` 分别对应 `mm-m4`、`glm-5.4`、`deepseek-v4.1-flash`、`glm-5.3-flash-local`。优先使用本机环境变量 `XMU_TOKEN_API_KEY`，Windows 也可从同用户 DPAPI 保护的 `~/.gemini/config/local/xmu-token.credential.xml` 读取。密钥、登录和配置不随技能同步。
- Google Antigravity 的 `agy-helium` 是 High。四档均可以 `agy-helium-low`、`agy-helium-medium`、`agy-helium-high`、`agy-helium-xhigh` 指定。禁止在同一名单中重复列两个 High 别名。脚本核对 CLI 的 init 模型标识。`agy-neon` 对应 Neon High。兼容旧入口 `agy-claude`、`agy-gemini`，分别用 `claude-sonnet-5-5-low` 和 `gemini-4-neon-low`。会话设置 `useG1Credits=false`，使用[单轮输入](https://antigravity.google/docs/cli/headless/)及[权限规则](https://antigravity.google/docs/permissions/)。
- CodeBuddy 审核用 `codebuddy-kimi`（`kimi-k3.1-pro`）和 `codebuddy`（`minimax-m4`）。`codebuddy-glm`（`glm-5.4`）用于复审、中文写作和邮件拟稿。`codebuddy-free`（`hy4flash-free`）只允许明确指定的简单摘录或批量分类，不能作为审核主备。Windows 使用已安装的 npm 入口及 Node。关闭内置工具、额外 MCP 和会话持久化。按流式事件核对模型和最终结果，无法确认模型时停止。临时目录不能隔离用户级配置、钩子或供应商留存。
- `ollama` 仅访问 `127.0.0.1:11434`。发送材料前确认是本地 GGUF 标签 `qwen3.5:9b-q4_K_M`，拒绝云端标识，不代下载。

## 仅在用户要求时诊断

用户只问模型或额度时，单独用 `--check` 读取 AGY 用量和厦大模型目录，必要时用 `--providers` 限定查询渠道。这个模式不读简报，不生成内容，不决定后续请求能否执行。厦大模型目录不返回余额，CodeBuddy 无可靠余额时报告未知。普通复算使用 `--role check --apply`，不运行诊断。
