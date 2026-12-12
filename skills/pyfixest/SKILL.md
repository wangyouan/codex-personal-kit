---
name: pyfixest
description: "Python econometrics using PyFixest for panel FE, OLS, IV, PPML and supported DiD designs. Use when PyFixest is requested or appropriate in a Python project, including reproduction in that package. General Python processing, RDD and open tool selection belong to econ-fin-empirical."
license: MIT
metadata:
  upstream: "https://github.com/Barrios88/barrios-skills"
  upstream_ref: "d50afc62f4c67535a1949d029dfa0462feb906fd"
  tested_pyfixest: "0.70.1"
---

# PyFixest

A maintained adaptation of [Barrios PyFixest](https://github.com/Barrios88/barrios-skills/tree/d50afc62f4c67535a1949d029dfa0462feb906fd/skills/econometrics/pyfixest). This kit replaces generic clustering defaults and collection-relative links with design-specific inference and installed companion skills. Consult [official PyFixest documentation](https://pyfixest.org/) for version-sensitive APIs.

## Establish the specification

Identify outcome/scale, endogenous regressor or treatment, controls and their timing, FE, target estimand, weights, assignment/dependence level and sample. Verify keys, missingness and actual identifying variation. Use the project's existing specification when reproducing results; explain changes before making them.

State `vcov` explicitly. Firm-year data exposed to a region policy may require region clustering. Cluster choice follows assignment and residual correlation rather than the observation-unit name. Record cluster counts and address few-cluster inference when necessary. FE do not substitute for clustered covariance or prove causal identification.

## Core calls

These examples target the pinned PyFixest 0.70.1 release. Check the installed version before selecting the formula syntax. For an existing 0.60.0 environment the equivalent IV formula is `y ~ x | id + time | endog ~ z`. Keep the project specification and its original environment for replication.

```python
import pyfixest as pf

ols = pf.feols("y ~ treatment + x | id + time", data=df,
               vcov={"CRV1": "assignment_cluster"})
iv = pf.feols("y ~ x + [endog ~ z] | id + time", data=df,
              vcov={"CRV1": "assignment_cluster"})
ppml = pf.fepois("nonnegative_y ~ treatment + x | id + time", data=df,
                 vcov={"CRV1": "assignment_cluster"})
results = ols.tidy()
```

Names are illustrative. Inspect dropped rows, collinearity, singleton/perfect-fit removals, IV first-stage diagnostics and PPML convergence. Retain source row identifiers before estimation. Endogenous variables belong in the IV formula part; included exogenous controls also enter the first stage. Check the installed version's IV support for multiple endogenous variables.

For 0.70.1, use bracketed IV blocks as above and `f1:f2` for interacted fixed
effects. The old IV pipe syntax and `f1^f2` are deprecated. The default
demeaner is now `within` LSMR; do not assume identical numerical behavior
for every model. Prefer public methods such as `coef()`, `se()` and `tidy()`
or documented result components over private attributes. `fixef()` now
returns a DataFrame. Preserve old environments for exact replication; see
the [official migration notes](https://pyfixest.org/changelog.html).

## DiD

Choose among supported `did2s`, saturated/Sun-Abraham or local-projection interfaces using the [PyFixest DiD documentation](https://pyfixest.org/tutorials/difference-in-differences.html) and the installed version. Check cohort coding, control group, anticipation and reversals. Do not interpret a pooled staggered TWFE coefficient as the target ATT by default. Record aggregation, cohort support and pointwise versus simultaneous intervals.

For identification, estimands and cross-software choices use the [shared method index](../econ-fin-empirical/SKILL.md#计量方法) when available. Use the matching Python API only if it implements that target. An R formula or cohort code may carry a different meaning in Python. Financial abnormal-return studies require a separate design.

## Traceable output

Save the model, exact options/formula, estimation row keys, warnings and versions with a model ID. Read coefficients, SEs, p-values and intervals from the same model/covariance; derive stars from unrounded p-values. Distinguish within/overall R-squared and sample changes. Match small-sample corrections and singleton treatment before declaring agreement with Stata/R.

Use `format-econ-fin-tables` for final tables and `econ-fin-writing` for authorized manuscript work. For IV, report the actual first-stage and weak-identification diagnostics without treating F > 10 as a universal validity test.

## Portable runtime

Honor the project's interpreter for replication. For new work prefer an explicit `CODEX_PYFIXEST_PYTHON` or the isolated PyFixest runtime. On Windows the example below selects the local runtime when no project interpreter is mandated. Check the reported version before using the examples.

Keep WRDS 3.5.0 (pandas below 2.3) separate from PyFixest 0.70.1 (pandas 2.3.3 or newer). The Anaconda `codex` environment can run the legacy 0.60.0 checks. Use its Python to create a separate virtual environment for the current version when needed. Never upgrade an existing replication environment implicitly.

Python 3.11+ is required. The tested direct dependency is in `scripts/requirements-pyfixest.txt`; `scripts/requirements-lock.txt` records the Windows/Python 3.12 environment validated on 2026-12-12. Use the direct requirement and retest when a different platform cannot satisfy the lock. No Python runtime or binary is synced as part of the skill.

```powershell
# $skillRoot is this skill's directory.
$pythonExe = $env:CODEX_PYFIXEST_PYTHON
if (!$pythonExe) {
    $runtime = Join-Path $HOME '.codex/runtimes/pyfixest-py/Scripts/python.exe'
    $pythonExe = (Test-Path -LiteralPath $runtime -PathType Leaf) ? $runtime : $env:CODEX_PYTHON
}
if (!$pythonExe -or !(Test-Path -LiteralPath $pythonExe -PathType Leaf)) {
    throw 'Select a valid Python interpreter for PyFixest.'
}
& $pythonExe -B -X utf8 (Join-Path $skillRoot 'scripts/smoke_test.py')
if ($LASTEXITCODE) { throw 'PyFixest checks failed.' }
```

The script prints its version and IV specification, using the legacy formula only for 0.60.0. It uses synthetic data and independently checks FE coefficients, clustered covariance, IV coefficients and a known DiD effect. Passing it validates the installed API, not a real study's assumptions. See [Provenance](references/provenance.md) for the adaptation and test scope.
