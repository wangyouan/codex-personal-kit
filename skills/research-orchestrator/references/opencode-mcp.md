# 通过本机 OpenCode MCP 派发短简报

在已授权的设备上，挑一个确实能独立验收、尚未派发的子问题。先审核内容和项目权限，再按任务选一个模型。简单工作直接完成。不要调用身份测试、合成验收工具、余额查询或探测题。

## 入口与材料

- 使用当前对话的工具列表找到 `mcp__oc_research__public_brief`，确认有 `material` 参数和所需模型。已授权长期使用时可以直接调用，仍出现审批时按实际要求处理。只有旧接口、工具缺失、授权不清或已知服务故障时留在主会话。普通安装不注册服务、不授予设备权限。不要读取、转存或索取密钥。
- `public` 只发已核准对外传输的公开文本。`synthetic` 只发独立构造的合成例子。原文片段、数字、列名、错误消息和上下文都要审核。未公开稿件、私有代码、内部往来、可识别个人的资料、受限数据库及其受限衍生物、保密评审、附件、路径和凭据不得进入工具。`routine` 许可、去姓名或更换标签都不会使材料自动变为公开。不得将真实研究任务伪装成测试。
- 工具只接收文本，不读项目、不执行代码、不访问链接。正文最多 480 字符、8 行，每行建议不超过 150 个 UTF-16 单元。发出前去掉首尾空白。无法在限长内保留必要证据时，改在原授权内处理，不拆碎资料绕过限制。文件操作按 [AMD 工作区](amd-opencode.md) 的独立条件选，原有批量任务沿用 [SCNet 续跑](scnet-batch.md) 或 [OpenAI Batch](openai-api.md#异步批次)。

## 一次调用

| provider | task | 适用范围 | 保护 |
|---|---|---|---|
| `openai-astra` | `theory`、`review`、`check`、`code-review`、`code` | 理论反例、识别假设、公式与数值复算、复杂算法 | `gpt-6.3-astra`，仅原组织赠额，保留绑定和停用检查 |
| `scnet-max` | `structure`、`code`、`test` | 公开材料结构化、小型实现、设计测试用例 | `SCNet-Max`，仅免费，保留有效期、内部预留和结算 |

在 `functions.exec` 中按实际工具声明调用，例如 `const result = await tools.mcp__oc_research__public_brief(args)`，取 `result.content` 中的文本解析 JSON 回执。以下参数仅演示格式，切勿照抄为探测请求。每笔用新的业务编号，使用 1–48 个英文字母、数字、下划线或连字符，不以 `fixed-` 开头。编号忽略大小写，规范化正文跨模型防重。不要在编号中写人名或隐私。

```json
{"job_id":"example-did-contrast","provider":"openai-astra","task":"check","material":"synthetic","brief":"虚构两期面板。处理组均值从 7 到 12，对照组从 6 到 8。算出双重差分，指出解释为因果效应还缺什么。"}
```

```json
{"job_id":"example-inventory-test","provider":"scnet-max","task":"test","material":"synthetic","brief":"给一个合成库存去重函数设计两个边界测试。规则是同店同日留最新时间，时间并列时报错。列出输入和预期结果。"}
```

需要独立复核时另传 `independent_of`，值为实际前序 provider ID 组成的英文逗号分隔字符串。不要传 CLI 参数、`openai-auto`、其他模型、文件、URL 或自定义审批字段。先核对[复核独立性](routing.md#交叉审核)，GPT 与 Codex 同源，SCNet-Max 家族未核实。单靠换入口或模型回答一致不能证明独立、准确。SCNet-Max 的 `test` 只设计测试，不能充当正式审稿。

## 核验与停止

1. 仅当 `status=success`、`delivery=response_received`、`provider` 与请求相符、`model` 为相应实际型号、`local_finish=stop`，且 `provider_finish` 对 GPT 为 `completed`、对 SCNet 为 `stop` 时，才继续验收。GPT 可能带控制器认可的日期后缀。核对 `answer` 的计算、证据、预期行数和完整性，按需留存 `ref`，无需读取主机配置或日志。
2. 工具异常、断开、拒绝、超时、结果截断、来源不符、`blocked`、`unconfirmed` 或 `stopped_do_not_resend` 均停止该请求。不要改编号、换措辞、换入口或改投其他模型重发。`not_sent` 仅说明这次未外发，`unknown` 视为未决。已接收响应也可能未通过验收。不要把窗口超时视为模型额度不足。
3. 其他未派发的独立工作可按授权继续。SCNet 按[故障分流](scnet-direct.md#故障分流)只交接去敏状态。当前 Shell 的网络或解密问题只说明该执行环境的情况，不能推断独立 MCP 服务的状态，反之亦然。严禁提权、改权限或绕过受控入口。
