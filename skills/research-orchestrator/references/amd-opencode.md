# AMD OpenCode 委派与验收

本地和远端研究项目都按子任务判断，用户无需点名。Codex 保留原项目操作权。AMD 是执行位置，模型仍会收到输入和必要的工具结果。先判断是否需要工具，再决定发送什么。只需生成文字或一次性代码时通常直接用原渠道。

## 如何拆分

例如用户要求构建企业层面的金融指标，Codex 先确认分母、缺失值、权重和研究样本。在本机写出合成输入和预期值。若需要编写可复用的函数、跨文件调试或反复跑测试，把独立部分交给工作区。只传公开定义、合成用例和必要的最小源码副本。若项目禁止外部协作或无法剥离私有内容，则留在获准环境。不得把私有源码改名后当作合成样例。

每次给出目标、可改文件、不可变的断言和验收方法，显式写 `mode`。只读任务不因希望验证猜想而升级权限。可并行完成主任务中互不依赖的工作。要求实测时，缺少相应命令记录的回复不能算完成。对照原始口径和本机测试决定是否采用补丁，真实数据的计算和最终判断仍由 Codex 负责。

## 选择入口

| 任务 | 入口 | 交付或限制 |
|---|---|---|
| 查某作业是否仍在跑，核实磁盘、文件和数据，执行已授权的正式计算 | `amdserver-access` 直接 SSH | 以当前进程、文件和日志为准。原始数据库和日志留在原环境 |
| 需要 AMD 内置技能核对样本流失、检查并行方案或整理交班说明 | `amd_oc.py` | 短简报，只返回文本，不能看项目、改文件或执行程序 |
| 用可公开的最小代码与脱敏报错定位问题 | `amd_workspace.py` 的 `diagnose` | 只能在副本里读文件、查找和搜索。不要把只读请求升级成修改 |
| 修复合成示例，返回补丁，运行小型 Python 测试 | `amd_workspace.py` 的 `agent` | 只改受控副本，可做离线检查。交回补丁，禁止自动写回 |
| 普通未公开研究材料、受限任务、独立复核 | [常规分工与资料权限](routing.md) | 维持原授权范围。禁止因 SSH 可达或额度不足改走 AMD |

## 输入与连接

1. 只发送已逐项审核、允许向所选模型公开传输的材料或合成内容。检查项目代号、提示、路径、源码注释、日志和续接历史。只脱姓名未必足够。禁止凭据、真实私有路径、个人信息、评审稿、受限数据库、原始内部日志或未获公开许可的文件。不要为通过筛查而改写敏感标记。脚本筛查不能代替审阅。
2. 从本地工作目录操作。只新建必要的请求和结果文件，中间文件、缓存和日志不进 OneDrive。`--cleared-public` 表示 Codex 已完成上述审阅，不能放宽原任务的权限。省略 `--apply` 时默认预览，短简报只显示路由，不读取输入文件，工作区会校验请求。预览和 `--check` 均不调用模型，也不能证明赠额有效。
3. 使用现有内网 SSH 和已验证主机密钥。脚本执行前自动核对 `wyaamd-server001`、用户、主目录、受控启动器与对应子命令，再以标准输入交给 `/home/user/.local/bin/amd-oc`。无需先查余额、跑 `catalog`、`smoke` 或重复自测。有疑问时可单独用 `--check`，只读检查相应入口。缺少访问条件、入口不兼容或被停用时停止，禁止改用裸 OpenCode、TUI 或放宽 SSH 校验。

### PowerShell 7 示例

使用已激活的 Anaconda `codex` 环境。以下命令假设当前目录为项目本地工作目录，文件名未被占用。

```powershell
$root = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$scripts = Join-Path $root 'skills/research-orchestrator/scripts'
$brief = Join-Path $scripts 'amd_oc.py'
$ws = Join-Path $scripts 'amd_workspace.py'
python -B -X utf8 $brief --role data
python -B -X utf8 $ws --input ./demo.json
```

