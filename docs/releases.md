# 技能版本与本机回退

2026-12-12 为本轮整理前后各保留一个 Git 标签。清单 `[kit]` 中的 `version = 2` 表示清单格式，保持原值。

| Git 标签 | 对应内容 | 当天的本机快照 |
| --- | --- | --- |
| [v1.1.0](https://github.com/wangyouan/codex-personal-kit/tree/v1.1.0) | [研究设计、基金、论文与审稿分工](research-skills.md)，[实证方法与软件选择](skill-routing.md)，8 个旧国自然包迁至 [archive](../archive/) | 25 个自管技能，367 个可移植文件 |
| [v1.0.0](https://github.com/wangyouan/codex-personal-kit/tree/v1.0.0) | 本轮整合前的 `ac55ba1`。旧国自然包当时已暂停自动安装，这台电脑仍保留原有入口 | 22 个自管技能和 8 个旧国自然包，536 个可移植文件 |

v1.1.0 新增 `econ-fin-research-design`、`econ-fin-grants` 和 `econ-fin-empirical`。实证入口共用 DID、IV、RDD 等方法说明，按任务选 Stata、R 或 Python。旧项目依赖的 `stata-runner`、`get-review-theme` 和 `check-review-alignment` 保留显式调用。

## 在已保存快照的电脑上切换

在 **v1.1.0 的仓库根目录**用 PowerShell 7 操作。先看预览，确认范围后再执行对应的 `-Apply`。无需切换 Git 分支。若 Codex 目录不在 `~/.codex`，给每条命令传入相同的 `-CodexHome`。

```powershell
# 回到整合前。会恢复 8 个旧国自然入口，并停用 3 个新入口。
.\scripts\switch-skill-version.ps1 -Version v1.0.0 -DryRun
.\scripts\switch-skill-version.ps1 -Version v1.0.0 -Apply
```

```powershell
# 重新启用整合版。会再次停用旧国自然入口。
.\scripts\switch-skill-version.ps1 -Version v1.1.0 -DryRun
.\scripts\switch-skill-version.ps1 -Version v1.1.0 -Apply
```

- 快照位于 Codex 主目录下 `archive/personal-kit/<版本>/`，各有 `skills/` 和 `SHA256.json`。脚本先校验两份快照，再逐包比较。发现与两版都不一致的本机文件时会停止。先单独保存、核对这些改动。
- 切换仅覆盖表内技能的可移植文件。被替换或移除的原件另存于 `backups/personal-kit/<批次>/`。空目录和缓存可能保留，是否停用以入口 `SKILL.md` 为准。系统及外部技能、规则、记忆、软件环境、仓库和远端均不随之切换。
- 新开会话检查技能列表。试用旧版期间，在恢复新版前避免从新版仓库全量安装或回备，以免混用两版内容。

## 其他设备

Git 标签保存仓库源码，本机快照不上传。可用 `git diff --stat v1.0.0 v1.1.0` 比较版本。需要单独查看旧源码时用 `git worktree add --detach ../codex-personal-kit-v1.0.0 v1.0.0`，选择不存在的目标目录。

新克隆按[安装说明](../README.md#install-on-a-computer)操作。常规安装与回备会跳过归档包，无法重建旧电脑上额外安装的入口，也不会自动清理其他设备已有的旧入口。缺少任一快照时，切换脚本会停止。
