---
name: stata-regression-workflow
description: "Stata implementation, .do files, batch execution, log diagnosis, data and sample audits, and exact Stata replication. Includes fereg/feppml and legacy specifications. For tool-neutral empirical work or cross-software comparison use econ-fin-empirical."
---

# Stata Regression Workflow

Use for the Stata part of the task. For a method or cross-software decision consult [shared econometrics](../econ-fin-empirical/SKILL.md) when available. Inspecting a log, explaining a specification or proposing a fix does not request execution. For reproduction in another language, treat the Stata source and log as the benchmark and use the target implementation.

For [panel FE and PPML](../econ-fin-empirical/references/panel.md), [DiD](../econ-fin-empirical/references/did.md), [IV](../econ-fin-empirical/references/iv.md) and [RDD](../econ-fin-empirical/references/rdd.md), use the matching method page for identification and command choices. Confirm local options with `which` and installed help. A focused log check only needs the relevant local evidence.

## Core Workflow

1. Locate the project root and identify the active regression file, data file, output directory, and expected result format.
   For raw-data preparation, merges, variable construction, or unexplained sample changes, read [Data construction and sample audit](references/data-construction-audit.md).
2. Determine whether the task should run Stata directly, reproduce Stata results in R/Python, or only inspect existing logs/results.
3. If running Stata, use batch mode in the local directory required by the project. Use a dated local run directory when relative paths permit it.
4. After running, inspect the `.log` before trusting output files.
5. Summarize sample restrictions, fixed effects, clustering, key coefficients, and any failed models.
6. If creating `.xlsx` reports, use the spreadsheet skill/artifact-tool workflow and keep generated inspection files out of final outputs.

## Default High-Dimensional Fixed-Effect Commands

- For new routine Stata specifications, prefer Schmieder's `fereg` for supported linear OLS/WLS with absorbed effects and `feppml` for supported PPML with a nonnegative outcome. Select the model and clustering from the research design first.
- For an exact replication, preserve the original command, version and options. Keep `reghdfe` and `ppmlhdfe` as comparison and fallback commands; preserve dedicated estimators for IV, modern DiD, and other designs outside these two model classes.
- For a new environment, verify the loaded paths with `which` and check the native plugin using `fereg, selftest` in a fresh session. The tested Stata/MP 18 stack uses fereg/feppml 0.6.8. Retain the original versions for replication.
- Read [Schmieder fereg and feppml](references/fereg-feppml.md) for the pinned installation, local benchmark, and checks before changing the estimator implementation in a project.

## Execute Stata on Windows

The canonical batch runner is [scripts/run_stata.ps1](scripts/run_stata.ps1). It discovers Stata from the supplied executable, STATA_EXE or common installations, starts it hidden, waits and checks the batch log. Invoke with `-DoFile <absolute-path>` and optionally `-StataExe <absolute-path>`. The default working directory is the caller's current directory. Set `-WorkingDirectory` to the existing local directory that the do-file expects for relative paths. For older projects that run beside the do-file, pass its parent directory explicitly. Preserve raw data. Do not open a manual log with the same basename as the batch log. Inspect warnings and output completeness even when the runner exits successfully.

The batch log is `<working directory>/<driver basename>.log`. When a driver already emits a unique completion line, pass `-SuccessMarker` to require that exact output line. Omit it for an unchanged script without a marker.

```powershell
& (Join-Path $skillRoot 'scripts/run_stata.ps1') -DoFile $driverPath -WorkingDirectory $localRunDir -SuccessMarker 'RUN_COMPLETE'
```

### Safe Windows batch invocation

- Use `/e do`, not `/b do`, for unattended work. `/e` exits without the batch-completion dialog. Use an explicit working directory, a unique driver basename for each run, and pass only a quoted absolute driver `.do` path through the Windows command line.
- For parameterized jobs, put the target `do` call in that driver. Quote comma-separated lists as one positional argument, and prefer explicit defaults or a sentinel defined by the callee for intermediate slots; extra spaces do not preserve a slot.
- Before launching a long job, use a small argument-only probe to verify the target receives the expected `args` values in the right order. For example, a call can use `capture noisily do "D:/project/analysis.do" "income,cost" "RAW W01 W05" "C0 C3" "asset_repair"`.
- Capture `local rc = _rc` immediately after the call, before any other command; fail the driver on nonzero status with ``if `rc' exit `rc'``. Emit a unique success marker only after checking expected artifacts and record counts.
- Verify a fresh batch log in the specified working directory, the final success marker, and the expected outputs. A zero process exit code, a stale log, or old output files are not proof of success.