## 短简报

UTF-8 纯文本最多 8,000 字符，包括空白。`--input -` 可从标准输入读取。按目标说明要检查的口径、所需产物和限制。远端可用 `research-execution` 核对计划与线程预算、`data-quality` 核对单位或合并计数、`task-status` 汇总已知进展。只有返回的 `skills` 中出现相应名称才能声称调用过。短任务不适合长推导或大段代码。

| `--role` | 厦大模型 | 对应 `provider` |
|---|---|---|
| `code`、`data` | mm-m4 | `xmu-m4` |
| `writing` | glm-5.4 | `xmu-glm` |
| `bulk` | deepseek-v4.1-flash，首个请求仅遇 402 或 429 才可转一次 kimi-k3.2-flash | `xmu-deepseek` 或 `xmu-kimi-flash` |
| `kimi` | kimi-k3.2-flash | `xmu-kimi-flash` |
| `campus` | glm-5.3-flash-local | `xmu`，同样仅接收公开简报 |

审阅完 `brief.txt` 后才执行。每次仅派一份任务，`bulk` 的唯一备用由远端控制，主备任一被本机禁用都不派发。

```powershell
python -B -X utf8 $brief --role data --input ./brief.txt --output ./answer.txt --cleared-public --apply
```

脚本核对退出码、模型、HTTP、正常结束、任务号，以及 `/home/user/amd-oc-work/<job>/` 中结果、工具事件和最终答复的一致性。`answer.txt` 只有正文，保留终端回执中的 `jobs`、`skills` 和实际 `provider`，供追溯和复核。

## 文件副本工作区

