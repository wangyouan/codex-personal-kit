本次发布把研究协作、理论核验和基金申请放进同一套工作流。与 [v1.1.0](https://github.com/wangyouan/codex-personal-kit/tree/v1.1.0) 相比，自管技能从 25 个增至 27 个，新增 `research-orchestrator` 和 `formal-econ-lean`。已有的论文、实证和基金入口继续可用。

## 研究协作与长回复

Codex 根据材料授权和任务角色分工，最后对照原始证据验收。本机可调整优先顺序或停用渠道。未公开材料默认留在本机。常规派发直接执行，遇到明确的额度不足、限流或服务不可用时，才在授权范围内尝试备用模型。个人 DeepSeek Pro 仅在明确点名时使用。

| 任务 | 厦大请求上限 | 每个候选的默认等待上限 |
| --- | ---: | ---: |
| 提取、批量分类 | 4,096 tokens | 150 秒 |
| 执行、整理、邮件、复算 | 8,192 tokens | 5 分钟 |
| 中英文写作、编程、数据分析 | 16,384 tokens | 10 分钟 |
| 审稿、代码审查、理论推导，或指定 `--long` | 32,768 tokens | 20 分钟 |

长篇写作可用 `--role writing --long`，保留写作分工。CodeBuddy 和 AGY 沿用客户端原生输出设置，CodeBuddy 和 Helium XHigh 默认至少等待 4 分钟。厦大请求上限达到 8,192 tokens 时启用流式接收。推理可能占用预算，实际可见字数还受服务端限制。

超时或检测到截断时停止，不自动重发。CLI 未明确报告正常结束时，`finish_reason_confirmed` 为 `false`。建议用 `--output` 保存长回复，再核对条目、推导和结尾。[查看路由与故障处理](https://github.com/wangyouan/codex-personal-kit/blob/v1.2.0/skills/research-orchestrator/references/routing.md)

## 理论研究与基金申请

- **日常理论研究默认使用 L2。** 检查假设、均衡与边界解、比较静态和反例，再说明可检验预测及识别局限。需要机器核验时，可用 [formal-econ-lean](https://github.com/wangyouan/codex-personal-kit/tree/v1.2.0/skills/formal-econ-lean) 逐条检查命题。Lean 编译结果与原文经济含义分开报告。
- **基金申请集中在 `econ-fin-grants`。** 新增预算核算、申请代码初筛、原稿润色、技术路线图和机制图。图形支持离线制作、可编辑源文件和导出检查。申请代码候选库参考 2026 年资料，正式申报须核对申请年度指南。原有八个国自然独立入口继续归档。[查看模块和依赖](https://github.com/wangyouan/codex-personal-kit/blob/v1.2.0/skills/econ-fin-grants/references/sources.md)

## 升级与回退

**Git 标签为 `v1.2.0`，本机正式版快照名为 `output-budget`。** 切换脚本里的 `-Version v1.2.0` 仍指向早期 26 个技能的候选快照。已安装并核对过 `output-budget` 的设备无需重复安装。

首次安装请按 [README](https://github.com/wangyouan/codex-personal-kit/blob/v1.2.0/README.md#install-on-a-computer) 操作。已有安装请先核对本机改动和旧版快照，再按[升级与回退指南](https://github.com/wangyouan/codex-personal-kit/blob/v1.2.0/docs/releases.md)预览差异。快照仅覆盖受管技能，不含账户凭据、模型偏好、模型文件或外部工具链。

## 发布验证

通过 121 项自动测试和 PowerShell 同步集成测试。在隔离目录完成 v1.1.0 → 正式版 → v1.1.0 → 正式版的切换，每一步均核对文件哈希。最终 432 个可移植文件全部匹配，再次安装预览为零改动。

[查看 v1.1.0 至 v1.2.0 的全部变更](https://github.com/wangyouan/codex-personal-kit/compare/v1.1.0...v1.2.0)
