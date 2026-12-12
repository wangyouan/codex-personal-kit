---
name: build-conference-latex-slides
description: Create, revise or review academic conference talks in LaTeX/Beamer, including evidence, citations, PDF layout and slide-aligned speech drafts. Use for Beamer presentations and requested Overleaf deck updates.
---

# Build Conference LaTeX Slides

Build an academic talk as a cumulative argument, not a compressed paper or a sequence of tables. Preserve the research record while making the question, answer, design limits, and contribution easy to follow aloud.

## Load the right context

1. Identify the requested deliverable and read the project instructions. An audit yields findings. A speech request uses the existing slides. Neither authorizes editing the deck.
2. Follow the user's choice of source and version. For a local edit, locate the active LaTeX file and figures using the project records. Check ambiguous versions before editing. An Overleaf link alone grants no write permission.
3. Confirm the local work directory and any archive destination from the project instructions. Keep builds, logs and QA images local. If the work directory is unclear, resolve it before generating files. Never use OneDrive for scratch work.
4. Read [references/tradewar-project.md](references/tradewar-project.md) when the workspace is the TradeWar project.
5. Read [references/content-and-citation-rules.md](references/content-and-citation-rules.md) for every full-deck creation or substantive story revision.
6. Also use the available presentation, field-specific academic-writing, PDF, browser, and notes skills when their trigger conditions apply.

## Establish the communication job

State internally:

> By the end, the academic audience should understand the answer and its limits because the deck connects the research question, design, evidence, and interpretation in a cumulative sequence.

Infer the requested talk length, audience, venue, and current empirical status. Do not impose an arbitrary slide limit. Let the argument and speaking time determine the number of main slides; move verification material to the appendix.

## Build or revise the story

Use this default sequence unless the paper requires another order:

1. Minimal title page.
2. Motivating fact, event, or news item.
3. Research question and interpretation of the empirical break.
4. Results preview with magnitudes and the decisive caveat.
5. Conceptual tension or competing forces.
6. Empirical roadmap or boundary tests.
7. Sample scale and identifying-event count.
8. Treatment, outcome, and measurement risks.
9. Estimating equation and identifying interpretation.
10. Main evidence with claim-led titles.
11. Completed checks and material open validation.
12. Explicit identification boundaries.
13. Substantive conclusion that resolves the opening.

Give each slide one narrative job. Prefer titles that state the finding. Do not end on a generic “Thank you” slide.

## Preserve research integrity

- Preserve numbers, signs, significance levels, equations, labels, samples, citations, and data sources unless the user authorizes a substantive change.
- Match causal language to the design. Distinguish a broad event-time break from a clean treatment coefficient.
- Separate descriptive heterogeneity, boundary conditions, and mechanism tests.
- Put sparse treated-event counts and outcome-classification risks in the main talk when they materially govern inference.
- Mark planned analyses as open. Never present an unrun check or proposed recoding as completed.

## Apply the citation policy

- Keep a full visible source for externally sourced news, quotations, images, and non-author-generated charts.
- Integrate literature citations into the sentence or construct they support. Use one or two anchor references per visible idea.
- Do not add page-bottom inventories labeled “Related work,” “Evidence,” “Construction references,” “Foundations,” or similar.
- Keep the full source trail in `\note{[Sources] ...}` and appendix reference slides.
- Keep data and method sources adjacent to the relevant construction when that improves comprehension.

Run the bundled audit after editing. Here `$skillRoot` is this skill’s directory, `$texFile` is the selected source and `CODEX_PYTHON` points to the project interpreter (Anaconda `codex` on this Windows setup).

```powershell
& $env:CODEX_PYTHON -B -X utf8 (Join-Path $skillRoot 'scripts/audit_beamer.py') $texFile
```

Use `--json` for machine-readable output and `--strict` when warnings should fail validation.

## Edit safely

- Use `apply_patch` for source edits.
- Preserve the existing theme, macros, figure paths, navigation targets, and appendix frame-number behavior unless the user requests a redesign.
- Keep the title page minimal: title, authors, affiliation, conference, place, and date. Omit session title, room, and time unless explicitly requested.
- Shorten text before reducing font size.
- Keep speaker notes audience-invisible and use them for sources, delivery cues, and caveats.
- Do not create or maintain a PowerPoint version unless explicitly requested.

## Compile and inspect

1. Compile only the canonical source state.
2. Require zero LaTeX errors. Resolve warnings that indicate overflow, missing references, missing assets, or broken links.
3. Confirm page count and main/appendix split without forcing a predetermined count.
4. Render the compiled PDF to PNG.
5. Inspect every changed slide individually at full size; use a montage only for deck-level flow.
6. Check title wrapping, citation wrapping, clipping, overlap, table legibility, chart labels, footers, and page numbering.
7. Recompile and re-inspect after every layout-affecting correction.
8. Limit cleanup to disposable files created by this run. Preserve source PDFs, earlier builds and requested deliverables.

## Optional delivery and synchronization

- A local revision ends with the requested local outputs. Packaging a ZIP, uploading to Overleaf, archiving to OneDrive and updating records are separate actions. Perform only those covered by the user's instructions.
- For an authorized Overleaf update, check the exact project, file and current remote revision first. Preserve other collaborators' edits. Use an available connector or browser, then verify the saved source and compile log. If access fails or versions diverge, preserve both versions and report what remains unsynchronized.
- Build a requested upload ZIP from the selected source and required assets, then verify its contents. Archive only approved results and essential handoff files.
- Update a Joplin note or a memory file only on explicit request for that destination. Verify each requested update independently.
- If a speech draft is requested, align it slide by slide with the final main-deck order, include delivery cues and Q&A, and store it where project instructions require.

## Completion gate

For a deck revision, report the source version, compilation result, visual checks and any unresolved issues. Preserve claims, numbers and citations unless changes were authorized. For an audit, distinguish source inspection from checks on a rendered PDF. For requested deliveries, distinguish prepared, uploaded and verified outputs. Never claim a remote update from a local build.
