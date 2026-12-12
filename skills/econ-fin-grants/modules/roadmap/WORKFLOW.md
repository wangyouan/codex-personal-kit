# 经济金融项目技术路线图

用于说明“研究将怎样推进”。若重点在政策、行为与结果之间的理论联系，改读 [机制图工作流](../schematic/WORKFLOW.md)。两图同时需要时，共用研究问题和变量名称，各自生成独立图稿。

## 从申请书提炼内容

1. 核对申请书中的科学问题、子课题、数据、识别策略和拟检验的解释。按实际依赖关系排列步骤，保留并行子课题。区分拟申请的数据和已经取得的数据。材料缺口写进待核实清单，避免填入推测的样本或结果。
2. 在项目中复制 [example.yaml](example.yaml)，将信贷示例替换为项目内容。用中文短句说明每步做什么、产生什么、下一步用到什么。图题用 `title` 记录，默认交给正文图注排版。
3. 每个 `phases` 元素有短标签 `label` 和二维列表 `rows`，每行可放并列方框。每个方框写唯一 `id` 与 `text`，可用 `kind` 区分主任务 `primary`、辅助任务 `secondary` 和风险 `risk`。少量步骤优先 `layout_template: classic`，并行任务可试 `three-column` 或 `layered-pipeline`。不需要下载模板图片。

## 在本地生成和检查

使用 Python 3.10 或更新版本、PyYAML、Pillow 和中文字体。以本目录为工作目录，输入和输出路径替换为项目中的绝对路径，未指定项目时用当前用户工作区。每次使用新目录。

```sh
python -B scripts/generate_roadmap.py --spec-file "<项目>/图稿/路线.yaml" --output-dir "<项目>/图稿/路线-v1"
```

- 按[图形交付检查](../../references/figures.md)复查 `.diagnostics/figure-check.json` 和 `evaluation.json`，打开 PNG 核对 A4 实际嵌入尺寸下的可读性。每条箭头都要与正文中的任务依赖相符。发现问题就改项目 YAML 后换目录重绘。
- 交付 `roadmap.drawio` 可编辑源文件、SVG、PNG 和 PDF，并给出图注。保留项目 YAML，`.diagnostics` 含规格副本及本机诊断信息，留在本地。
- 发现 Draw.io 桌面版命令行工具时使用本地导出。缺少该工具时，内置绘图只保证基本阶段连线，SVG 为简化版，PDF 为位图。复杂分支须逐项比对可编辑文件和导出图，必要时用桌面版重导或改用机制图工作流。说明实际使用的导出方式。无需上传申请书或配置外部绘图服务。

本模块改编自 Bensz Conan 的 `nsfc-roadmap` 1.0.7，保留本地布局、导出与检查功能。见 [ChineseResearchLaTeX](https://github.com/huangwb8/ChineseResearchLaTeX) 和 [MIT 许可](../LICENSE-ChineseResearchLaTeX.txt)。
