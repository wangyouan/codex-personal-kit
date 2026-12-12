# 图形交付检查

[技术路线](../modules/roadmap/WORKFLOW.md)与[机制图](../modules/schematic/WORKFLOW.md)都在本机绘制。默认保留可编辑源图和项目 YAML，并把正式插图与诊断文件分开。以下命令从 `econ-fin-grants` 根目录运行。示例以路线图为例，机制图将文件名改为 `schematic`。

## 源图与导出件

Windows 下会先查找 PATH 中的 draw.io，然后检查桌面版安装记录和常见安装目录。用导出日志中的可执行文件路径确认实际调用了桌面版。按图、按格式依次导出，不在本机另启智能体。复核时特别留意汇合箭头是否穿过分组标题，结构校验无法判断最终排版的全部遮挡。

两类生成器会自动写入本轮输出目录的 `.diagnostics/evaluation.json` 和 `.diagnostics/figure-check.json`。先看文字溢出、字号和布局，再处理节点、连线、隐藏元素、SVG 遗漏标签及 SVG 或 PNG 中可能嵌入可编辑原图的警告。结构错误会使生成命令报错。交叉或重叠可能是有意分组，需要对照图面判断。修改源图后用同名导出文件复查。

```sh
python -B -X utf8 scripts/check_figure.py "<输出目录>/roadmap.drawio"
```

校验器适用于本模块的单页、未压缩 Draw.io XML 与同目录同名 SVG、PNG。只有未压缩源文件时可单独运行 `python -B scripts/validate_drawio.py "<源文件>" --json`。源文件加密、压缩或改成图片后不能据此判断结构完整。检测嵌入源图仅覆盖已知标记，仍需人工核对发布件。项目原稿、隐藏层、批注和诊断文件不随插图公开。

## 需要矢量 PDF 时

优先查看本机实际导出结果。没有 Draw.io 桌面版命令行工具时，内置 PDF 使用位图。若内置 SVG 仅含文字与形状，优先额外输出可选中文字的 PDF。需要本机已安装 Playwright、pypdf 和 Edge，亦可指定 `--channel chrome` 或 `--channel chromium`。仅处理本地生成并核对过的 SVG。输出文件须为新路径。

```sh
python -B -X utf8 scripts/vector_pdf.py "<输出目录>/roadmap.svg" "<输出目录>/roadmap-vector.pdf"
```

脚本检查单页及可提取文字。实际打开成图或将 PDF 转成预览图，按正文宽度核对中文字体、旋转标签、分支、箭头和裁切。校对预测与已验证结论的区分，逐箭头确认与原稿一致。检查通过后优先交付可编辑原图、矢量 PDF、SVG 和 PNG。若只能生成位图 PDF，说明实际格式和待核之处。
