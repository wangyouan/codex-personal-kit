# Codex Personal Kit

This repository is the shared source of truth for portable Codex skills, rules, and durable memory across multiple computers. It deliberately excludes Codex runtime state, authentication, secrets, caches, sessions, and SQLite databases.

**Latest release [v1.2.0](https://github.com/wangyouan/codex-personal-kit/releases/tag/v1.2.0)** · [Release notes](docs/release-v1.2.0.md) · [Upgrades and rollback](docs/releases.md) · [Skill guide](docs/skill-routing.md)

The `main` branch includes [grant tools and editable diagrams](skills/econ-fin-grants/references/sources.md) and [Codex-led research checks](skills/research-orchestrator/SKILL.md). Codex applies [local routing preferences](skills/research-orchestrator/references/routing.md#本机偏好) to eligible tasks, uses strong models for reviews and verifies the results locally. Usage checks are optional diagnostics. See [data scope and model selection](skills/research-orchestrator/references/routing.md) and [reversible upgrades](docs/releases.md).

[Theory work](skills/theoretical-economics-orchestrator/SKILL.md) defaults to L2. It connects economic assumptions and counterexamples to testable predictions. [Lean verification](skills/formal-econ-lean/SKILL.md) is optional.

On `main`, local snapshot names match the release names. Use `v1.2.0` for the official release and `v1.2.0-rc3` for the earlier candidate. If you saved snapshots with the original v1.2.0 scripts, [migrate the old names](docs/releases.md#迁移旧快照名) before switching.

In the [v1.2.1-rc10 local trial](docs/releases.md#研究项目的默认分工), Codex considers [AMD OpenCode](skills/research-orchestrator/references/amd-opencode.md) when splitting work in every research project, including local ones. It can delegate self-contained tasks such as cross-file debugging, Python refactoring and offline tests without waiting for a server request. Routine writing keeps its usual routes. No connection is needed to make this decision.

For reviewed public or synthetic briefs that need no remote tools, Codex prioritizes [direct SCNet access from Windows](skills/research-orchestrator/references/scnet-direct.md) under verified free-only protection. Use SCNet-Max for bounded code, test cases and structured extraction, and GLM-5.3-Flash only for low-risk text sorting or classification. Each model needs its own local budget and verified probe. A validated receipt releases unused reservations on Windows. A failed ordinary request keeps its full reservation frozen. Unrelated work can continue on the same model unless a safety stop applies. See [incident handling](rules/scnet-incidents.md). These requests never retry or switch to paid use.

For independent records, [resume a local SCNet batch by stable ID](skills/research-orchestrator/references/scnet-batch.md). The driver checkpoints each start before dispatch. Resume skips successful, failed and unresolved records and selects only IDs that have never started.

Only reviewed public or synthetic inputs qualify. For AMD use existing SSH access with strict host key checks. Use `amd_oc.py` for short briefs via XMU and `amd_workspace.py` for diagnostics or proposed patches on copies of selected UTF-8 files. Review patches locally before applying them. Codex may select SCNet-Max for small, testable tasks during a [verified free-only grant](skills/research-orchestrator/references/amd-opencode.md#免费额度保护). It supplies the model ID and `--scnet-free-only` together. Failure stops the task without switching to a paid route. Omitting the model still selects XMU `mm-m4`.

The trial preserves rc2's provider order and `routine` permissions for ordinary work, including the author's own unpublished research. Only services on the [local allowlist](skills/research-orchestrator/references/routing.md#本机偏好) can receive those briefs. Highly sensitive data stays local. For independent review, pass the actual prior provider IDs to `delegate.py --independent-of` to exclude both their platforms and their model families, including fallback routes. SCNet-Max has no verified model family for this check.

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
