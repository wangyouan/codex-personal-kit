# 主力机的 OpenAI 订阅赠额

仅在已授权的 Windows 主力机，使用 [Responses](../scripts/openai_direct.py) 或[原生 Batch](../scripts/openai_batch.py)。保持 Codex 的 ChatGPT 登录。备用机、AMD 服务器和其他模型客户端不部署这条通道。两个入口共用同一组织的赠额。额度由用户统一分配，脚本不查询余额、不按设备分账、不统计或报告用量。

## 选择任务

在主力机拆分新任务时，先找能提高研究质量的独立子问题。对已审核可公开或合成的复杂任务主动派发，不等用户指定或其他入口报错。单份短文本优先用 [OpenCode MCP](opencode-mcp.md) 的 `openai-astra`。另行授权的[本机 OpenCode 命令行](local-opencode.md#派发)按下表自动选型，使用 `--provider openai-auto --grant-only`。由 Codex 选任务类型，脚本按下表选定唯一模型。直接使用 Responses 或 Batch 时仍传完整模型名。

| 任务 | 入口 |
|---|---|
| 理论反例、论文贡献、计量复算、疑难代码 | `gpt-6.3-astra` 的 `theory`、`review`、`check`、`code-review`、`code` |
| 公开文献或公告的关键证据、指标歧义、复杂文本提取 | `gpt-6.1-terra` 的 `evidence`、`extract`、`classify`、`organize` |
| 不急于返回、任务相同且记录彼此独立 | 同一模型与任务，使用 Batch。急件和小样本使用 Responses。 |

优先把赠额用于理论与研究设计、识别与论文审查、数值算法与代码审查、复杂文献证据。以任务价值决定优先级，不分账、不跟踪百分比、不为消耗赠额增加调用。能在本机确定复算的先用程序验算。一般执行、简单分类与常规批处理继续按 SCNet 和厦大原分工。需要工具时仍考虑 AMD OpenCode。不要将其他入口失败、未决的请求改送这里。仅限已审核允许公开传输的内容和合成材料。不得传入未公开文稿、审稿件、个人信息、受限数据、私有代码、凭据或整项目。代码只作为文本返回，审查后在本机按授权复测。

做独立复核时用支持 `--independent-of` 的入口并传入全部实际前序来源。独立复核不要走缺少这一检查的裸 Responses 或 Batch。OpenAI API 与 Codex 属于同平台、同一 GPT 家族。另一个会话、不同 API 模型、切换 Batch 都不能算作独立复核。交给获准的其他平台复核时，按前序实际来源传 `delegate.py --independent-of openai-astra`、`openai-terra` 或 `codex`，多项用逗号分隔。不要给复核人预先判断。保持本机禁用与普通材料授权不变。

## 运行

在项目本地工作目录使用 Anaconda `codex` 环境和 PowerShell 7。仅原控制器持有密钥并直接连接 `api.openai.com`。[MCP](opencode-mcp.md) 与[本机 CLI](local-opencode.md) 都保留原有赠额校验。下面的直连命令和 Batch 不通过外部 CLI，不自动重试。项目的 OneDrive 目录只归档经核定可保留的成果。把输入和回执保存在不入库的本地目录。

```powershell
$scripts = Join-Path $HOME '.codex/skills/research-orchestrator/scripts'
$direct = Join-Path $scripts 'openai_direct.py'
$batch = Join-Path $scripts 'openai_batch.py'
$single = @('request','--grant-only','--model','gpt-6.3-astra','--task','check',
            '--input','./public-brief.txt','--output','./outputs/check.json')
python -B -E -s -S -X utf8 $direct @single
```

默认只预览，不联网、不读 Key。执行前由 Codex 审核完整输入和路径。提示词须自含问题、证据、判定口径与期望格式。输出父目录须已存在。每条 UTF-8 简报最多 192 KiB。默认 Astra 输出上限 32768，Terra 分类 4096、其余 8192，包含推理。直连可用 `--max-output` 调整为 256 至 65536。

```powershell
python -B -E -s -S -X utf8 $direct @single --cleared-public --apply
```

先独占写入 `<输出文件>.started` 再发送。仅 `success` 和新回执一起出现时接收，用 `actual_model`、`response_id`、`text` 对照模型和原始证据。失败保留标记与输出，禁止换名、覆盖、重发或跨平台补发。

## 异步批次

共用提示词和 CSV 或 JSONL 的 `id`、`text` 列，列名可用 `--id-col` 和 `--text-col` 指定。例行只发审核后的正文及提示词。上游通过带批次随机值的摘要标识记录，其他列和原始 ID 不发送。使用非敏感稳定 ID，避免以行号代替。每批最多 100 行，上传 JSONL 不超过 2 MiB，超出时在首次派发前按互斥 ID 分批。首发、取回按需要分别执行。

```powershell
$job = @('--grant-only','--model','gpt-6.1-terra','--task','extract',
         '--input','./items.jsonl','--prompt','./prompt.txt','--batch-dir','./outputs/extract-01')
python -B -E -s -S -X utf8 $batch @job
python -B -E -s -S -X utf8 $batch @job --cleared-public --apply
python -B -E -s -S -X utf8 $batch @job --resume --cleared-public --apply
```

- 新目录中 `progress.jsonl` 先落盘，再上传和创建一次。保留原始文件、提示词及批次目录。允许重排行，禁止改内容、换模型、换 Key 或换目录重投。
- `submitted` 仅表示提交成功。每次 `--resume` 只查询同一作业和取回结果，不再提交。省略 `--apply` 时只看本地进度。`pending` 等待后再取回，不做高频轮询。上游按 24 小时窗口执行。输入文件申请 48 小时过期，输出和错误文件申请自创建起 24 小时过期，及时取回。
- 结果按 ID 对齐，在 `records/<ID 的 SHA-256>/receipt.json`。核对每条成功回执、实际模型和来源。`attention` 表示存在失败、缺行、批次异常或计数不符，保留能验收的行，不推断缺失值。`stopped`、进度损坏或未知状态交维护对话，严禁清空目录重发。

## 赠额边界与一次性授权

[官方赠额说明](https://developers.openai.com/api/docs/guides/chatgpt-api-credits)明确订阅赠额归关联组织，使用 API Key 运行 Codex 不在此福利范围。平台在赠额耗尽后可以继续消耗已购点数。脚本无法指定扣款来源。`--grant-only` 依赖用户已确认该 Key 属于仅有订阅赠额的组织，无已购点数、自动充值或后付费。条件变化、账户不明或收费有疑问时，先停用入口。不要通过调用试探余额。

以下命令仅供维护人员在用户确认上述条件并授权启用时执行一次。项目会话不得自行授权、清除停用标记或更换凭据。脚本读取当前 Windows 用户的 `OPENAI_API_KEY` 设置，忽略子进程覆盖值。授权文件 `%LOCALAPPDATA%/CodexResearch/openai-grant.json` 仅保存确认和 Key 绑定摘要，不存 Key。不要跨机复制。普通安装和版本回退均不会启用或移除授权。

```powershell
python -B -E -s -S -X utf8 $direct authorize --grant-only --no-paid-source --apply
```

明确赠额耗尽、账户限制、收费风险等错误时，在同目录保留 `openai-grant.paused`，两个入口停止新请求，已有批次可只读取回。明确限流或网络超时只停止原请求，不据此判断余额。项目仅保留设备、模型、失败时间和脱敏错误代码，不附密钥、原文、请求号或账本。授权变更、赠额恢复或需要解除暂停时，交技能维护会话按用户新指示处理。技术参考见[官方异步批处理](https://developers.openai.com/api/docs/guides/batch)。