For execution-only requests, run the existing do-file and inspect its log; do not redesign its model. For estimation or data-construction requests, use the methodological sections below. `$stata-runner` and its old script path remain compatibility aliases; maintain execution logic here only.

## Log Inspection Checklist

Inspect this invocation's batch log and any separate log explicitly written by the do-file. Check for

- `r(` Stata return-code errors
- `command ... is unrecognized`
- `file ... not found`
- `variable ... not found`
- `no observations`
- `last estimates not found`
- `conformability error`
- `type mismatch`
- `option ... not allowed`
- missing user-written commands such as `fereg`, `feppml`, `reghdfe`, `ppmlhdfe`, `ivreghdfe`, `esttab`, `outreg2`, `winsor2`, `astile`

If a package is missing, report it and install from its approved source only when the task authorizes installation. For `fereg`/`feppml`, use the author's versioned catalog in the linked reference.

## Methodological Guardrails

Apply these checks before trusting generated Stata code or regression output:

- Stata numeric missing values sort above every finite number. Guard comparisons and sample restrictions with `!missing(...)` when missingness could otherwise be treated as a large value.
- Use factor-variable notation deliberately: `i.` for categorical variables and `c.` for continuous variables. For interactions, distinguish `##` (main effects plus interaction) from `#` (interaction term only).
- After every `merge`, inspect `_merge`, verify the expected match pattern, and only then drop the diagnostic variable.
- Use `bysort` unless the data have been explicitly sorted before a `by` prefix. Create stable IDs before any `preserve`/`restore` block that sorts or subsets data.
- Preserve estimation results before running commands that overwrite `e()`. Check `_rc` after `capture`; a suppressed error is still a failed step.
- Do not treat `fweight`, `aweight`, `pweight`, and `iweight` as interchangeable. Record the weighting rationale in the analysis notes.
- For event studies and staggered treatment timing, state the omitted period, treatment cohort definition, pre-trend test, and estimator-specific identifying assumptions. Do not present a two-way fixed-effects coefficient as automatically causal.

## Result Reporting

When reporting regression output, include:

- sample window and exclusions
- dependent variable and main variable
- controls, fixed effects, and clustering
- coefficient, t-stat, significance, observations, and R-squared if available
- whether the result came from Stata, R/fixest reproduction, or Python reproduction
- where output files were saved

For interaction terms, display publication-facing names such as `Female_ratio x low_group`, not raw Stata factor-variable names unless debugging.

## R/fixest Reproduction

For an explicit R reproduction or an open-tool task where R preserves the agreed design, use R/fixest for supported linear FE models. If the user requires Stata or an exact rerun, report any execution obstacle and check available logs. Do not switch solely because Stata is slow. Match the following items.

- sample restrictions
- scaling of dependent variables and regressors
- fixed effects
- clustering level
- interaction construction
- IV first and second stage definitions

Report any expected differences from Stata commands, especially if Stata used specialized estimators or finite-sample corrections.

See [shared reconciliation](../econ-fin-empirical/references/reconciliation.md) when available. Match the estimand before comparing software. For R implementations use `r-econometrics`. For supported Python estimation use `pyfixest`. Keep estimates of different targets separate.

## Python Panel Reproduction

Use the required project interpreter for a Python replication. For new work, distinguish general Anaconda `codex` data preparation from the isolated PyFixest runtime. Make the panel structure explicit before estimation.

- Validate entity and time identifiers, duplicate entity-time rows, missingness, and balanced versus unbalanced coverage.
- Set a clear entity-time index for `linearmodels`, and specify entity effects, time effects, and clustering explicitly rather than relying on defaults.
- Match Stata's sample restrictions, variable scaling, fixed effects, interaction construction, and clustering level before comparing coefficients.
- Treat Python output as a reproduction only after reconciling observations, absorbed effects, standard errors, and any estimator-specific finite-sample correction.

## Project-Specific References

If a project has its own path conventions, sample restrictions, report naming, or current result workflow, keep those notes in `references/` and read the relevant file before editing or running regressions.

