# 主力机 OpenCode

已获准的单份公开或合成短文本优先用 [OpenCode MCP](opencode-mcp.md)。本文其余命令只适用于另有授权的 [local_opencode.py](../scripts/local_opencode.py) 命令行。两种入口各按自身运行身份和连接条件判断。用户要求只在本地、禁止外发或材料未获公开许可时跳过。不要传私有代码、真实路径、数据库、未公开稿件、评审件、个人信息或凭据。不要把普通 `routine` 授权自动扩展到此入口。Codex 负责判断、拆分和验收。

## 选择来源

下列模型和参数属于 CLI。MCP 只接受当前工具声明和设备均允许的明确型号，不从 CLI 继承目的地。

主力机优先把需要深度推理、证据判断或复杂分类的新任务交给 [GPT 赠额入口](openai-api.md)。Codex 判断材料许可和任务复杂度，选择 `--provider openai-auto --grant-only --task 任务类型`。脚本仅根据下表中的任务类型选定一个实际来源，沿用其停用名单、独立性校验、输出预算和授权。可显式点选下表来源。模型不可用时不自动改投。常规摘录、简单分类、小型测试和需要工具的工作沿用原分工。

| 参数 `--provider` | 实际模型 | 任务及保护 |
|---|---|---|
| `openai-astra` | gpt-6.3-astra | theory、review、check、code-review、code。加 `--grant-only` |
| `openai-terra` | gpt-6.1-terra | extract、classify、organize、evidence。加 `--grant-only` |
| `xmu-kimi-pro` | kimi-k3.1-pro | 识别审查、计量设计、金融理论推导 |
| `xmu-qwen-max` | qwen3.8-max | 公式推导、阈值与数值复算 |
| `xmu-doubao-pro` | doubao-seed-2-1-pro | 中文结果段、供给机制与样本选择解释，需核对因果措辞 |
| `xmu-m4`、`xmu-glm` | mm-m4、glm-5.4 | 复杂编程与数据处理用前者，中文整理和证据定位用后者 |
| `xmu-glm53`、`xmu-doubao-turbo` | glm-5.3、doubao-seed-2-1-turbo | 可选补充，用于有明确验收标准的整理和初稿 |
| `xmu-kimi-flash`、`xmu-deepseek`、`xmu` | kimi-k3.2-flash、deepseek-v4.1-flash、glm-5.3-flash-local | 仅 execute、extract、organize、bulk。最后一个为浮动别名，不用于正式复核 |
| `scnet-max` | SCNet-Max | code、test、structure。加 `--scnet-free-only` |
| `scnet-glm-flash` | GLM-5.3-Flash | classify、organize。加 `--scnet-free-only` |

预览和回执记录实际 `provider`。停用和排除用 `openai-astra` 或 `openai-terra`，不传 `openai-auto`。按实际平台及家族判断独立性。有前序执行者时给 `--independent-of` 传真实来源 ID，多个用逗号连接。OpenAI 与 Codex 同源，不能互作独立审核。SCNet-Max 家族不明时无法确立独立性。AMD 与主力机同一来源也不能算独立。

## 厦大任务选择

以下顺序适用于已经决定使用厦大的任务，包括对 GPT 结果的跨平台复核。先遵守项目授权、设备停用名单和用户偏好。Codex 选定一个 `--provider`，控制器不自动改投。新增的五个入口不加入 `delegate.py` 常规路由，不扩展普通稿件权限，也不改变 AMD 模型列表。

