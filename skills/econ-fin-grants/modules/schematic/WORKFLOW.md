# 经济金融项目理论机制图

用于说明“为什么可能产生影响”。若需要展示数据准备、识别与验证的执行顺序，改读 [技术路线图工作流](../roadmap/WORKFLOW.md)。

## 从理论论证建立关系

1. 按正文列出制度或外生变化、行为主体、约束条件、传导渠道与结果变量。为每条路径找出相应假说，区分并行渠道、竞争性解释和调节因素。待检验的关系在图注中写明，不擅自增加方向或正负号。
2. 复制 [example.yaml](example.yaml) 到项目目录，替换所有信贷示例。规格顶层是 `schematic`，用 `title` 保存图题，默认由正文图注排版。`direction` 可设为 `top-to-bottom`、`left-to-right` 或 `bottom-to-top`。
3. 每个 `groups` 元素写 `id`、`label` 和 `children`。节点用唯一 `id` 和图中文字 `label`。逐条填写 `edges`，`from` 和 `to` 使用节点 ID，必要时加 `label` 标识假说编号。组的先后顺序不自动生成因果连线。让箭头的含义不依赖颜色。

## 在本地生成和检查

使用 Python 3.10 或更新版本、PyYAML、Pillow 和中文字体。以本目录为工作目录，把路径替换成项目中的绝对路径，未指定项目时用当前用户工作区。每次使用新目录。

```sh
python -B scripts/generate_schematic.py --spec-file "<项目>/图稿/机制.yaml" --output-dir "<项目>/图稿/机制-v1"
```

- 按[图形交付检查](../../references/figures.md)复查 `.diagnostics/figure-check.json` 和 `evaluation.json`，对照正文核查节点、边数、交叉遮挡及文字溢出。打开 PNG，沿每个分支核对箭头方向、汇合位置和 A4 缩放后的可读性。若缺边或错连，修改项目 YAML 后换目录重绘。
- 交付 `schematic.drawio` 可编辑源文件、SVG、PNG 和 PDF，附图注和假说与路径的对应关系。保留项目 YAML，`.diagnostics` 含规格副本及本机诊断信息，留在本地。
- 有 Draw.io 桌面版命令行工具时使用本地导出。缺少该工具时，内置绘图生成简化 SVG 与位图 PDF，部分线型、字体可能与可编辑文件有别。说明实际使用的导出方式，正式定稿前比对各版本，矢量 PDF 可用桌面版重导。无需上传申请书或配置外部绘图服务。

本模块改编自 Bensz Conan 的 `nsfc-schematic` 1.0.7，保留本地布局、导出与检查功能。见 [ChineseResearchLaTeX](https://github.com/huangwb8/ChineseResearchLaTeX) 和 [MIT 许可](../LICENSE-ChineseResearchLaTeX.txt)。