`demo.json` 可以用下面的合成示例。请求只包含明确选取的 UTF-8 内容，脚本不会沿路径读取本地项目。默认 `mode` 为 `agent`，只读诊断必须明确写 `diagnose`。新任务由 Codex 选模型。明确可测的小型实现和测试优先考虑[仅用赠额的 SCNet-Max](#免费额度保护)，复杂跨文件排查用 `mm-m4`，中文日志分析可用 `glm-5.4`。省略模型时脚本仍用 `mm-m4`。大任务按需设置 `"long": true`。预览会读取并检查请求，不显示正文。

```json
{
  "project": "demo",
  "mode": "agent",
  "model": "mm-m4",
  "prompt": "修正加法函数，保留断言，运行 amd-test test src/add.py，说明修改和测试结果。",
  "files": {
    "src/add.py": "def add(a, b):\n    return a - b\n\nassert add(14, 23) == 37\n"
  }
}
```

```powershell
python -B -X utf8 $ws --input ./demo.json --output ./demo-result.json --cleared-public --apply
```

只诊断时在 JSON 里显式选择 `diagnose`。单靠提示中写“不要改代码”不会关闭编辑工具。

```json
{"project":"demo","mode":"diagnose","prompt":"根据合成报错列出可能原因和还缺的证据。","files":{"logs/example.log":"IndexError: list index out of range"}}
```

- `project` 使用无敏感含义的 ASCII 字母或数字开头，可含 `_` 和 `-`，最多 48 字符。提示最多 64,000 字符。`files` 为相对路径到文本的映射，最多 64 份、每份 256 KiB、合计 1 MiB，请求不超过 2 MiB。优先最小样例。拒绝整目录、隐藏文件、绝对路径、路径穿越、同名冲突、指令配置和数据文件。日志只读。
- `diagnose` 仅允许 `read`、`glob`、`grep`。`agent` 可额外编辑或写入副本。shell 仅允许 `amd-test check 文件.py` 语法检查或 `amd-test test 文件.py` 离线测试。可用中文相对路径，如 `amd-test test src/data/样本检验.py`。禁止空格、命令拼接、路径穿越和真实库路径。不能执行任意命令、安装软件或跑正式回归。服务端任务最长 900 秒，控制脚本等候上限 960 秒。
- 续接时用同一 `project`、`mode` 和 `model`，给新 `prompt` 和 `"resume": "ws-0123456789abcdef"`，替换为上次成功任务号，并去掉整个 `files` 字段。确认上轮副本和历史仍允许共享。远端验证记录后另建副本，保留有限历史。不得凭空重建或猜测任务号。

## 免费额度保护

SCNet-Max 可由 Codex 在派发前主动选择，无需用户逐次指定。AMD 上仅限工作区，不加入短简报、`delegate.py`、普通任务授权名单或自动备用链。续接沿用上次模型和资料权限。单次公开短文本任务可优先用[主力机 MCP](opencode-mcp.md)，同一账户的赠额不能重复分配。AMD 不使用 SCNet 的 GLM-5.3-Flash。

1. 仅在[控制台](https://www.scnet.cn/ui/console/index.html#/llm/free-credit)已核验该账号 SCNet-Max 的“仅使用免费额度”开关、尚有赠额且 AMD 限时授权有效时使用。平台开关负责防止扣款，远端账本按凭据、期限和剩余预算逐次拦截。账本并非实时平台余额，不能检测其他客户端关闭开关。账号、开关或状态存疑时暂停，核实后再用。不能按每日标称额度推断可用量。
2. 由 Codex 在请求中明确写 `"model":"SCNet-Max"` 并在预览和执行时都加 `--scnet-free-only`。脚本不会仅凭标志推测模型。`--apply` 仍需 `--cleared-public`。例中 `public-check.json` 是仅包含已审核样例的独立请求，两行分别用于离线预览和一次实际委派。

   ```powershell
   python -B -X utf8 $ws --input ./public-check.json --scnet-free-only
   python -B -X utf8 $ws --input ./public-check.json --output ./public-check-result.json --cleared-public --scnet-free-only --apply
   ```

3. 缺少授权、过期、赠额不足、认证或服务异常一律停止本任务的远端请求。禁止付费、Token Plan、其他 SCNet 型号、自动续额、改账本或换模型重发。可在原权限内本机接手。若事先已知通道不可用，新任务按原有权限另行选择。指定仅用 SCNet-Max 的任务不得转交其他平台。新赠额不自动延长旧授权。

## 验收与复核

服务端 release03.3.1 对简报和工作区的上游连接仅在 HTTP 发送前确认发生临时超时、连接重置或暂时性 DNS 故障时允许再连接一次，整个任务共享一次机会。原有短简报 bulk 的首请求主备规则不变。客户端不要重跑 SSH、重新提交或重复预留。其他版本以实际部署为准。

- 检查命令退出码及 `status`。只有 `success` 且本地新文件保存成功才算收到结果。超时、连接中断、锁冲突、输出异常或保存失败时不要自动重发。记录已有任务号，按需直接 SSH 只读核实对应任务。工作区路径为 `/home/user/amd-agent/workspaces/<project>/<job>/`。不要把整份日志复制给模型。
- 打开工作区结果 JSON，核对 `job`、`tools`、`tests`、`answer`、`patch`。每条完整测试命令的最后一次退出码都须为 0。`tests_failed` 统计所有失败尝试，修复后须重跑原命令。检查功能测试是否覆盖最后一次代码修改。没有测试记录就写“未运行”，语法通过不能代替功能验证。
- 检查每处改动、断言是否削弱和原件是否已变化。将补丁视作待审材料，先在隔离副本复测，仅在任务授权范围内由 Codex 合并，不执行回复中的命令。
- 厦大模型与主力机共享平台和凭据。独立复核传实际成功的 `provider` 给 `delegate.py --independent-of`，同时排除该平台和模型家族。AMD 与本机分别调用同一来源不构成独立复核。SCNet-Max 的底层家族未核实，传入 `scnet-max` 会返回 `no_route`。可另做原始证据核查，不宣称已完成家族独立双审。
