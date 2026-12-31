# 主力机直连 SCNet

已授权的 SCNet-Max 单份短简报优先走 [OpenCode MCP](opencode-mcp.md)。以下是直连与共享控制器的规则。MCP 使用工具回执，不要求项目读取本机凭据、任务目录或账本。

只在 Windows 主力机用[本机控制器](../scripts/scnet_direct.py)访问[通用 API](https://www.scnet.cn/help/docs/mainsite/maas/tutorial/quickstart.html)。无需连接 AMD。用户要求仅本机、校内、只读或限制服务时按原限制执行。**本机直连会把简报发送至外部平台**，只能使用逐项审核过的公开内容或合成样例。不要发送未公开材料、受限数据、审稿件、私有代码、身份信息、凭据或完整项目。字符串过滤不能代替人工审核。

## 分工与调用

主力机单任务可从[本机 OpenCode](local-opencode.md)进入同一个控制器，沿用同一份授权、预留、失败冻结和结算。短提取、现有流水线与批量续跑仍用原入口。不得用新入口补发旧任务。

- 以下分工适用于另行获准的直连任务。复杂证据判断或疑难算法在派发前先按[主力机分工](../SKILL.md#所有研究项目的默认分工)选择。SCNet-Max 支持 `code`（小型实现）、`test`（设计断言和测试用例）、`structure`（结构化公开材料）。GLM-5.3-Flash 只用 `classify` 或 `organize` 做低风险短文本分类和整理。单份 UTF-8 输入最多 32 KiB，最大输出分别为 8192、2048 Tokens。不要要求直连模型执行脚本或查文件。
- 多条独立记录按[批处理与续跑](scnet-batch.md)使用 `scnet_batch.py`。沿用本机仅免费授权、串行预留、回执校验与故障分流。每项只启动一次，失败和未决项留在原批次。
- 需要在受控副本上迭代、编辑和跑测试时考虑 [AMD 工作区](amd-opencode.md)。复杂编程由厦大 M4 协助。研究判断、审稿和验收留给 Codex。不要同时向两台机器派同一任务。两端共用平台和赠额，授权与密钥各自独立。
- 由 Codex 根据任务选模型和参数。已核实的仅免费开关、本机有效授权和材料许可须同时满足。日常不查余额、不跑探测题。免费保护存疑时停用该入口，交技能维护对话处理。下面是同一任务的预览和一次执行，使用本地项目工作目录中的文件和已获准的 Python 环境。

```powershell
$sc = Join-Path $HOME '.codex/skills/research-orchestrator/scripts/scnet_direct.py'
$taskArgs = @('--model','SCNet-Max','--scnet-free-only','request','--task','test','--input','./public-brief.txt')
python -B -X utf8 $sc @taskArgs
python -B -X utf8 $sc @taskArgs --cleared-public --output ./new-result.json --apply
```

预览不解密、不联网。只有 `success` 加新建结果文件才可验收。终端和结果文件都有 `status`，正文 `text` 只写文件。核对 `model`、`provider`、`reservation_id` 与任务的原始证据。脚本内部校验回执，项目不用另计消耗或汇报花费。代码先审阅再在授权环境复测。结构化结果逐项对照来源、遗漏与零值。按前序实际 ID 将 `scnet-max` 或 `scnet-glm-flash` 传给 `delegate.py --independent-of`。Max 家族未核实，返回 `no_route`。Flash 排除 GLM 家族。两者都可列入 `disabled`，均不得用于普通、审稿、自动备用或 `--providers`。

## 故障分流

失败只终止原请求。各项目一次汇总设备、入口、模型、`failed_at`、`status`、`stage`、`code`、`delivery`、`hold` 和必要的脱敏证据，交给「Codex 技能维护」对话。没有跨对话权限时只留交接摘要。不要发送密钥、原始输入、日志全文或账本。

| 现象 | 判断与处理 |
|---|---|
| `blocked` | 本次未发送模型请求。看 `stage` 和 `code`。例如 `input_restricted` 为资料检查拦截，`request_busy` 为已有同模型任务，`reservation_denied` 为保护拒绝。勿自行重试或查账。 |
| `stopped_do_not_resend` | 不论哪个阶段都禁止补发。`transport` 下看 `phase` 和 `code`，区分 DNS、TLS、连接、传输超时、HTTP 状态、短读和 JSON 解析。`receipt` 表示回执未通过校验。 |
| `delivery` | `not_sent` 表示未发送，`unknown` 表示发送结果不明，`response_received` 只表明收到了 HTTP 响应。有则保留 `http_status` 和经格式筛选的 `request_ref`。收到响应不能证明最终结算。 |
| `hold=frozen` | 只冻结本笔全额预留，其他独立任务可照常派发。禁止换渠道、改写简报或改文件名复投。 |
| `hold=settled` 且 `stage=save` | 回执已结算，输出未交付。保留原文件，不读取残缺答案，不重复结算。 |
| `safety_stop`、停用标记写入失败、账本不明或免费条件失效 | 暂停该入口并上报。HTTP 401、402、403、模型不符或超出预留会触发安全停用。不得转付费。 |

## 仅免费与本机账本

以下是维护说明。项目进程不运行管理命令或控制台核查。

1. 用户在本机保存本人**通用** Key。优先复用同一 Windows 用户以别名 `scnet` 导出的 DPAPI 凭据 `~/.gemini/config/local/scnet.credential.xml`。仅在该文件不存在时兼容 `%LOCALAPPDATA%/SCNet/api-key.dpapi` 中的当前用户加密字符串。使用受信任的 PowerShell 7。解密失败即停，不从环境变量、其他机器、聊天或明文取 Key。不要使用 [Token Plan](https://www.scnet.cn/help/docs/mainsite/maas/plans/token-plan.html)。
2. 在[免费额度](https://www.scnet.cn/ui/console/index.html#/llm/free-credit)核对同一账户、精确模型、所有适用的“仅使用免费额度”开关、可用批次、领取日和到期日。通用 Key 默认可能扣现金，**只有平台开关能阻止超额扣款**。未找到用于实时核验开关的公开接口。其他客户端可能修改开关或并发消耗。任何不确定、发现关闭或账户变更都停止，禁止自动恢复、领额、购买套餐或转付费。
3. 两模型各用一份绑定凭据的 `%LOCALAPPDATA%/SCNet/<provider>.grant`。按最先抵扣的一笔赠额向下取整。Max 先扣 AMD 全部 1200 万预留，两模型分别再扣其他使用方的保守预留，余量折半且本机每模型最多 100 万预留单位。不得合并批次、重复分配、跨模型挪用或将本机数值当作平台余额。跨机预算有变化时暂停并重新协调，Max 不跨 AMD 本期预算重复计算。
4. 仅在各端份额可独立约束时使用本机结算。其他使用方的预留是留出的空间，本机无法约束其他客户端。若多端争用同一份预算或各自限额无法落实，暂停争用的入口，先协调份额或使用统一的原子账本。到期日零点前 20 分钟截止，最长 7 天，截止前 3 分钟不接新请求。切换技能、赠额刷新或其他模型重置都不改变现有授权。

## 逐笔结算和未决请求

- 每个模型串行派发，不同模型互不占锁。派发前在同一签名账本内持久预留请求体字节数、最大输出与 4096 之和，再发送请求。审批范围、授权期限和仅免费保护保持不变。
- Windows 直连在持有进程锁时写入新请求标记。若进程意外退出，再次取得该锁后会将遗留的 rc9 请求按原编号隔离，无停止时间的记录不可退款。rc8 在途记录、无编号旧记录和探测题均不自动迁移。账本校验失败或空间不足时停止，不删除历史记录。
- 成功请求须同时匹配本次编号、模型、正常结束标志与完整用量。仅当输入加输出等于正整数总量且不超预留，才在锁内结算一次。`debited` 为本次计入的用量，`released` 是释放的预留差额。这只调整本机预算。新探测题要等人工核账激活才释放差额。rc7 历史扣减不追溯。
- 失败时将整笔预留移入 `frozen`，不加回可用部分。rc9 使用本机带密钥的请求指纹拦截相同请求体再次发送，不保存简报。旧版没有指纹，仍由原项目的任务标记和禁止重发规则保护。因安全问题无法写账时保留 `.safety-stop` 停用标记，不得自行移除。切换技能或恢复代码禁止覆盖当前账本。
- 旧版普通请求只有在用户授权、原编号匹配且已写入停止标记后，才允许在本机执行以下隔离。此操作不联网、不重发、不退款，也不改变授权时限。

```powershell
python -B -X utf8 $sc --model $model --scnet-free-only isolate --reservation-id $ticket --apply
```

- 授权维护时可通过 `status` 查看本机记录。仅在另行获准核账、原进程和平台请求均已结束且有唯一对应的最终免费扣减凭证时，才可单独结算指定编号。时间接近或 HTTP 200 均不足以匹配。无停止标记、并发归属不明、探测题、零用量或超出预留均保持冻结。结算历史记录不改变其他在途请求，也不解除安全停用。

```powershell
python -B -X utf8 $sc --model $model --scnet-free-only reconcile --reservation-id $ticket --checked $auditSeen --debit $verifiedTokens --final-usage-verified --console-free-only --no-charge --apply
```

核验时间须为最近 15 分钟内、带时区的实际核验时间。该命令只结算用量，不补发请求或恢复答案。用量确认与任务验收分别记录。

## 首次核验或人工续期

仅在用户已授权接入或续期时操作。每模型独立执行。下列变量须来自当次控制台核验，时间为有时区的 ISO 格式且距执行不超过 15 分钟。不得以当前时间替代旧截图的核验时间。旧账本禁止覆盖，续期需确认无在途任务、核对实际消耗并在本机私有目录按时间归档旧账本。切换技能版本不还原账本。

```powershell
$which = @('--model',$model,'--scnet-free-only')
python -B -X utf8 $sc @which confirm --checked $seen --expiry $expiryDate --lower-bound $availableFloor --other-reserved $otherReserved --general-key --console-free-only --apply
python -B -X utf8 $sc @which probe --cleared-public --apply
```

`confirm` 只开放一道固定合成题。`verified_probe` 后处于 `audit`。核对[调用日志](https://www.scnet.cn/ui/console/index.html#/llm/usage-analysis/logs)、该模型赠额扣减、[费用概览](https://www.scnet.cn/ui/console/index.html#/llm/cost-analysis)及[计费说明](https://www.scnet.cn/help/docs/mainsite/maas/tutorial/billing.html)。统计可能延迟，分开同期其他客户端用量。用量、赠额归属和未收费均已核实后才执行以下命令。若对不上，保留现场并停用。

```powershell
python -B -X utf8 $sc @which activate --checked $auditSeen --debit $verifiedTokens --console-free-only --no-charge --apply
```
