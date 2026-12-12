---
name: format-econ-fin-tables
description: Create, reformat, convert, and audit publication-ready tables for economics, finance, accounting, and Chinese economics/management manuscripts. Use for regression tables, descriptive statistics, correlation matrices, variable definitions, balance or difference tests, and robustness, heterogeneity, or subsample tables; for pasted results, CSV/XLSX, Stata/R exports, or existing .tex, .docx, and .xlsx tables; and when the requested output is LaTeX, editable Word, or Excel. Enforce journal-style three-line tables, inference disclosure, numeric consistency, and safe multipage layout without changing empirical results.
---

# Format Econ-Fin Tables

Produce publication-facing tables without changing the underlying evidence. Treat this skill as the formatting and consistency layer after estimation; do not run regressions here.

This is a shared Agent Skill for Claude Code and Codex at the instruction, canonical-specification, LaTeX, and Word layers. Codex may additionally use `agents/openai.yaml` and the bundled Excel adapter; other clients may ignore or replace those Codex-specific surfaces.

## Non-negotiable rules

1. Preserve every supplied coefficient, statistic, sign, star, sample size, model label, and variable meaning. Never infer a missing result.
2. Ask before proceeding when the statistic under coefficients, clustering level, significance convention, dependent variable, or column mapping is materially ambiguous.
3. Apply style precedence in this order: explicit journal/template, current project style, then the bundled default standard.
4. Default to a three-line table with no vertical rules or cell grid. Use a different rule only when an explicit journal template requires it.
5. Keep each coefficient with its standard error, t-statistic, or z-statistic. Never split the pair across pages.
6. Do not overwrite an input file. Write a new, clearly named output unless the user explicitly authorizes replacement.
7. Generate only the requested format. If no format is named, infer the working format from the manuscript and state the assumption.
8. Keep real manuscripts and confidential results out of this skill repository. Use synthetic examples only.

## Route the task

For an audit of an existing table, compare it with the supplied evidence and report discrepancies or unverified items. Stop there unless the user asked for corrections or new artifacts. For generation or conversion use the steps below.

1. Identify one of the six supported table types. Read [table-types.md](references/table-types.md).
2. Read [table-standard.md](references/table-standard.md) for the shared publication rules.
3. If a project or journal template exists, inspect it before formatting. Read [house-style.md](references/house-style.md) when matching the author's recurring style.
4. Normalize the content to the canonical structure in [table-spec.md](references/table-spec.md). Use `scripts/validate_spec.py` before generation.
5. For regression or robustness tables, read [research-integrity.md](references/research-integrity.md) and retain sample-audit information when it is available.
6. Read only the requested format section in [formats.md](references/formats.md), then generate and verify the artifact.

Before formatting, write a short column plan: what comparison the table is
meant to make, the outcome and sample in each column, what changes between
models, and the inference convention. If the source is only a pasted result
extract or an existing image/PDF, structural formatting can proceed, but do
not claim that the numerical results were independently recomputed.

## Accept inputs

- Parse pasted model output, CSV/XLSX, Stata `esttab`/`outreg2`, R `modelsummary`/`fixest`, or an existing table.
- Retain original precision unless the user or journal specifies a new display precision.
- Convert raw factor-variable names into publication labels only when the mapping is unambiguous; retain the raw name in a warning otherwise.
- Separate table content from presentation by building a JSON table specification. Use `assets/examples/` as synthetic patterns, never as empirical defaults.
- When converting among formats, reuse one normalized specification so that all outputs share the same values and notes.

### Long-format CSV import

For a pandas-readable long export, use the Anaconda `codex` environment and
convert it into the same canonical specification used by every builder:

```powershell
conda run -n codex python scripts/import_long_results.py results.csv --output table.json --profile english-paper --table-type regression --cluster firm
```

