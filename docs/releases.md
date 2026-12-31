# 技能版本与本机回退

当前补丁版本为 [v1.3.1](https://github.com/wangyouan/codex-personal-kit/tree/v1.3.1)，含 27 个自管技能、450 个可移植文件。见[本次更新](release-v1.3.1.md)和 [v1.3.0 正式版说明](release-v1.3.0.md)。清单 `[kit]` 中的 `version = 2` 表示清单格式。

| Git 标签或历史节点 | 本机切换参数 | 内容 |
| --- | --- | --- |
| `v1.3.1` 补丁版 | `-Version v1.3.1` | [主力机按任务优先用 GPT 赠额](../skills/research-orchestrator/references/openai-api.md)，保留授权、停用和跨平台复核规则 |
| `v1.3.0` 正式版 | `-Version v1.3.0` | [主力机 OpenCode](../skills/research-orchestrator/references/local-opencode.md)、AMD 工作区、跨平台复核、赠额保护和断点续跑 |
| 本机试用快照（未单独发布） | `-Version v1.2.1-rc11` | 研究编排器可按需使用 [OpenAI 官方 Responses API 和原生异步 Batch API](../skills/research-orchestrator/references/openai-api.md)，保留 SCNet 现有分工 |
| 本机试用快照（未发布） | `-Version v1.2.1-rc10` | [SCNet 批处理断点续跑](../skills/research-orchestrator/references/scnet-batch.md)，按稳定记录 ID 只发送从未开始的独立任务 |
| 本机试用快照（未发布） | `-Version v1.2.1-rc9` | [SCNet 单笔故障隔离](../skills/research-orchestrator/references/scnet-direct.md)，已停止的未决请求保留整笔预留，其他独立任务可继续 |
| 本机试用快照（未发布） | `-Version v1.2.1-rc8` | SCNet 逐笔结算，正常回执释放预留差额，未决请求阻止同模型派发 |
| 本机试用快照（未发布） | `-Version v1.2.1-rc7` | [主力机直连 SCNet](../skills/research-orchestrator/references/scnet-direct.md)，两个模型分账、先验收后启用，仅用赠额 |
| 本机试用快照（未发布） | `-Version v1.2.1-rc6` | Codex 可主动选择 [SCNet-Max 免费工作区](../skills/research-orchestrator/references/amd-opencode.md#免费额度保护)，仅用赠额，出错即停 |
| 本机试用快照（未发布） | `-Version v1.2.1-rc5` | [所有研究项目默认考虑 AMD OpenCode](#研究项目的默认分工)，由 Codex 自主选择适合委派的公开或合成子任务 |
| 本机试用快照（未发布） | `-Version v1.2.1-rc4` | AMD 工作区逐条核对测试命令的最终退出码，支持中文测试路径和 `src/data/` 等普通相对目录。短简报限制保持不变 |
| 本机试用快照（未发布） | `-Version v1.2.1-rc3` | [AMD OpenCode](../skills/research-orchestrator/references/amd-opencode.md) 可处理短简报，在指定文件副本上诊断问题或生成补丁，交回本机审核。仅限已审核的公开或合成内容。沿用 rc2 的授权和模型顺序 |
| 本机试用快照（未发布） | `-Version v1.2.1-rc2` | 厦大 Kimi K3.2 Flash 用于基础任务，独立复核须同时避开相同平台和模型家族 |
| 本机试用快照（未发布） | `-Version v1.2.1-rc1` | 普通材料按本机授权分工，交叉审核排除同一模型 |
| `v1.2.0` 正式版 | `-Version v1.2.0` | 27 个技能，含分任务输出预算和流式接收 |
| 理论验证更新 | `-Version formalecon` | 27 个技能，含 L2 和可选 Lean 验证，沿用旧输出预算 |
| 本机候选快照 | `-Version v1.2.0-rc3` | 26 个技能，保留已保存的候选内容，未创建同名 Git 标签 |
| `v1.1.0` 正式版 | `-Version v1.1.0` | 25 个技能 |

## 研究项目的默认分工

从 rc5 起由 [research-orchestrator](../skills/research-orchestrator/SKILL.md) 在任务拆分阶段决定是否委派。本机项目无需点名服务器。AMD 只接收经审核可公开的材料或合成样例。直连模型的优先级、普通任务授权和独立复核规则保持原样。

rc6 允许 Codex 在新任务开始时主动选择 SCNet-Max。已核验的免费开关和有效的 AMD 限时授权缺一不可。新赠额不自动续期。脚本仍要求准确模型和免费参数，保留原有调用及失败处理边界。回到 rc5 后，使用 SCNet-Max 又需要用户点名。

rc7 增加 Windows 本机直连，单轮可验证代码和公开资料结构化优先 SCNet-Max，低风险短文本分类整理可用 GLM-5.3-Flash。只发送经审核公开或合成的简报。两模型独立核验赠额和控制台开关，Max 扣除 AMD 预留。接入前核对合成题回执与抵扣，异常即停。常规目的地和普通材料授权不变。

rc8 保留各设备的份额与仅免费条件。在 Windows 端用唯一编号核对预留和回执，先按用量结算再保存结果。历史账本不追溯，未确认请求不自动解冻。AMD 账本和服务端行为不变。

rc9 在 Windows 直连中隔离单笔故障。已停止但缺少最终回执的普通请求保留原编号和全部预留，同一笔禁止重发。其他独立任务仍须通过原有仅免费、授权、资料和账本检查。故障按阶段分类，项目只提交[脱敏故障摘要](../rules/scnet-incidents.md)，由技能维护对话集中排查。旧未决记录仅在用户明确授权时按[主力机直连说明](../skills/research-orchestrator/references/scnet-direct.md)逐笔隔离，版本切换不会代为处理。

rc10 新增 [scnet_batch.py](../skills/research-orchestrator/scripts/scnet_batch.py)，沿用 rc9 的直连控制器和仅免费保护。批量任务使用稳定的记录 ID，续跑时跳过已成功、已开始、失败或未决的记录，只处理从未开始的独立任务。进度和结果保存在项目本地工作目录。续跑时沿用原批次进度，不要换 ID 或清空记录重发。详见[批处理说明](../skills/research-orchestrator/references/scnet-batch.md)。

rc11 在本机试用 [OpenAI 官方 API](../skills/research-orchestrator/references/openai-api.md)。研究编排器可按任务需要和本机授权，通过 [openai_direct.py](../skills/research-orchestrator/scripts/openai_direct.py) 使用 Responses API，通过 [openai_batch.py](../skills/research-orchestrator/scripts/openai_batch.py) 提交原生异步 Batch 作业。独立复核须排除同平台和同模型家族，OpenAI API 与 Codex 属于同一平台。SCNet 分工、资料限制和仅免费保护保持不变。

两个 OpenAI 入口共享组织赠额，不查询余额、不充值、不回退到付费渠道。本机脚本无法指定平台扣款来源，只有确认组织没有付费余额、自动充值或后付费渠道时才能启用。API 密钥仅保留在本机，Codex 继续使用 ChatGPT 登录。

主力机在 Codex 主目录的 `AGENTS.md` 中单独保留以下入口，项目文件无需逐个修改。其他设备如需相同默认行为，先备份该文件，再合并以下段落。安装与快照切换脚本不会覆盖全局说明。入口跟随当前安装的技能版本，回到 rc4 可恢复原选用条件。完全撤除此提示时只移除新增段落，保留其他编辑。

```markdown
## 研究项目分工

- 所有研究项目拆分实质任务时，按已安装的 `research-orchestrator` 当前版本自主选择分工，包括是否交给 AMD OpenCode。遵守用户指定的范围、项目权限和资料限制。
```

### v1.2.1-rc5 本机验收（2026-12-28）

两次独立试用覆盖六个场景。可公开的跨文件修复选 `agent`，只读排错选 `diagnose`。基金摘要、受限数据、服务器进程检查和超时后的独立复核问题均未自动转交 AMD。

另用两份合成文件实际验证。厦大 M4 在 AMD 副本中将均值函数改为只剔除 `None`，保留合法零值。原断言在修改前失败，补丁未改动测试文件。远端执行和本机重放都返回 `RATE_OK`，本机另验四个边界用例。180 项 Python 测试、PowerShell 同步集成测试及 rc4 → rc5 → rc4 → rc5 临时切换通过。

## v1.2.1-rc4 本机验收（2026-12-28）

本次只更新 `research-orchestrator` 的两份 AMD 控制脚本和使用指南。180 项 Python 测试通过，其中 AMD 专项 42 项。用全量快照在临时目录完成 rc3 → rc4 → rc3 → rc4 切换，安装后核对全部 436 个文件一致。用 rc4 重新核验下面四份既有合成任务回执，没有再次请求模型。

## v1.2.1-rc3 本机验收（2026-12-28）

**服务器实测由「AMD Server 管理｜OpenCode 与模型接入」会话完成。** 该会话报告服务器已切换到 release03.1，沿用 OpenCode 2.6.7。简报离线检查通过 108/108 项，工作区离线样例分别完成 `agent` 8 步和 `diagnose` 4 步。以下为真实模型处理合成材料的结果，步数与离线样例分开计。

| 模型 | 管理会话实测 | 本机技能维护会话复核 |
|---|---|---|
| 厦大 M4 | 经已安装的 `amd_workspace.py` 两次读取、修改副本并运行测试，返回 `PASS92` | 临时副本重放补丁，原断言不变，复测通过 |
| 厦大 GLM-5.4 | 只读诊断仅调用一次 `read`，无补丁 | 复算 54 减 9 得 45，原记录 43 少计 2 |
| SCNet-Max | 仅用赠额完成读、改、测，续接后新建测试文件并执行 | 两份回执的任务号衔接正确，临时副本复测得到 67 和 33 |

本机技能维护会话核对已有回执，未重复请求模型。177 项 Python 测试通过，rc2 → rc3 → rc2 → rc3 切换演练通过。rc3 含 27 个受管技能、436 个文件，仅两项技能的 10 个文件发生变化。

管理会话确认本次 SCNet-Max 本地赠额授权于北京时间 2027-01-03 23:40 停止接收新请求。用尽或到期即停，续用前须重新核对控制台的免费开关与可用赠额。此日期仅记录当次授权，不随技能快照恢复。

## 普通材料分工与交叉审核

当前版本从干净的 `v1.3.1` 标签工作树保存，默认快照名为 `v1.3.1`。保存命令读取当前工作树，遇到重名快照会停止。升级前确认本机已有当前安装版本的完整快照。请勿用当前内容补建旧版，也不要在切换前用单技能安装覆盖旧版。切换只涉及受管技能，仓库的 `ops/` 和服务器上的 OpenCode 部署均保持原样。

切换前先在本机单独备份模型偏好 `research-orchestrator.json` 和[普通任务授权名单](../skills/research-orchestrator/references/routing.md#本机偏好) `research-orchestrator.routine.json`，记录原本缺失的文件。两份文件均位于 Codex 主目录，快照不包含它们，切换脚本也不会修改它们。若有旧快照名，先按[迁移步骤](#迁移旧快照名)处理。

在仓库根目录用 PowerShell 7 操作。已保存本次快照时跳过前两行。每次核对预览后再应用。

```powershell
.\scripts\save-skill-version.ps1 -Version v1.3.1 -DryRun
.\scripts\save-skill-version.ps1 -Version v1.3.1 -Apply
.\scripts\switch-skill-version.ps1 -Version v1.3.1 -DryRun
.\scripts\switch-skill-version.ps1 -Version v1.3.1 -Apply
```

从 v1.3.1 回到本机已有的 v1.3.0 快照时，先等在途调用结束，再预览并核对差异。回退后使用具体来源名，旧版不识别 `openai-auto`。本机授权、暂停状态及批次进度不变。新开会话加载切换后的技能。

```powershell
.\scripts\switch-skill-version.ps1 -Version v1.3.0 -DryRun
.\scripts\switch-skill-version.ps1 -Version v1.3.0 -Apply
```

如需回到 rc11，先等在途任务结束，确认已有该设备的快照。早期 rc11 快照可能不含主力机 OpenCode。保留登记文件、模型偏好、每笔回执和进度目录，避免重复发送。切换后新开会话。

```powershell
.\scripts\switch-skill-version.ps1 -Version v1.2.1-rc11 -DryRun
.\scripts\switch-skill-version.ps1 -Version v1.2.1-rc11 -Apply
```

从 rc11 回退到已保存的 rc10 时，先等本机调用脚本退出。回退会移除 OpenAI 的两个脚本和指南，保留 SCNet 批处理功能。切换不修改本机凭据、登录状态、授权或项目记录，也不会取消或重提已交给 OpenAI 的批次。需要取回结果时，切回 rc11 并沿用原批次编号和本地记录。

```powershell
.\scripts\switch-skill-version.ps1 -Version v1.2.1-rc10 -DryRun
.\scripts\switch-skill-version.ps1 -Version v1.2.1-rc10 -Apply
```

从 rc10 回退到已保存的 rc9 时，先等在途任务结束，再执行以下命令。回退会移除受管技能中的批处理脚本和指南，保留项目本地的进度与结果。需要继续原批次时，先切回 rc10，再使用原进度和记录 ID 续跑。

```powershell
.\scripts\switch-skill-version.ps1 -Version v1.2.1-rc9 -DryRun
.\scripts\switch-skill-version.ps1 -Version v1.2.1-rc9 -Apply
```

从 rc9 回退到已保存的 rc8 时执行以下命令。切换前先等正在执行的请求结束。快照不包含 SCNet 授权、账本和凭据。保留本机授权，不要用历史副本覆盖当前账本。回退不会恢复旧账本、重新授予额度或解除冻结。rc8 沿用账本中的可用部分，后续新故障按 rc8 的规则处理。若继续回退到 rc6 或更早的版本，先核对偏好中的停用项，旧版本无法识别 `scnet-max` 和 `scnet-glm-flash`。

```powershell
.\scripts\switch-skill-version.ps1 -Version v1.2.1-rc8 -DryRun
.\scripts\switch-skill-version.ps1 -Version v1.2.1-rc8 -Apply
```

切换后新开会话。如果还要使用本机旧版 `switch-model-routing.ps1` 在 rc1 和 rc2 之间恢复模型分工，请先按上面的命令回到 rc2。该脚本只识别当时的 rc1 和 rc2。若更早的版本不支持新增模型或角色名单，先按目标版本的本机备份还原两份配置并核对授权，再派发任务。不要自动添加渠道或扩大权限。返回新版时也要核对相应配置。支持普通任务名单的版本在缺少授权时仅使用本机，`v1.2.0` 正式版会忽略这份名单。

## 迁移旧快照名

以下命令使用 `main` 中的 PowerShell 7 脚本。发布时的 Git 标签 `v1.2.0` 保留旧版脚本，切换本机快照时请使用更新后的脚本。

仅在已有旧快照的设备上运行一次。脚本将原来的 26 技能快照 `v1.2.0` 改为 `v1.2.0-rc3`，把 `output-budget` 改为 `v1.2.0`。它保留各设备实际保存的文件，并核对哈希。候选快照可能包含 RC3 测试之后的更新。原件保存在 `backups/personal-kit/v120-names-<批次>/`。迁移不会切换当前安装或更改模型偏好。若只有候选版，迁移不会凭空生成正式版。

```powershell
.\scripts\migrate-v120-snapshots.ps1 -DryRun
.\scripts\migrate-v120-snapshots.ps1 -Apply
```

预览显示零项时无需执行第二行。旧备份说明中的 `-Version output-budget` 仍可用于切换到正式版。需要试用候选版时，先核对预览，再应用。

```powershell
.\scripts\switch-skill-version.ps1 -Version v1.2.0-rc3 -DryRun
.\scripts\switch-skill-version.ps1 -Version v1.2.0-rc3 -Apply
```

## 分任务输出预算

协作技能支持[按角色分配用量、长任务和截断诊断](../skills/research-orchestrator/references/routing.md#输出预算)。以下示例用于恢复已有的正式版快照。没有旧快照时，应从 Git 标签 `v1.2.0` 的受管技能保存正式版，避免把当前试用版误存为正式版。其他设备首次安装见 [README](../README.md#install-on-a-computer)。

```powershell
.\scripts\switch-skill-version.ps1 -Version v1.2.0 -DryRun
.\scripts\switch-skill-version.ps1 -Version v1.2.0 -Apply
```

从 `formalecon` 升级后，如需回退，单独运行以下命令。从 `v1.1.0` 直接升级的用户请用[对应版本的回退命令](#回退)。切换后新开会话。

```powershell
.\scripts\switch-skill-version.ps1 -Version formalecon -DryRun
.\scripts\switch-skill-version.ps1 -Version formalecon -Apply
```

以下为历史更新记录。恢复旧版请使用对应的已有快照，避免用新工作树保存旧快照名。

2026-12-19 的 `main` 含 26 个自管技能、427 个可移植文件。相较下表的 RC3 多了本地表格处理脚本。符合授权范围的执行任务优先交给 Gemini Helium，复核另行分工。详见[实测记录](helium-evaluation.md)和[当前路由](../skills/research-orchestrator/references/routing.md)。已保存的同名快照不会自动更新，切换前请核对内容。

| 版本 | 对应内容 | 技能快照范围 |
| --- | --- | --- |
| v1.2.0 候选 RC3 | [研究协作与独立复核](../skills/research-orchestrator/SKILL.md)、[基金五个模块](../skills/econ-fin-grants/references/sources.md)、三版切换 | 26 个自管技能，426 个可移植文件。在隔离目录验证 |
| [v1.1.0](https://github.com/wangyouan/codex-personal-kit/tree/v1.1.0) | [研究设计、基金、论文与审稿分工](research-skills.md)，[实证方法与软件选择](skill-routing.md)，8 个旧国自然包迁至 [archive](../archive/) | 25 个自管技能，367 个可移植文件 |
| [v1.0.0](https://github.com/wangyouan/codex-personal-kit/tree/v1.0.0) | 本轮整合前的 `ac55ba1`。旧国自然包当时已暂停自动安装，这台电脑仍保留原有入口 | 22 个自管技能和 8 个旧国自然包，536 个可移植文件 |

v1.1.0 新增 `econ-fin-research-design`、`econ-fin-grants` 和 `econ-fin-empirical`。实证入口共用 DID、IV、RDD 等方法说明，按任务选 Stata、R 或 Python。旧项目依赖的 `stata-runner`、`get-review-theme` 和 `check-review-alignment` 保留显式调用。

## v1.2.0 候选 RC3 的变化

- 合入 [f5cac3b](https://github.com/wangyouan/codex-personal-kit/commit/f5cac3b25e5de717f0347a21e7c42141f1feff5f) 的预算、申请代码、原稿润色、可编辑技术路线图与机制图。Windows 探测 draw.io 时会跳过不可读的安装路径。真正的导出失败仍需检查。旧国自然入口维持归档。
- 新增 `research-orchestrator`。Codex 统一分工、核查结论。公开简报按任务优先直连厦大 M4、GLM-5.4 或 DeepSeek，受限材料按许可使用校内 GLM 或本机千问。RC3 取消常规派发前的额度和目录查询，直接执行，收到明确额度不足、限流或模型不可用错误时切换备用。CodeBuddy 审核用 Kimi K3.1 Pro 或 MiniMax M4。详见[调用与备用顺序](../skills/research-orchestrator/references/routing.md)。
- 版本切换增加完整安装校验和首次安装路径。同步检查补充校园和 Google API 密钥的常见明文赋值。账号、模型文件及工具安装不随技能版本切换。

### 候选版验证记录

2026-12-12 在临时 Codex 主目录复制两份历史快照，依次试切 v1.1.0 → v1.2.0 → v1.0.0 → v1.1.0 → v1.2.0。每步逐文件 SHA-256 一致，系统技能测试文件未变。末次重装预览零改动。从完整 v1.1.0 升级涉及基金 56 个文件、研究协作 6 个文件。

- Anaconda `codex` 的 Python 3.12 下通过 81 项测试和 26 个技能入口校验。`pwsh -NoProfile -File ./scripts/test-sync.ps1` 使用临时克隆检查安装、回备、首装、快照篡改、混装及三版间的双向切换。
- 路线图、机制图均以随包样例生成并检查 PNG。桌面 draw.io 直接导出 PDF，内置渲染器产生的纯文字和形状 SVG 另用 Playwright 导出 PDF。两条路径均得到单页、文字可提取的结果。含 HTML 标签的桌面版 SVG 不交给内置转换器。
- RC2 用虚构简报测试过四个厦大入口和本机千问。GLM-5.4 改写曾扩大研究对象范围，主助手仍须核对原文。RC3 直接用厦大 M4 复算，未查询余额或目录。额度用尽、限流及发送后断连均用离线模拟验证，本轮未用 AGY 生成内容。
- RC3 的 CodeBuddy 整包初审超时，改为分文件独立审查。Kimi K3.1 Pro 检查派发与资料范围，MiniMax M4 检查错误处理。两者均用 `delegate.py` 实测复核通过，按返回事件核对模型。修复了双审示例缺少授权范围、成功回复被误判、旧字段名误拦审查代码、429 含明确账户额度不足时仍尝试同平台模型等问题。遇到超时与额度码冲突的响应时停止派发，避免重复发送。
- `local` 和 `campus` 执行时要求 `--output` 指向本地新文件，避免在终端打印受限答复。仅限本机的材料仍须确认 Ollama 模型确实位于本机。

### 2026-12-15 的工作树验证

RC3 包保持原样。工作树增加点名调用个人 DeepSeek Pro 的两个入口。实测直连和 Claude Code 2.1.347 转接均返回 `deepseek-v4-pro`，CodeBuddy 2.191.3 返回 `minimax-m4`。用虚构样例核对过滤缺失值时是否保留零值，再由 Python 独立复算。Claude Code 初试出现连接重置，改用隔离的兼容接口配置后完成验证。未查询余额，未修改全局 Claude 配置。详见[个人 DeepSeek Pro](../skills/research-orchestrator/references/routing.md#个人-deepseek-pro)。

## FormalEcon

以下步骤对应历史提交 `c3c6c1e`。当前版本见[升级与回退](#普通材料分工与交叉审核)。若从 26 个技能直接升级，可以先保存 `pre-formalecon`，然后将下面命令中独立的 `-Version formalecon` 改为 `-Version v1.3.1`。

当时的候选快照（现名 `v1.2.0-rc3`）含 26 个技能，可能早于模型偏好更新。`pre-formalecon` 记录升级前实际安装的 26 个技能，`formalecon` 从当时的工作树保存 27 个技能。两者均不包含账户配置、模型偏好、Lean 工具链或编译缓存。模型偏好单独在本机备份，切换只影响受管技能。

用 PowerShell 7 在含新版脚本的仓库根目录执行。非标准主目录需给各命令传入相同的 `-CodexHome`。只创建缺少的快照，已存在时先核对来源，脚本不会覆盖。已有完整的 26 个技能时先确认安装内容，若有本地改动须单独备份和审阅。全新空目录跳过保存旧版的两条命令。

```powershell
.\scripts\save-skill-version.ps1 -Version pre-formalecon -DryRun
.\scripts\save-skill-version.ps1 -Version pre-formalecon -Apply
.\scripts\save-skill-version.ps1 -Version formalecon -DryRun
.\scripts\save-skill-version.ps1 -Version formalecon -Apply
.\scripts\switch-skill-version.ps1 -Version formalecon -DryRun
.\scripts\switch-skill-version.ps1 -Version formalecon -Apply
```

退回本次更新前的实际安装时执行下列命令。重新启用新版时将参数改为 `formalecon`。脚本校验快照和现有安装，遇到后续修改或混装会停止。切换后新开会话。

```powershell
.\scripts\switch-skill-version.ps1 -Version pre-formalecon -DryRun
.\scripts\switch-skill-version.ps1 -Version pre-formalecon -Apply
```

## 回退

```powershell
# 从正式版退回 v1.1.0。停用研究协作和 Lean 入口，恢复此前的基金包。
.\scripts\switch-skill-version.ps1 -Version v1.1.0 -DryRun
.\scripts\switch-skill-version.ps1 -Version v1.1.0 -Apply
```

```powershell
# 回到整合前。恢复 8 个旧国自然入口，停用 v1.1.0 及其后新增的入口。
.\scripts\switch-skill-version.ps1 -Version v1.0.0 -DryRun
.\scripts\switch-skill-version.ps1 -Version v1.0.0 -Apply
```

- 快照位于 Codex 主目录下 `archive/personal-kit/<版本>/`，各有 `skills/` 和 `SHA256.json`。脚本校验已存在的各版快照及目标快照，本机受管范围须整体匹配其中一版。内容被改动、缺少源版本或混装时会停止。先另存并核对改动。哈希用于核查一致性，快照本身须取自可信来源。
- 切换仅覆盖表内技能的可移植文件。被替换或移除的原件另存于 `backups/personal-kit/<批次>/`。空目录和缓存可能保留，是否停用以入口 `SKILL.md` 为准。系统及外部技能、规则、记忆、软件环境、仓库和远端均不随之切换。
- 新开会话检查技能列表。试用旧版期间，在恢复新版前避免从新版仓库全量安装或回备，以免混用两版内容。

## 其他设备

Git 标签保存仓库源码，本机快照不上传。可用 `git diff --stat v1.3.0 v1.3.1` 比较已发布版本。只需查看历史文件时可用 `git show v1.1.0:skills-manifest.toml`。

新克隆可按[安装说明](../README.md#install-on-a-computer)操作。若只需受管技能且受管范围完全为空，也可以先保存当前工作树对应的快照，再切换到该快照。没有历史快照的机器不能直接退回历史版本。常规安装与回备跳过归档包，不会清理其他设备已有的旧入口。
