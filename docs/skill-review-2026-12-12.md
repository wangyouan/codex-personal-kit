# 第二批技能复核（2026-12-12）

## 国自然技能暂缓维护

[清单](../skills-manifest.toml)将 8 个 `nsfc-*` 条目标记为 `mode = "archive"` 和 `exportable = false`。安装与回备跳过这组技能，当时源码仍在 `skills/`。随后 [v1.1.0](releases.md) 将源码移到 `archive/`，本机旧副本移到 v1.0.0 快照。其他机器需分别核对。以下风险说明了为什么暂缓整组升级，不能据此断定每个技能都有相同缺陷。

### 来源和更新

清单记录的迁移来源为 `wangyouan/codex-personal-skills@main`，未锁定最初导入的上游提交。根据[原有说明](../archive/nsfc-ref-alignment/SKILL.md#L70)、作者和文件比对，公开上游为 [huangwb8/ChineseResearchLaTeX](https://github.com/huangwb8/ChineseResearchLaTeX)。本次查到的最新发布是 [v4.1.4（2026-11-26）](https://github.com/huangwb8/ChineseResearchLaTeX/releases/tag/v4.1.4)。下面按本仓库 `config.yaml` 的 `skill_info.version` 对照 [2026-12-02 主分支快照的技能版本表](https://github.com/huangwb8/ChineseResearchLaTeX/blob/9f4667f4eebe37b002e9b4ad5ac9e8dc4ed024e1/README.md#L398-L407)。仓库发布号与各技能版本分别计算。

| 技能 | 本仓库 | 上游快照 | 复核结果 |
|---|---|---|---|
| `nsfc-justification-writer` | 1.0.0 | 1.10.2 | [新版写入流程](https://github.com/huangwb8/ChineseResearchLaTeX/blob/9f4667f4eebe37b002e9b4ad5ac9e8dc4ed024e1/skills/nsfc-justification-writer/SKILL.md#L48-L51)需显式选择 `--dry-run` 才只预览 |
| `nsfc-research-content-writer` | 1.0.0 | 1.1.0 | 本地入口仍标为 0.2.3，目录校验失败 |
| `nsfc-research-foundation-writer` | 0.1.1 | 0.1.2 | 本地校验在 Windows 上重复拼接技能目录 |
| `nsfc-qc` | 1.2.0 | 1.2.1 | 如恢复，先用独立输出目录试验质检报告 |
| `nsfc-reviewers` | 1.4.0 | 1.4.1 | [新版收尾脚本](https://github.com/huangwb8/ChineseResearchLaTeX/blob/9f4667f4eebe37b002e9b4ad5ac9e8dc4ed024e1/skills/nsfc-reviewers/scripts/finalize_output.py#L264-L302)仍匹配根目录 `plan*.json` |
| `nsfc-ref-alignment` | 0.1.1 | 0.1.1 | [新版引用核查](https://github.com/huangwb8/ChineseResearchLaTeX/blob/9f4667f4eebe37b002e9b4ad5ac9e8dc4ed024e1/skills/nsfc-ref-alignment/scripts/run_ref_alignment.py#L88-L118)仍先建工作目录再核验输入 |
| `nsfc-length-aligner` | 0.3.1 | 0.3.1 | 版本号相同，篇幅检查脚本有差异 |
| `nsfc-abstract` | 2.1.2 | 2.1.2 | 版本号相同，入口说明有差异 |

### 在临时目录复现的行为

- 给本仓库评审脚本指定 `--plan-file plan-review.json` 后，预览还列出 `plan-unrelated.json`。应用时它也被移到 `.nsfc-reviewers/logs/plans/`。
- 给本仓库引用核查脚本指定不存在的项目和独立的 `--report-dir`，脚本在新建的项目下留下 `.nsfc-ref-alignment/run_*`，然后报告缺少 `main.tex`。
- 两个研究写作技能各自的 `validate_skill.py` 在本仓库副本失败，在 AGY 副本通过。AGY 保留校验所需的目录占位文件，并在判断路径前统一分隔符。通过这些校验只表明目录和引用检查通过。
- 用工作树副本和模拟 Codex 目录离线安装，21 个自管技能正常安装。放入八个内容不同的模拟国自然副本后，重复安装、按名安装和全量回备均未改动它们及 187 个原有源码文件。逐一指定回备均被拒绝。

建议等有实际申请书任务时再单项恢复。优先试用只读质检或引文核查，先验证缺失输入无写入、输出定向到本地工作目录、无关文件保持原样。若恢复某项，在核对本机副本差异后，将该项从 `archive/` 移回 `skills/`，对应更新 `source_path` 并恢复 `mode = "vendor"` 和 `exportable = true`，先在临时目录验证两个方向。

## AGY 个人技能库

按 `antigravity-personal-kit/plugins/*/skills` 统计，27 个入口中 25 个与本仓库源码目录同名。比对对应的本机 AGY 插件副本时忽略生成缓存并统一换行。以下为取舍建议，本次没有导入技能或私人样本。

1. **中文邮件**。把 `chinese-email-drafting` 中可复用的做法并入本机已有的 `chinese-email-writing`。例如，用一句直观的话解释实证选择，说明收件人下一步要做什么、什么可以稍后再做，在纯文本邮件中保留可复制的网址。保留原有起草和发送边界，排除实名样本、固定落款和单次事件措辞。
2. **Excel 备用导出**。AGY 的 `format-econ-fin-tables/scripts/build_xlsx.py` 与本仓库共用同一套 `spec_utils.py`。用 `openpyxl 3.1.5` 和本仓库六份示例生成六张工作表。抽查系数 0.0184 和标准误 0.0048 均为数值，显著性星号由格式显示，重复执行拒绝覆盖。样本量 18218 使用三位小数格式，建议先改为整数显示，再检查表格版面。保留原有 Excel 构建器作为默认入口。
3. **国自然兼容性修复**。如恢复研究写作技能，再借鉴上述路径处理和目录占位，统一配置与入口版本。
4. **多代理调度**。`multi-agent-delegate` 依赖 AGY 专用接口和模型选择。可借鉴任务分工与独立复核方法，无需引入第二套路由。

## 本批其他验证

- Joplin 使用临时数据库和模拟 Web Clipper。运行 `python -B -X utf8 -m unittest discover -s tests -v` 时选择 Anaconda 的 `codex` 环境。八项测试覆盖写入失败、配置选择、显式数据库路径、同名与冲突笔记等。
- 会议幻灯片使用合成 Beamer 源码检查正文、附录、来源注释计数和严格模式告警。没有编译实际项目，也没有对外写入。
- 两个技能均通过 `skill-creator` 的 `quick_validate.py`。上游仅做源码和版本比对，行为复现使用本地副本。
