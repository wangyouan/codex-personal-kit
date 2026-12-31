# Codex Personal Kit v1.3.0

本版为科研任务增加了两种 OpenCode 工作方式。主力机可以用统一入口调用 GPT、厦大和 SCNet，AMD Server 可以在选定文件的副本上诊断问题、提出补丁和运行受限测试。Codex 负责分工、核对原始证据和最终验收。

## 如何选择入口

| 任务 | 推荐方式 |
|---|---|
| 单份理论推导、论文核查或代码审查 | 在已登记的主力机使用[本机 OpenCode](https://github.com/wangyouan/codex-personal-kit/blob/v1.3.0/skills/research-orchestrator/references/local-opencode.md)。厦大入口新增 Kimi K3.1 Pro、豆包 Seed 2.1 Pro 和 Qwen 3.8 Max。 |
| 跨文件排错、修改和小型 Python 测试 | 使用 [AMD OpenCode 工作区](https://github.com/wangyouan/codex-personal-kit/blob/v1.3.0/skills/research-orchestrator/references/amd-opencode.md)。只读诊断选 `diagnose`，需要修改副本时选 `agent`，在本地核对补丁后再决定是否合并。 |
| 大批独立记录的提取与分类 | 继续用 [SCNet 按记录 ID 续跑](https://github.com/wangyouan/codex-personal-kit/blob/v1.3.0/skills/research-orchestrator/references/scnet-batch.md)。可异步处理的 GPT 任务也可使用 [OpenAI Batch](https://github.com/wangyouan/codex-personal-kit/blob/v1.3.0/skills/research-orchestrator/references/openai-api.md)。 |

上述入口仅接收经审核可公开传输的材料或合成样例。普通未公开材料按本机授权名单处理，高度敏感或受限材料继续遵守原有约束。安装技能不会自动授予外发权限，也不会安装 OpenCode、复制密钥或部署服务器。

## 厦大模型实测与分工

主力机受控 OpenCode 现有 10 个厦大入口，新增 Kimi K3.1 Pro、豆包 Seed 2.1 Pro、Qwen 3.8 Max、豆包 Seed 2.1 Turbo 和 GLM-5.3。新增入口不改变普通稿件的授权、直连备用顺序或 AMD 配置。

在同一组合成经济金融任务中，目录中 14 个 ID 都做了字段提取，13 个通过完整交付和逐项核数。MiniMax M3.1 Flash 未取得可核验的终态。7 个具名非 Flash 模型另做分期 DID 审查和担保定价推导，全部算对了担保题的利率、加权均值与导数条件。

分期 DID 的识别风险和对照组审查优先考虑 Kimi Pro，申请和审批证据核对可用 GLM-5.4。简洁的公式复算可用千问 Max，中文结果段可用豆包 Pro。M4 保留复杂编程分工，短摘录优先考虑 Kimi Flash。各模型每题仅测试一次。上述结果只用于分工，不能据此估计稳定性。换用另一款厦大模型仍属同一平台。

## 交付和故障处理

- **长任务分段验收。** 分段保存正文、会话编号和终止状态。主力机 OpenCode 会核对供应商回执、会话结束事件与完整正文，可要求检查末行标记或逐行 ID。预览显示不全时先看已保存文件。单次生成仍受模型上限约束。
- **独立复核同时排除同平台和同家族。** 用 `--independent-of` 传入实际执行任务的来源。换设备或换客户端不能增加独立性。没有合格的复核渠道时明确说明缺口。
- **保留赠额与仅免费保护。** GPT 单次请求与 Batch 共用同一组织的赠额，要求账户没有付费来源。SCNet 按模型分别授权和结算。普通请求缺少最终回执时保留该笔预留，其他任务在保护有效时可继续。批量续跑只提交从未启动的 ID。
- **限制重试。** 主力机 OpenCode 只在确定尚未发送 HTTP 请求且出现临时连接故障时，允许在原时限内再连接一次。请求已发出、状态不明或输出截断时保留现场，不自动重发。

## 升级与回退

首次使用请按[安装说明](https://github.com/wangyouan/codex-personal-kit/blob/v1.3.0/README.md#install-on-a-computer)预览差异。已有安装请先等在途任务结束，核对本机改动，确认当前版本已有完整快照，并单独备份模型偏好和授权名单。按[版本指南](https://github.com/wangyouan/codex-personal-kit/blob/v1.3.0/docs/releases.md)保存并切换到 `v1.3.0`，切换后新开会话。

如需回退，选择本机已有的完整快照，先用 `-DryRun` 核对差异再应用。切换仅影响受管技能，不会回滚授权、账本、项目记录或服务器版本，也不会取消已提交的批次。保留原批次编号和进度目录。

[查看 v1.2.0 至 v1.3.0 的全部变更](https://github.com/wangyouan/codex-personal-kit/compare/v1.2.0...v1.3.0)
