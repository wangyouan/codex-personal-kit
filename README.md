# Codex Personal Kit

This repository is the shared source of truth for portable Codex skills, rules, and durable memory across multiple computers. It deliberately excludes Codex runtime state, authentication, secrets, caches, sessions, and SQLite databases.

**Current version [v1.3.1](https://github.com/wangyouan/codex-personal-kit/tree/v1.3.1)** · [Patch notes](docs/release-v1.3.1.md) · [Upgrades and rollback](docs/releases.md) · [Skill guide](docs/skill-routing.md)

## Maintenance handoff

Start here. Check the working diff and untracked files before editing. Preserve local changes. Use [the manifest](skills-manifest.toml) for ownership and install scope, [the inventory](docs/skill-inventory.md) for skill descriptions and [release history](docs/releases.md) for rollback. Consult only the relevant workflow below. Earlier chat instructions to install, test, sync or publish applied to those runs only.

Save release snapshots from a clean checkout of the tagged commit. The [old snapshot migration](docs/releases.md#迁移旧快照名) applies only to snapshots saved under the original v1.2.0 names.

## Research workflow references

- Use [OpenCode MCP](skills/research-orchestrator/references/opencode-mcp.md) first for eligible short public or synthetic briefs on an enrolled workstation. [Host source](scripts/oc_mcp/README.md) is separate from skill installation. No machine enrollment or credentials are distributed. The [standalone CLI](skills/research-orchestrator/references/local-opencode.md) has its own authorized GPT, XMU and SCNet routes. Choose one provider per task. Keep host enrollment local. Only a transient connection error before sending permits a second connection. Verify the provider response, final session event and saved text.

- Follow [current routing and local permissions](skills/research-orchestrator/references/routing.md#本机偏好). Codex verifies results. Ordinary unpublished briefs require local routine authorization and an allowlisted service. Highly sensitive material stays local. For independent review, pass actual prior provider IDs to `delegate.py --independent-of` and exclude matching platforms and families across fallbacks. SCNet-Max family remains unverified.
- [Direct SCNet](skills/research-orchestrator/references/scnet-direct.md) and [AMD OpenCode](skills/research-orchestrator/references/amd-opencode.md) accept only reviewed public or synthetic inputs. Retain per-model free-only safeguards, budgets, probe requirements and receipt checks. Freeze failed reservations, honor safety stops and follow [incident handling](rules/scnet-incidents.md). Never retry or switch to paid use. [Batch resume](skills/research-orchestrator/references/scnet-batch.md) starts only previously unstarted IDs.
- AMD requires strict SSH host checks, selected file copies for workspaces and local patch review. SCNet-Max requires verified free-only authorization, its model ID and `--scnet-free-only`. The default remains XMU `mm-m4`.
- On the authorized workstation, proactively use [grant-only GPT](skills/research-orchestrator/references/openai-api.md) for demanding public or synthetic research tasks. The standalone CLI resolves `--provider openai-auto --grant-only` by task to Astra for reasoning and review or Terra for evidence and extraction. Send independent, nonurgent complex records via native Batch. Preserve grant-only funding, no paid source, no balance checks and no resubmission. Codex sign-in stays unchanged. Codex and GPT share a platform and model family.
- [Grant tools and diagrams](skills/econ-fin-grants/references/sources.md) · [Research orchestration](skills/research-orchestrator/SKILL.md) · [Theory](skills/theoretical-economics-orchestrator/SKILL.md) defaults to L2 with optional [Lean verification](skills/formal-econ-lean/SKILL.md).

### Verify the theory examples

From the repository root in PowerShell 7, use the Anaconda `codex` interpreter as `$python` and point `FORMAL_ECON_DIR` to a prepared external checkout. The credit example tests a counterexample and both directions of its repair. The second example checks a payoff-only implication of the Holmström model and a Bayesian persuasion lemma. It requires built `Papers.Holmstrom1979.SignalModel` and `Papers.KamenicaGentzkow2011.InducedBeliefs` imports. For an isolated build add `--library` with the local module root.

```powershell
$verify = './skills/formal-econ-lean/scripts/verify.py'
& $python -B -X utf8 $verify --source tests/fixtures/formalecon/Credit.lean --decl Credit.counterexample --decl Credit.increase_iff
& $python -B -X utf8 $verify --source tests/fixtures/formalecon/Signals.lean --decl Incentives.no_payoff_only_improvement --decl Papers.KamenicaGentzkow2011.Environment.EquilibriumActionRule.senderUtilityAtBelief_le_of_isOptimal_of_inducesBelief
```

## Layout

```text
skills/               Self-maintained skills copied by the installer.
archive/              Recoverable skills that are intentionally not installed.
skills-manifest.toml  Install policy and pinned third-party skill sources.
rules/                Portable rules and operating notes.
memories/global/      Shared, curated memory.
memories/local/       Ignored templates for machine-local notes.
docs/                 Human-readable inventory used for the Joplin mirror.
scripts/              Install, export, validation, and mirror helpers.
```

## Install On A Computer

Clone this repository to a stable local path. Use PowerShell 7 (`pwsh`). Both scripts default to a read-only preview. Review the per-file additions, changes and deletions before applying.

```powershell
.\scripts\install.ps1 -DryRun
.\scripts\install.ps1 -Apply
```

Use `-SkillName xmu-mail` on either command to limit its scope. A named run skips rules and memories. A full run merges portable rules and global memory, keeping destination-only files. Keep machine settings in `rules/machine-environment.md`, `rules/local/` or `memories/local/` on the machine. These paths are excluded in both directions.

Use `-SkipExternal` for an offline install. Existing external skills are left in place unless you specify `-RefreshExternal`. Preview lists the upstream ref without downloading it or certifying the installed version. Apply fetches and checks external sources before changing any target. Archived and unknown skills are left alone.

## Capture Local Changes

The export script reads only exportable managed skills, portable rules and global memory. It requires Git for changes and refuses to overwrite staged, modified, deleted, untracked or ignored files reported by Git at the affected paths. Resolve any conflicts first or narrow the selection. Preview makes no changes for `git diff` to show.

```powershell
.\scripts\backup-from-codex.ps1 -DryRun
.\scripts\backup-from-codex.ps1 -Apply
git status
git diff
```

Both scripts mirror the eligible files **inside each selected skill**. Deleting a source file can therefore remove its counterpart. A missing installed skill is skipped during export. A present but incomplete skill without a nonempty `SKILL.md` stops the run. Caches, temporary files and generated directories such as `__pycache__`, `.tmp` and `outputs` are excluded in both directions. A portability scan screens the remaining source files before writing.

Apply recalculates the plan, stages incoming files and verifies SHA-256 hashes. Copies of replaced or removed files stay under `backups/personal-kit/<run-id>/` in the destination root (Codex home for installation, repository for export). Paths there match the originals. On a write failure the script attempts to restore completed changes, leaving concurrent edits alone. Inspect any recovery warnings and review the final diff. The scripts never commit or push.

Run `pwsh -NoProfile -File ./scripts/test-sync.ps1` with PowerShell 7.3+ and Git to exercise both directions in a disposable local clone with a mock Codex home. These tests use local Git transport only.

## Memory Model

Track durable cross-computer knowledge under `memories/global/`. Keep machine-specific notes under `~/.codex/memories/local/`, which Git ignores. Use `docs/skill-inventory.md` as the source for Joplin migration-note mirrors.

## What Not To Commit

Never commit credentials, auth files, `.env` files, tokens, SQLite databases, logs, session data, caches, or local tool configuration. The `.gitignore` file blocks the common cases, but review every diff before pushing.
