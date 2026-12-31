# Codex Skills Inventory

This repository is the editable source of truth for portable Codex skills, rules, and global memory. Joplin migration notes are read-only mirrors of this document.

## Daily Workflow

On a new computer, clone this repository, run `scripts/install.ps1 -DryRun` in PowerShell 7, review the proposed file changes, and then run `scripts/install.ps1 -Apply`. On an existing computer, check local changes before updating the checkout. External previews are offline and list the intended upstream refs.

To capture intentional local changes, review the file list from `scripts/backup-from-codex.ps1 -DryRun`. Run it again with `-Apply` only after resolving conflicts, then inspect `git status` and `git diff`. Use `-SkillName` in either direction to limit the run to named skills and skip rules and memories. See the [sync and recovery instructions](../README.md#capture-local-changes). The scripts never commit or push automatically.

## Research entry points

Use `--scope routine` for ordinary work, including the author's own unpublished drafts. It filters the role order through a [device-specific allowlist](../skills/research-orchestrator/references/routing.md#本机偏好). Without this file only local Ollama is eligible for routine tasks. Keep highly sensitive material local and honor narrower restrictions. For [independent review](../skills/research-orchestrator/references/routing.md#交叉审核), pass the actual earlier provider IDs to `--independent-of` to exclude every prior platform and model family from all candidates.

Delegation uses [role-specific output budgets](../skills/research-orchestrator/references/routing.md#输出预算). For a demanding task outside the review and theory roles use `--long` to preserve its role while allowing more time and a larger campus output request.

The current manifest has 27 managed skills, 17 external references and 10 archived entries. Use [research-orchestrator](../skills/research-orchestrator/SKILL.md) for Codex-led delegation and evidence checks. Apply current machine preferences, disabled providers and material permissions before considering any [direct delegation defaults](../skills/research-orchestrator/references/routing.md). Flash models are excluded from review. The external `multi-agent-patterns` reference covers system design.

For short reviewed public or synthetic briefs, prefer [OpenCode MCP](../skills/research-orchestrator/references/opencode-mcp.md) on an authorized workstation. The skill alone grants no access. The separate [local CLI](../skills/research-orchestrator/references/local-opencode.md) supports ten XMU routes including Kimi K3.1 Pro, Doubao Seed 2.1 Pro and Qwen 3.8 Max, plus two grant-only OpenAI and two free-only SCNet routes. New XMU routes are scoped to this launcher. They do not expand ordinary draft permissions or direct fallback chains. For independent review exclude both prior platforms and prior model families, including shared upstreams across devices.

In every research project, `research-orchestrator` considers [AMD OpenCode](../skills/research-orchestrator/references/amd-opencode.md) for independently testable work such as cross-file diagnostics, function implementation and offline Python tests. Codex chooses eligible subtasks even when the project is local and the user has not mentioned AMD. The decision is local. Both commands require existing SSH access with strict host key checks and reviewed public or synthetic inputs. The `routine` allowlist and standard delegate.py priorities stay unchanged.

For one-step public or synthetic work on Windows, [scnet_direct.py](../skills/research-orchestrator/references/scnet-direct.md) uses separate, verified free-only budgets for SCNet-Max (bounded code, tests, extraction) and GLM-5.3-Flash (low-risk classification and text organization). It never forwards routine drafts or retries a failed request. Windows releases only verified unused reservations. Unconfirmed calls keep their full reservation without blocking unrelated work. Safety stops still take precedence. See [incident handling](../rules/scnet-incidents.md). Keep the machine budgets separate when the same account is in use on AMD. Keep the Windows credentials and budgets local.

For independent public or synthetic records, [scnet_batch.py](../skills/research-orchestrator/references/scnet-batch.md) uses the same Windows controller and a local progress log. Resume selects only IDs that have never started. It preserves failed and unresolved records for review.

On the authorized Windows workstation, proactively select [grant-only GPT](../skills/research-orchestrator/references/openai-api.md) for demanding public or synthetic work. For single briefs use `--provider openai-auto --grant-only` with a task. The launcher selects Astra for theory, identification, numerical checks and difficult code or Terra for complex evidence, extraction and ambiguous classification. Independent, nonurgent complex records can use native Batch. Routine extraction and low-risk classification keep their existing paths. No balance checks, paid fallback or resubmission. OpenAI API and Codex share both platform and family for independent review.

The AMD commands are separate.

- `amd_oc.py` sends short briefs through XMU only. For subsequent independent review, use the returned `provider` to exclude the actual platform and model family.
- `amd_workspace.py` runs `diagnose` or `agent` on copies of individually selected UTF-8 files. It returns findings and a proposed patch for local review. Codex may choose SCNet-Max for bounded implementation and testing when free-only protection and the grant are valid. Codex supplies the exact model and `--scnet-free-only`. Failures stop the request without paid use or fallback. Its model family is unverified for independent review. Omitting the model still selects XMU `mm-m4`.

The [grant modules](../skills/econ-fin-grants/references/sources.md) cover budgets, application codes, language review, roadmaps and mechanism diagrams. Follow the [figure checks](../skills/econ-fin-grants/references/figures.md) for editable sources, export verification and vector PDFs. See [local version switching](releases.md) before replacing an existing installation.

Start with [个人技能分工与试用](skill-routing.md) for all managed, external and paused entries. For an empirical task with open software choice, use [econ-fin-empirical](../skills/econ-fin-empirical/SKILL.md). Its shared method pages cover panel inference, DiD, IV, RDD and extensions. Stata, R and Python implementations remain directly available. See [synthetic checks](empirical-checks.md).

See [经济金融研究技能使用指南](research-skills.md) for the full workflow map, example requests, installation status and upstream sources. Use `econ-fin-research-design` to compare research ideas or check evidence once for both workflows. Use `econ-fin-writing` for papers and author responses, `econ-fin-grants` for Chinese grant proposals and applicant self-review, and `academic-paper-reviewer` for independent manuscript reports. Chinese papers and domestic proposals emphasize policy and institutional trade-offs. English papers lead with the change in theoretical understanding. All preserve the same evidence limits.

## Consolidated Entry Points (2026-11-26)

- Use `stata-regression-workflow` for Stata estimation and execution. `stata-runner` is an explicit-only compatibility alias; its old script path forwards to the canonical runner.
- Use `systematic-literature-review` in `scope`, `review`, or `alignment` mode. `get-review-theme` and `check-review-alignment` are explicit-only compatibility aliases. Citation backend scripts/config remain at their stable old paths; instructions are maintained in the review references.
- Use `theoretical-economics-orchestrator` for theory work at L2 by default. Use [formal-econ-lean](../skills/formal-econ-lean/SKILL.md) for explicit Lean verification and focused L4 claims. The old unmanaged `pAI-Econ-claude` installation is archived outside the active skills directory on this computer, including its research outputs; those outputs are not part of this repository.
- Compatibility packages remain vendor-managed to preserve old project calls. This is entrypoint consolidation, not removal of the underlying tools.

## Managed Skills

The [manifest](../skills-manifest.toml) defines the managed set. A full install includes writing, grants, research design and empirical analysis. A named install selects only the requested packages. For full cross-skill guidance include `econ-fin-research-design` with `econ-fin-writing` and `econ-fin-grants`. For empirical tasks include `econ-fin-empirical` with the relevant software packages. The new grant workflow does not reactivate archived NSFC packages.

`chinese-email-writing` drafts and revises Chinese emails to students and academic contacts. It keeps the sender’s established form of address, explains research choices in plain language and preserves the agreed scope of the next step. Mailbox access and sending require separate instructions. Use `xmu-mail` for authorized XMU mail operations.

The eight NSFC proposal skills are [paused in the manifest](skill-review-2026-12-12.md). Install and export skip them. Their sources are in [archive](../archive/). This machine’s previous installation is preserved in the [v1.0.0 snapshot](releases.md). Normal installation leaves other machines’ existing copies alone. The affected skills are `nsfc-qc`, `nsfc-ref-alignment`, `nsfc-length-aligner`, `nsfc-abstract`, `nsfc-research-content-writer`, `nsfc-research-foundation-writer`, `nsfc-reviewers`, and `nsfc-justification-writer`.

`auto-mining-did` is an agent-operated workflow for bounded baseline-specification exploration, including industry inclusion, observation start/end windows and outcome definitions. It selects necessary methods for common versus staggered adoption, retains event-study/pretrend evidence and applicable HonestDiD, and runs SA/CS/BJS comparisons when the design or user scope calls for them. Requested component/complement comparisons use compatible source definitions and joint inference. It uses project-specific scripts and established econometric implementations; no standalone regression engine, research dataset or runtime is bundled. Start with `skills/auto-mining-did/assets/trial-brief.md` and verify dependencies on the target computer.

`audio-transcribe-archive` transcribes local recordings with faster-whisper, preserves timestamped transcripts and source hashes, and supports task-authorized archival and proofreading. Each computer needs a compatible Python 3.12 environment, audio dependencies and a local model; GPU use also needs matching CUDA libraries. Use `--check-runtime` for the selected interpreter and device. Run `--check` with the local model before transcription. Pass `--libs` only for explicitly selected external packages. Recordings, transcripts, personal case details, model weights and runtime dependencies are not synchronized with the skill.

Use [amdserver-access](../skills/amdserver-access/SKILL.md) for direct SSH jobs, research-data locations and project runtimes. Verify the host key, hostname, paths and transfer destinations on each machine. Project data permissions still apply. SSH access alone does not authorize sending data to a model. Keep credentials local.

`ugreen-nas-access` records the existing Windows SMB access to `DX4600PRO-DBE3`, including the verified research shares and the distinction between sandbox and actual-user authentication. It directs processing, caches and logs to the project-local workspace and limits OneDrive to the project's archival scope. Each computer needs its own authorized network route and SMB login; share credentials and data are not synchronized.

The repository includes three research skills migrated from the local Claude kit: `academic-paper-reviewer`, `theoretical-economics-orchestrator`, and `zotero-librarian`. The theoretical economics skill retains its upstream MIT license and attribution. The reviewer skill is read-only; the Zotero skill reads the database read-only and generates scripts for the user to run inside Zotero.

`econ-fin-writing` is the active academic economics, finance, and accounting writing skill. The old JF writing guide is archived in `archive/jf-writing-style-guide` and is never installed.

`csmar-proxy-download` is a sanitized favorite migrated from the Workbuddy kit. It preserves the authorized CSMAR browser-download workflow and Excel integrity check, but remains in `archive/csmar-proxy-download` because it depends on third-party services, interactive credentials, and changing page selectors. It is never installed automatically.

`format-econ-fin-tables` creates and audits publication-ready regression, descriptive, correlation, variable-definition, difference-test, and robustness tables in LaTeX, editable Word, and Excel. Its core instructions and canonical specification are shared by Claude Code and Codex; the Codex Excel adapter uses the bundled spreadsheet runtime.

The 2026-09-02 external skill review is recorded in `docs/skill-review-2026-09-02.md`. It selectively incorporated Stata silent-failure checks and Python panel-data safeguards into `skills/stata-regression-workflow`, and added AERS-inspired Python result provenance and empirical prose-audit rules to the table and writing skills. The optional StatsPAI backend was updated to 1.51.0 in Anaconda `codex`. See the [2026-12-12 package checks](package-update-2026-12-12.md).

## External Skills

`humanizer`, `academic-research-suite`, and the 15 Context Engineering skills have immutable upstream references in `skills-manifest.toml`. Check local availability before relying on them. They are not copied from one computer to another.

## Empirical Methods and Barrios Integration

The 2026-10-02 integration is documented in `docs/skill-review-2026-10-02.md`. `r-econometrics` is a newly authored methods package with FE/inference, IV/2SLS, staggered DiD/event-study, and sharp/fuzzy RDD modules, plus implementation routes for synthetic control/SDID, DML and causal forests. It uses established R packages. R 4.6.1 and 27 direct research packages were subsequently installed locally on this computer; core FE/IV/DiD/RDD synthetic tests passed. R itself and package libraries are not synchronized.

`pyfixest` is an audited, maintained adaptation of the Barrios skill, with its MIT notice and immutable upstream provenance. It uses `vendor` mode because inference guidance and companion-skill links were adapted for this kit. Its Python library is installed separately in an isolated local environment. The direct package version is pinned in `scripts/requirements-pyfixest.txt`; the tested Windows/Python 3.12 dependency set is recorded in `scripts/requirements-lock.txt`. Set `CODEX_PYFIXEST_PYTHON` locally or discover the environment under `~/.codex/runtimes/pyfixest-py`; never sync the runtime directory.

`stata-regression-workflow` now includes a data-construction audit: key/cardinality checks, merge diagnostics, missingness, variable units/timing, winsorization provenance and ordered sample flow. `econ-fin-writing` adds method-specific narrative and verified referee comments. `academic-paper-reviewer` uses evidence-anchored empirical comments without changing its existing review modes. The writing skill retains this computer's latest Chinese journal modules.

## Local-Only Setup

R installation and the 27-package research starter set are maintained in
`scripts/install-r.ps1` and `scripts/install-r-research-packages.R`. Setup,
dependency scope and verification are documented in `docs/research-runtime-setup.md`.

`sec-edgar` is an MIT-attributed maintained Barrios adaptation for public SEC
filings and XBRL research. Its separate AGPL-3.0 MCP runtime is local-only;
the manifest declares the dependency and local identity configuration. Startup
and live Apple company/10-K metadata checks passed on 2026-10-02. Restart Codex
after registering the MCP if tools are not yet visible in the current session.

- For Python skills use the project interpreter. On this Windows setup `CODEX_PYTHON` points to Anaconda `codex`. Verify it with `& $env:CODEX_PYTHON -B -X utf8 -c "import sys; print(sys.executable, sys.version)"` or use `conda run -n codex python -B -X utf8`. Keep machine paths out of the shared kit.
- Set `STATA_EXE` locally to select a specific Stata installation. The canonical `stata-regression-workflow` runner accepts `-WorkingDirectory` and an optional `-SuccessMarker`. The `stata-runner` alias forwards both.
- Detect Rscript or set `RSCRIPT_EXE` locally for R methods; keep project `renv` libraries local.
- Run the PyFixest synthetic checks in the selected environment. Existing 0.60.0 installations use the legacy IV formula. Use the separate 0.70.1 environment for new work. Keep pandas 2.2.3 in the WRDS 3.5.0 environment.
- Create the XMU mailbox credential locally with `skills/xmu-mail/scripts/xmu-mail.ps1 save-credential`.
- Keep Joplin token and MCP configuration local. Never commit token files or `.env` files.
- Codex authentication, logs, sessions, caches, SQLite databases, and local memories stay on each computer.

## Joplin Mirror

Set `JOPLIN_TOKEN` locally and run `scripts/update-joplin-mirror.ps1 -NoteId <note-id> -Apply` for each migration note. The script only writes this document's body to the selected note; edit this GitHub document instead of editing the mirror.