- 审查分期处理、对照组和推断风险时先考虑 `--provider xmu-kimi-pro --task review`，侧重证据定位和样本构成时也可选 GLM-5.4。推导与经济机制选 `--provider xmu-kimi-pro --task theory`，侧重短公式、符号边界和加权复算时可选 `--provider xmu-qwen-max --task check`。复算保留原始算式，由 Codex 独立核数。
- 需要中文结果段或对照不同机制时可选 `--provider xmu-doubao-pro --task writing`。核对事实前提、共同支持和可识别范围。区分样本内关联和因果效应，核对机制检验所需数据是否可得。
- 本机 OpenCode 的短摘录优先 `--provider xmu-kimi-flash --task extract`。固定批量管线仍用原入口和进度目录。Flash 不做审查。通用编程保留 M4，避免让它单次承担整篇长审查。
- 需要独立复核时，若前序来自厦大，按授权选择异平台且异家族的审查来源，例如符合本机偏好的 AGY 审核角色。传入实际来源，所有既有独立性条件都要满足。没有合格来源就由 Codex 对原始证据核验，说明缺口。

## 派发

在项目本地工作区用 PowerShell 7。每段一个固定且全新的任务目录，目录名使用字母数字、下划线或连字符，以字母数字开头。原输入为已审核的 UTF-8 文本。以下示例中 `brief.txt` 应明确要求最后单独一行输出 `END_A`。

```powershell
$py = Join-Path $HOME 'anaconda3/envs/codex/python.exe'
$oc = Join-Path $HOME '.codex/skills/research-orchestrator/scripts/local_opencode.py'
$job = @('--provider','openai-auto','--grant-only','--task','check','--input','brief.txt','--job-dir','review_A','--end-marker','END_A')
& $py -B -E -s -X utf8 $oc @job
# 仅在已核对公开许可和任务范围后执行一次
& $py -B -E -s -X utf8 $oc @job --cleared-public --apply
```

把 `--task` 改为 `evidence` 即选择 Terra。赠额与 SCNet 仅免费参数不能混用。省略 `--apply` 只预览，不联网、不验证余额，不要求常规任务先预览。厦大示例用 `--provider xmu-m4 --task theory`，SCNet 示例用 `--provider scnet-max --task structure --scnet-free-only`。可选 `--ids A,B` 要求输出 JSON 数组，依次含字符串字段 `id`，不带围栏或空行。按需核对其余字段。GPT 和厦大可调 `--max-output`，SCNet 沿用原上限。推理计入生成预算，长任务按独立问题分段。保留原生 [OpenAI Batch](openai-api.md)、[SCNet 按记录续跑](scnet-batch.md)及 [AMD 文件工作区](amd-opencode.md)。

## 边界和验收

- 本机只启用一个受控文本提供方。OpenCode 单任务进程只获一次性本机令牌，临时接口仅绑定 `127.0.0.1` 随机端口，结束关闭。禁工具、插件、项目配置和默认备用。上游只收原简报，真实凭据由原控制器读取。不要使用全局 TUI、后台服务、裸 API 或修改授权绕过控制器。
- 仅在 HTTP 发送前的瞬时超时、连接重置或临时 DNS 故障，按剩余时限最多重连一次。无第二次上游 POST。认证、证书、额度、收费风险、超时未决、短读、截断、格式失败、锁冲突一律停止。SCNet 故障按[原规则](scnet-direct.md#故障分流)移交。不换目录、不换入口、不重发。
- 只有 `status.json` 和 `result.json` 都为 success，模型、原控制器终态、OpenCode 单个会话的 `step_finish.reason=stop`、正文及要求的标记或 ID 均一致，才算交付。OpenCode 终态是本地转交结果，供应商终态另看 `provider_finish`。再按原始证据验收。启动标记、部分事件和原控制器回执保留本地，禁止外发。会话 ID 用于追溯，临时环境清理后不支持原生续聊。
- 仅限已登记的 Windows 主力机。校验 `%LOCALAPPDATA%/CodexResearch/opencode-host.json` 中的主机与 OpenCode 2.7.0 程序摘要。升级后须先核实官方包与事件兼容性再登记，不自动接受新二进制。登记文件不随技能同步。GPT 仍要求只有赠额、无付费来源，SCNet 仍要求各自免费开关、有效期和控制器预留结算。