The importer recognizes common English and Chinese aliases for outcome,
specification, coefficient, standard error/t/z, p-value, stars, observations,
unit counts, controls, fixed effects, estimator, and clustering. Add
`--term-column` when the CSV contains multiple coefficient variables; without
it, the focal variable is named `Treatment`. It rejects duplicate
specification/outcome/term cells rather than silently selecting one row.

Choose one output profile unless a journal or project template overrides it:
`chinese-journal` (four decimals), `english-paper` (three decimals), or
`compact-report` (internal review). The importer preserves sample-audit fields
and records sign changes, sample-size changes, and design-metadata changes as
review flags; these flags require human review before publication.

## Generate outputs

### Python and StatsPAI results

When results come from Python or `StatsPAI`, treat the estimator object as a source of values and metadata, not as proof of cross-language correctness. Preserve the package version, estimator name, sample information, clustering, fixed effects, and any available validation or parity status in the normalized table specification. Prefer the result object's tidy/summary data as input to the same canonical specification used for Stata and R exports; do not create a second table format just because the backend is Python.

For `StatsPAI` results, inspect `validation_status` or parity metadata when available. Report certified or validated status separately from an API-stable result, and flag unverified parity for human review. Tables may be exported to Word, Excel, and LaTeX from the same normalized specification, but the publication table must still pass the local numeric, inference, and layout audits.

### LaTeX

Run `scripts/build_table.py SPEC --format latex --output OUTPUT.tex`. Use `booktabs`; use `longtable` for multipage tables; do not use vertical rules or whole-table scaling. Include required packages and keep coefficient/statistic pairs together.

### Word

Run `scripts/build_table.py SPEC --format word --output OUTPUT.docx`. Produce a native editable table with fixed geometry. For long tables, create deterministic page-sized segments with `Table X (continued)` or `表X（续）`, repeated headers, and notes on the final segment only.

Render every final DOCX using the installed document-rendering workflow. Inspect every page for clipped text, unwanted gridlines, broken pairs, missing repeated headers, and bad page breaks.

### Excel

Use `scripts/build_xlsx.mjs` through the Codex spreadsheet artifact-tool runtime. Copy the builder into a writable temporary directory that has a `node_modules` junction to the bundled dependency path; do not vendor dependencies into this skill.

- `publication` mode: hide gridlines; use title, panel headers, three-line borders, typed numbers, and notes.
- `working-shell` mode: add `PURPOSE` and `EXPECTED RESULT` rows and highlight editable placeholders while retaining publication-table structure.

Inspect key ranges, scan formula errors, render every sheet, and export the final workbook only after the visual pass.

## Audit before delivery

For a generated specification run `scripts/audit_spec.py SPEC` and resolve generation errors. After generating LaTeX or Word, run `scripts/audit_output.py OUTPUT`. An audit-only request does not require a rebuild. Review warnings in context.

Check that:

- table title, model numbers, dependent variables, panels, and row labels are present;
- the statistic type and clustering level are disclosed for regression tables;
- stars and the significance note agree;
- numeric precision is consistent within a semantic row;
- observations are counts, not decimal strings;
- fixed effects, controls, clustering, and fit statistics use stable labels;
- long variable names are widened, abbreviated with a definition, or wrapped at word boundaries rather than split mid-token;
- multipage outputs repeat headers and show a continuation label;
- notes appear only once, after the final table segment.
- for a between-group claim, show the supplied interaction or equality test. If absent, flag the evidence gap and limit the comparison to group-specific results.
- event-study tables identify the omitted/reference period and never display it as an estimated zero.

## Boundaries and collaboration

- Only when estimation or reproduction is requested, use `econ-fin-empirical` or the specified software workflow first. Do not change software, refit or add tests to fill a missing cell.
- Use `econ-fin-writing` to revise prose that discusses a table; do not let prose editing change table values.
- Use the platform document and spreadsheet skills for native file creation and visual verification.
- Keep the core instructions, JSON schema, and LaTeX/Word paths platform-neutral. Isolate Codex-specific UI metadata under `agents/` and the Codex Excel adapter in `scripts/build_xlsx.mjs`.
