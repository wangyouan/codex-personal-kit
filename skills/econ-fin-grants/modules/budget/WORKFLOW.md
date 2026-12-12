# 预算测算与说明书

识别任务是核账、准备测算依据还是把已核实的说明排成 LaTeX 和 PDF。先按[项目与年度规则](../../references/funding-evidence.md)核对资金管理方式、模板、科目和单位要求。包干制项目先查是否需要说明书。其他资助方使用其自身表单。下方脚本只适配国自然五段式模板，材料不足时先列待核项。

## 整理证据与金额

- 复用申请人提供的预算表、正文与测算材料。参照[信息表](references/info_form.md)和[五段写作说明](references/budget-writing-rules.md)补缺。区分申请总额与直接费用，统一换算至万元，注明报价、制度依据和表格位置。
- 经济金融研究可按数据采购与授权范围、实地调研批次、访谈整理和研究辅助工作量核对支出。确认现有数据库权限及是否重复采购。不要自动套用旧项目金额、间接费率或采购门槛。未核实的金额不要当作零。无法确认的科目保留在待核清单。
- 分开检查设备、业务、劳务三项直接费用，合作转拨属于直接费用的组成部分，其他来源资金另列。与申请预算表、各单位分项表和正文核对。仅需查账时可以只交付逐项差异和依据，不必生成完整说明书。

## 使用模块

以下路径相对本目录。用 Python 3.10+，建议安装 PyYAML 读取自定义设置。优先使用项目已指定目录，只有无法确定写入位置时才询问。所有路径参数都使用绝对路径。每次用新的交付目录，避免覆盖成稿。

```sh
python -X utf8 scripts/init_budget_run.py --workdir "<项目目录>" --project-type general --material "<材料文件>" --output-dirname "<新目录名>"
python -X utf8 scripts/render_budget_project.py --spec "<初始化返回的 spec_path>"
```

1. 初始化支持 general、local、youth。按实际情况选用，材料可多次传入。脚本在项目的 `.nsfc-budget/run_*/` 创建材料副本及 `budget_spec.json`。只复制必要文件，避免把整个项目再复制到自身。已核实的金额可用 `--total-budget-wan` 传入。
2. 按申请人原稿和核实材料填写 JSON。补齐 `meta` 的预算模式、`budget_scope`（direct 或 total）、`requested_total_wan`、`direct_costs_total_wan`，总口径还需 `indirect_costs_wan`。逐项填 `budget.<科目>_wan`、`sections.<科目>.amount_wan` 和 `paragraphs`。金额未知时保留 null，明确没有支出才填 0。把依据、假设和缺口记入 `evidence`。
3. 有测算明细时，按完整科目录入 `evidence.line_items` 数组。单项示例为 `{"section":"business","task":"访谈整理","quantity":3,"unit_price_wan":0.2,"source":"报价单第 2 行"}`。脚本将数量乘单价并分科目汇总。比较独立来源时，把原表金额按原文件及页码或单元格另行摘录到本次运行目录的 UTF-8 CSV，令 `evidence.comparison_csv` 为该 CSV 相对运行目录的路径。表头为 `source,field,amount_wan`。field 可填 equipment、business、labor、transfer、other_source、direct、indirect、requested。每行是该来源中对应科目的**总额**，逐行与说明书比较。切勿用 spec 反填对照表。仅核对录入的数据，人工复查来源与正文内的金额。
4. 渲染脚本校验金额和路径，每次在新的 `render_*/` 保存 `validation_report.json` 与同名 Markdown。核对明细与外部对照行可查 JSON 中的 `normalized.reconciliation`。字数与设备占比提醒是模板建议，具体依当年要求。原件仍有待核项时标记草稿。
5. 默认用 XeLaTeX 编译并交付可编辑项目与 `budget.pdf`。模板依赖 ctex、xeCJK、fontspec、titlesec 与 Fandol（或仿宋和黑体）、Times New Roman 或 TeX Gyre Termes。缺编译环境可加 `--skip-compile` 只验证并导出源文件，明确未生成 PDF。检查编译日志、缺字、溢出、边框、金额与最终 PDF。重试前换新输出目录。

本模块改编自 Bensz Conan 的 [nsfc-budget 0.1.2](https://github.com/huangwb8/ChineseResearchLaTeX/tree/main/skills/nsfc-budget) 本地版本，保留 [MIT 许可](../LICENSE-ChineseResearchLaTeX.txt)。模板为排版参考，不含原包的商业字体或样例 PDF。
