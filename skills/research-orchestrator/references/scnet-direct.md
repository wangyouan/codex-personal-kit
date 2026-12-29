# 主力机直连 SCNet

只在 Windows 主力机用[本机控制器](../scripts/scnet_direct.py)访问[通用 API](https://www.scnet.cn/help/docs/mainsite/maas/tutorial/quickstart.html)。无需连接 AMD。用户要求仅本机、校内、只读或限制服务时按原限制执行。**本机直连会把简报发送至外部平台**，只能使用逐项审核过的公开内容或合成样例。不要发送未公开材料、受限数据、审稿件、私有代码、身份信息、凭据或完整项目。字符串过滤不能代替人工审核。

## 分工与调用

- 适合一次提交、能独立验收的任务优先直连。SCNet-Max 支持 `code`（小型实现）、`test`（设计断言和测试用例）、`structure`（结构化公开材料）。GLM-5.3-Flash 只用 `classify` 或 `organize` 做低风险短文本分类和整理。单份 UTF-8 输入最多 32 KiB，最大输出分别为 8192、2048 Tokens。不要要求直连模型执行脚本或查文件。
- 需要在受控副本上迭代、编辑和跑测试时考虑 [AMD 工作区](amd-opencode.md)。复杂编程由厦大 M4 协助。研究判断、审稿和验收留给 Codex。不要同时向两台机器派同一任务。两端共用平台和赠额，授权与密钥各自独立。
- 由 Codex 根据任务选模型和参数。已核实的仅免费开关、本机有效授权和材料许可须同时满足。日常不用先查余额或跑探测题。若状态存疑，先停用，核对控制台。下面是同一任务的预览和一次执行，使用本地项目工作目录中的文件和已获准的 Python 环境。

```powershell
$sc = Join-Path $HOME '.codex/skills/research-orchestrator/scripts/scnet_direct.py'
$taskArgs = @('--model','SCNet-Max','--scnet-free-only','request','--task','test','--input','./public-brief.txt')
python -B -X utf8 $sc @taskArgs
python -B -X utf8 $sc @taskArgs --cleared-public --output ./new-result.json --apply
```

预览不解密、不联网。只有 `success` 加新建结果文件才可验收。核对 `model`、`provider`、`text`、用量和原始证据。代码先审阅再在授权环境复测。结构化结果逐项对照来源、遗漏与零值。按前序实际 ID 将 `scnet-max` 或 `scnet-glm-flash` 传给 `delegate.py --independent-of`。Max 家族未核实，返回 `no_route`。Flash 排除 GLM 家族。两者都可列入 `disabled`，均不得用于普通、审稿、自动备用或 `--providers`。

## 仅免费与本机账本

1. 用户在本机保存本人**通用** Key。优先复用同一 Windows 用户以别名 `scnet` 导出的 DPAPI 凭据 `~/.gemini/config/local/scnet.credential.xml`。仅在该文件不存在时兼容 `%LOCALAPPDATA%/SCNet/api-key.dpapi` 中的当前用户加密字符串。使用受信任的 PowerShell 7。解密失败即停，不从环境变量、其他机器、聊天或明文取 Key。不要使用 [Token Plan](https://www.scnet.cn/help/docs/mainsite/maas/plans/token-plan.html)。
2. 在[免费额度](https://www.scnet.cn/ui/console/index.html#/llm/free-credit)核对同一账户、精确模型、所有适用的“仅使用免费额度”开关、可用批次、领取日和到期日。通用 Key 默认可能扣现金，**只有平台开关能阻止超额扣款**。未找到用于实时核验开关的公开接口。其他客户端可能修改开关或并发消耗。任何不确定、发现关闭或账户变更都停止，禁止自动恢复、领额、购买套餐或转付费。
3. 两模型各用一份绑定凭据的 `%LOCALAPPDATA%/SCNet/<provider>.grant`。按最先抵扣的一笔赠额向下取整。Max 先扣 AMD 全部 1200 万预留，两模型分别再扣其他使用方的保守预留，余量折半且本机每模型最多 100 万预留单位。不得合并批次、重复分配、跨模型挪用或将本机数值当作平台余额。跨机预算有变化时暂停并重新协调，Max 不跨 AMD 本期预算重复计算。
4. 仅在各端份额可独立约束时使用本机结算。其他使用方的预留是留出的空间，本机无法约束其他客户端。若多端争用同一份预算或各自限额无法落实，暂停争用的入口，先协调份额或使用统一的原子账本。到期日零点前 20 分钟截止，最长 7 天，截止前 3 分钟不接新请求。切换技能、赠额刷新或其他模型重置都不改变现有授权。

## 逐笔结算和未决请求

- 每个模型串行派发。用 `python -B -X utf8 $sc --model SCNet-Max --scnet-free-only status` 只读查看本机状态。`remaining` 为本机预算余量，只有 `active` 才可接日常任务。加锁生成唯一 `reservation_id`，持久预留请求体字节数、最大输出与 4096 之和，再发请求。此估计不保证覆盖所有平台计量差异，不能靠它代替仅免费开关。
- 成功请求须同时匹配本次编号、模型、正常结束标志与完整用量。仅当输入加输出等于正整数总量且不超预留，才在锁内结算一次。`debited` 为本次计入的用量，`released` 是释放的预留差额。这只调整本机预算。新探测题要等人工核账激活才释放差额。rc7 历史扣减不追溯。
- 先结算，再保存结果。若返回 `stopped_do_not_resend` 且 `stage=save`，用量已经结算，结果未交付。不得使用残缺文件或再次请求。其他独立任务仍可按授权处理。若网络中断、截断、回执异常或进程中断，未决请求保留全额预留，`pending` 阻止该模型接新任务。禁止仅凭时间流逝、账单未更新或未看到记录就释放、重发或换模型。
- 仅在获准人工核账、确认本机原调用进程和上游请求都已结束且有唯一对应的最终免费扣减记录时，才可对当前日常请求执行以下本机结算。从本机状态取编号和时间，核对模型、时间、请求来源和平台明细。本机编号不代表平台幂等键。若没有本机停止标记 `stopped_at`（包括在途或突然断电）、存在并发歧义、旧版无编号、探测题、零用量或超出预留，停止并保留现场。不得用猜测值解冻。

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
