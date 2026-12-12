# 基金模块来源与维护

五个模块由 [econ-fin-grants](../SKILL.md) 统一选择。无需安装独立的国自然技能、下载在线模板或把申请书上传给外部绘图服务。每项的输入、执行方法和依赖见各自的 WORKFLOW。推荐使用 Python 3.11。代码初筛使用标准库，预算排版用 XeLaTeX，绘图用 Pillow、PyYAML 与中文字体，可选矢量 PDF 路径见[图形交付检查](figures.md)。

## 保留和改编的内容

| 模块 | 来源与取舍 |
|---|---|
| [预算](../modules/budget/WORKFLOW.md) | 基于本地 nsfc-budget 0.1.2，对照 [ChineseResearchLaTeX 的预算模块](https://github.com/huangwb8/ChineseResearchLaTeX/tree/9f4667f4eebe37b002e9b4ad5ac9e8dc4ed024e1/skills/nsfc-budget)。保留项目内的独立运行目录，补充金额未知状态、明细与对照表核算及防覆盖检查。未分发商业字体或样例 PDF |
| [申请代码](../modules/code/WORKFLOW.md) | 基于本地 nsfc-code 1.0.0，对照[上游模块](https://github.com/huangwb8/ChineseResearchLaTeX/tree/9f4667f4eebe37b002e9b4ad5ac9e8dc4ed024e1/skills/nsfc-code)。内置 2026 候选库与所查上游一致，加入上游对 .bensz-api 目录的排除规则。分列参考年、申请年和官方复核状态 |
| [原稿润色](../modules/polish/WORKFLOW.md) | 在本地 1.0.0 经验上吸收[润色规则 1.1.2](https://github.com/huangwb8/ChineseResearchLaTeX/blob/v4.0.19/skills/nsfc-humanization/CHANGELOG.md)，重写经金语义、研究时态和因果边界检查 |
| [技术路线](../modules/roadmap/WORKFLOW.md)和[机制图](../modules/schematic/WORKFLOW.md) | 从本地 nsfc-roadmap 和 nsfc-schematic 1.0.7 提取离线布局与绘制部分，配经金示例。保留可编辑文件，另加导出校验和本地矢量 PDF 工具。上游组件变更见[发布记录](https://github.com/huangwb8/ChineseResearchLaTeX/releases) |
| 图形校验 | [validate_drawio.py](../scripts/validate_drawio.py) 引自 [Agents365-ai/drawio-skill](https://github.com/Agents365-ai/drawio-skill/blob/69013785844297f4604f77e2381026702688ea1c/skills/drawio-skill/scripts/validate.py)。本地 [check_figure.py](../scripts/check_figure.py) 另核对隐藏元素与导出文件 |

随包保留 [ChineseResearchLaTeX 的 MIT 许可](../modules/LICENSE-ChineseResearchLaTeX.txt)及 [drawio-skill 的 MIT 许可](../scripts/LICENSE-drawio-skill.txt)。核对更新时比较实际文件与数据，版本号相同仍可能存在脚本差异。更新库时同时维护年度字段和复核说明。正式申报仍查当年官方指南。

## 参考的做法

下列项目仅用于比较工作方法，未引入其程序、数据或在线服务。

- [NSFC 本子把脉](https://github.com/jiankang1991/nsfc-benzi-audit) 与 [dsh-grant-cn](https://github.com/PerryLink/dsh-grant-cn) 启发了[跨材料核对](proposal.md#跨材料核对)，把科学问题、研究任务、图示、预算和证据逐项关联。
- [申请代码图谱](https://github.com/Kassisong/nsfc-application-code-atlas) 用于比较学科层级与邻近方向的展示方式。
- [nsfc-figure](https://github.com/njzjz/nsfc-agent-skills/tree/main/nsfc-figure) 用于比较图面验收、源文件与发布件分离及元数据检查。
