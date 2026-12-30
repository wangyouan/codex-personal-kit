# Windows 直连 SCNet 批处理与续跑

当多条记录可以分别处理和验收时，用 [scnet_batch.py](../scripts/scnet_batch.py) 串行调用[原直连控制器](scnet-direct.md)。例如逐条提取公开公告中的日期，或给合成短句分类。需要工具、跨记录推理、未公开材料或受限数据时，按原分工处理。不要把失败任务改成批次补发。

## 准备一批记录

1. 在项目本地工作目录保存 UTF-8 提示词和 CSV 或 JSONL 输入。每条都须经审核可公开或为合成内容。只发送共用提示词、两个换行和该条正文。ID 和其余列留在本机。不要把姓名、证件、密钥或其他敏感信息用作 ID。
2. 用稳定的记录 ID，避免用排序后会变化的行号。默认列为 `id`、`text`，可用 `--id-col`、`--text-col` 指定。ID 为 1 至 128 个字母、数字、下划线、点或连字符，支持中文。JSON 整数和同值字符串视为相同 ID。需要前导零时用字符串。正文必须是非空字符串，合并提示词后每条不超过 32 KiB。重复 ID 或任一行不合法，整批预检即停。
3. 为这一批固定一个新的项目本地目录，整个任务都用它。保留输入、提示词、批次目录及先前交接记录。不要存放在 OneDrive、网络盘或技能目录。新目录不会识别其他批次和旧脚本的历史，已有项目先排除曾启动过的记录。

示例 `items.jsonl` 与 `prompt.txt` 中的提示“将每句分类为天气或交通，只返回类别。”配套使用。

```jsonl
{"id":"demo-001","text":"今天有小雨。"}
{"id":"demo-002","text":"公交车按时到站。"}
```

## 预览、执行和续跑

在已激活 Anaconda `codex` 环境的 PowerShell 7 中运行。下例用 GLM-5.3-Flash 做低风险分类，也可做 `organize`。可独立验收的代码、测试设计或结构化提取用 SCNet-Max 和对应的 `code`、`test` 或 `structure`。一个批次只用一个模型和任务。

```powershell
$batch = Join-Path $HOME '.codex/skills/research-orchestrator/scripts/scnet_batch.py'
$job = @('--model','GLM-5.3-Flash','--scnet-free-only','--task','classify',
         '--input','./items.jsonl','--prompt','./prompt.txt','--batch-dir','./batch-demo')
python -B -X utf8 $batch @job
```

默认只预览，不建目录、不解密、不联网。实际执行前确认资料许可和现有仅免费保护有效。下面三条按需分别运行。首条最多开始一条，第二条只预览余下记录，第三条继续执行。省略 `--limit` 会选择所有从未开始的记录。不要用循环自动重启失败批次。

```powershell
python -B -X utf8 $batch @job --limit 1 --cleared-public --apply
python -B -X utf8 $batch @job --resume
python -B -X utf8 $batch @job --resume --cleared-public --apply
```

续跑使用原目录和全量输入。允许调整行序或本次上限。更换模型、任务、列名、提示词、ID 集合或任一正文会被拒绝。目录被占用时等原进程结束。日志损坏、结果缺失或校验失败时，保留现场交技能维护对话。不要清空进度、换目录、改 ID 或跨入口补发。

## 核对结果

`progress.jsonl` 逐行追加。首行绑定批次定义，之后每条先写入并刷盘 `started`，再交给控制器。用 ID 和 `started.result` 找到本地 `records/<ID 的 SHA-256>/receipt.json`。进度文件不保存提示词或正文，回执含模型结果，按本地项目资料保管。

| 记录状态 | 如何处理 |
|---|---|
| 从未开始 | 唯一可进入续跑队列的记录。 |
| `success` | 已核对回执并记录文件摘要。Codex 仍须按原始证据验收正文。 |
| `failed` | 控制器拒绝或结算后结果保存失败。保留故障，跳过。 |
| `pending` 或只有 `started` | 即使本地已有结果、或可能还没发出，均按未决跳过。禁止重发。 |

终端 `preview`、`partial`、`success` 退出码为 0。`started_now` 统计本次开始处理的记录，实际发送情况看控制器证据。`never_started` 是剩余未开始数。只要仍有失败或未决，执行结果为 `attention`，退出码 1。`stopped` 也返回 1，应核对原因。

普通失败已由控制器确认单笔冻结时，可继续其他独立记录。遇到 HTTP 429 暂停本批，收费风险、保护异常或账本未确认时停止。遵守[故障分流](scnet-direct.md#故障分流)，不查额度、不重试、不切付费、不自动转派。仅在确认入口可用后续跑未开始项。
