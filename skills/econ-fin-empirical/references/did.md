# DID 与政策事件研究

## 确定要比较谁

先声明目标效应及人群。一个时点的政策 DID 比较处理组在政策前后的变化与同期可信对照组的变化。分期实施时，可先定义 ATT(g,t)，即首次在 g 期处理的群体在 t 期相对未处理状态的平均效应，再决定按事件时间、日历期或群体如何汇总。估计目标决定可用实现。

1. 记录分配单位、观测单位、时间粒度、公告与实际暴露、提前反应窗口。面板核对单位时间键和退出，重复截面核对构成可比性。把不可逆处理、退出再进入、连续强度区分开。金融收益率事件研究需定义市场基准和异常收益，不能直接套用政策 DID。
2. 为每期说明哪些单位已处理、尚未处理或从未处理。排除被预期反应污染的比较。审查未处理潜在结果的平行趋势、样本变动、溢出、同期变化与共同支持。没有适用对照的时期标出识别缺口。
3. 共同实施且满足假设时可用组别与政策后交互，或含单位和时间固定效应的处理指标。分期且效应异质时，普通 TWFE 可能包含已处理组与后来处理组的比较。先明确所需的组期效应、交互加权事件效应或反事实插补，再匹配方法。处理可逆时重查目标，不强制编码成首次处理后永久生效。
4. 动态效应保留参照期、窗口合并方式、各期实际支持的群体和权重。分清点态与同时置信区间。预趋势检验与事后效应分开解释，未拒绝不能证明平行趋势。按处理分配和误差相关性确定推断层级。

**最小交接示例**。甲在第 2 期实施，乙在第 4 期实施，丙从未实施。若允许尚未处理者作对照且无提前反应，第 3 期乙和丙都可能作为甲的对照。若提前一期反应，乙在第 3 期已不再合格。第 4 期后两种设计的比较来源可能不同于早期。更换软件时逐期核对这张资格表。

## 实现差异

| 实现 | 对齐要点 |
|---|---|
| Stata | 共同实施可按原规格使用线性 FE 或 `didregress`、`xtdidregress`。异质处理的重复截面与面板分别查 `hdidregress` 和 `xthdidregress`。若指定其他程序，先核实 ado、对照设定及聚合；不要以本机已有命令替代指定估计量。见 [Stata 实现](../../stata-regression-workflow/SKILL.md) |
| R | 对照 [did 与 fixest 示例](../../r-econometrics/references/did-event-study.md)。`att_gt` 的未处理组编码和 `sunab` 日历时间写法不同。不要把样本前已处理者误当作从未处理。按所需聚合显式配置 `aggte` 等 |
| Python | [PyFixest](../../pyfixest/SKILL.md) 中按版本查 `event_study`、`did2s`、`lpdid` 等的对照组、平衡要求与目标。不要用可用的另一种事件研究代替用户点名的组期 ATT |

只有授权探索时才进入 [DID 候选和诊断流程](../../auto-mining-did/SKILL.md)。固定设计的单次估计或方法比较不自动触发行业筛选、去趋势、HonestDiD 或额外估计量。

参考 [did](https://bcallaway11.github.io/did/articles/did-basics.html)、[sunab](https://lrberge.github.io/fixest/reference/sunab.html)、[Stata 异质 DID](https://www.stata.com/features/overview/heterogeneous-difference-in-differences/)、[PyFixest 事件研究](https://pyfixest.org/tutorials/difference-in-differences.html)。
