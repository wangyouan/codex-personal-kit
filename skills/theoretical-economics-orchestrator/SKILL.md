---
name: theoretical-economics-orchestrator
description: "Build or check economic models, equilibria, comparative statics, proofs and counterexamples. Default L2 connects model assumptions to testable predictions. Use for focused derivations or full theory projects. For explicit Lean verification use formal-econ-lean."
---

# Theoretical Economics Research Orchestrator

## Choose the scope

- **Focused modeling.** For a model sketch, a derivation or a proof check, use the supplied assumptions and only the relevant prompts below. State any extra assumptions, show the mathematical steps and distinguish a proof from a conjecture or counterexample. Answer in chat unless the user requests a file. Skip workspace setup, unrelated stages and pipeline checkpoints. A missing premise calls for a conditional result or a focused question.
- **Full project.** Start the staged workflow when the user requests a full theory project or an explicit sequence of stages. Respect the requested stopping point. Follow the [resume protocol](#resume-protocol) when asked to continue a saved project. A question about an existing model does not advance its saved state.
- **Adjacent work.** For topic selection and informal mechanism comparisons, use `econ-fin-research-design` when available. For manuscript positioning or prose, use `econ-fin-writing` when available. Neither task alone starts this pipeline or authorizes empirical estimation.

## Choose depth separately from project scope

**Default to L2 for everyday economic and financial modeling**, including the model section of an empirical paper. Apply [the claim audit](references/claim-audit.md) within the requested scope. An explicit question or stopping point takes precedence. A level never authorizes external disclosure, estimation or extra project stages.

| Level | Use | Deliver |
|---|---|---|
| L1 | Intuition or a quick explanation | Mechanism, sign if determined, critical assumption or ambiguity. |
| L2 | Routine research | Primitives and assumptions, solution including corners, comparative statics, an attempted falsification, conditional prediction and its empirical limits. A targeted proof check may stop at the requested claim. |
| L3 | A central or disputed proposition | Freeze its statement, give derivation and independent challenge where available, record unresolved steps and any repair separately. Use Lean selectively. |
| L4 | Formal certification of selected core results | Hand the fixed claim and ledger to `formal-econ-lean`. Return exact declarations, counterexamples, dependencies and remaining scope. If tooling is missing, label the result unverified. |

Use `research-orchestrator` for authorized collaboration only. Follow its local exclusions, authorization and fallback rules. Never infer independent review from a second pass in the same context or a second endpoint of the same model. Codex checks the actual evidence.

The remaining workflow applies to full projects. For focused work, consult the relevant model, proof or evidence guidance without adopting its file and delivery instructions.

## Welcome Message

Optional introduction for a new full project

```
================================================================
  theoretical-economics-orchestrator
  Human-in-the-Loop Theoretical Economics Research Pipeline
================================================================

  Stages 0–10 + Stages 2a + 3b | 8 Quality Gates | 6 Human Checkpoints

  Authors:
    Chen Zhu        (China Agricultural University)
    Xiaolu Wang     (China Agricultural University)
    Weilong Zhang   (University of Cambridge)

  Based on pAI/MSc by Mahmoud Abdelmoneum,
  Pierfrancesco Beneventano, and Tomaso Poggio
  (MIT + Perseus Labs)
  https://dspace.mit.edu/handle/1721.1/165377

  pAI-Econ-claude (MIT License)
================================================================
```

---

## How to Invoke

**First run:**
```
Use `$theoretical-economics-orchestrator` to develop this hypothesis through the full model and manuscript outline.
```

**From a task file:**
```
Use `$theoretical-economics-orchestrator` to start a full project from `path/to/hypothesis.txt`.
```

**Resume after interruption:**
```
Use `$theoretical-economics-orchestrator` to resume `path/to/workspace`.
```

When the research question is missing from the request, conversation and supplied files, ask for it before starting a new project.

---

## Getting Started

For a new full project

1. **Accept the research input** — from the skill argument, a `--task` file, or by asking the user.

2. **Create the workspace** — read the project's instructions and identify its local working directory and any separate archive destination before writing. Use the designated local output path, defaulting to `Exploration/` under the local research project. If that directory is unclear or unavailable, resolve the path before creating files. Keep working files outside the skill installation, personal kit and OneDrive archive.

   a. **Determine the next project number** by checking the selected output path for subdirectories matching `Project_NNN_*`. Take the highest NNN found and add 1. If none exist, start at 001. Zero-pad to 3 digits.

   b. **Derive the model abbreviation**: from the research input, identify the core economic model or mechanism (e.g., `BNE`, `PrincipalAgent`, `MatchingSearch`, `SignalGame`, `RoyModel`). Keep it concise (≤20 chars, no spaces — use CamelCase or hyphens). You will refine this abbreviation after Stage 0 if the intake reveals a more precise model family.

   c. **Create a fresh directory** named `Project_NNN_<ModelAbbrev>/` under the selected output path, e.g. `Exploration/Project_003_RationalInattention/`. Preserve prior runs.

   d. All outputs go inside this workspace directory. Record the full path in `state.json`.

3. **Initialize state.json** — copy from `templates/state.json` and fill in `campaign_id`, `workspace`, `hypothesis`, and `started_at`.

4. **Save the hypothesis** — write the raw user input verbatim to `initial_context/hypothesis.md`.

5. **Begin Stage 0** — proceed immediately without asking further questions (unless the input is completely ambiguous, in which case ask ONE clarifying question).

---

## Workspace Layout

```
Exploration/
└── Project_NNN_<ModelAbbrev>/          ← e.g. Project_003_RationalInattention
    ├── state.json
    ├── initial_context/
    │   └── hypothesis.md                        # Raw user input (verbatim, never modified)
    ├── outputs/
    │   ├── research_intake.md                   # Stage 0
    │   ├── research_puzzle.md                   # Stage 1
    │   ├── literature_positioning.md            # Stage 2
    │   ├── empirical_reality_check.md           # Stage 2a
    │   ├── persona_council.md                   # Stage 3
    │   ├── canonical_model_match.md             # Stage 3b
    │   ├── model_primitives.md                  # Stage 4
    │   ├── assumption_audit.md                  # Stage 5
    │   ├── candidate_propositions.md            # Stage 6
    │   ├── proof_sketches.md                    # Stage 7
    │   ├── counterexamples_and_edge_cases.md    # Stage 8
    │   ├── economic_interpretation.md           # Stage 9
    │   ├── manuscript_skeleton.md               # Stage 10 — research scaffold
    │   ├── manuscript.tex                       # Optional LaTeX deliverable
    │   └── manuscript.pdf                       # Optional compiled deliverable
    ├── gates/
    │   ├── gate-01-novelty-risk.md              # After Stage 2
    │   ├── gate-01b-reality-fit.md              # After Stage 2a
    │   ├── gate-02b-canonical-fit.md            # After Stage 3b
    │   ├── gate-02c-theory-lineage.md           # After Stage 3b
    │   ├── gate-02-model-coherence.md           # After Stage 4
    │   ├── gate-03-non-triviality.md            # After Stage 6
    │   ├── gate-04-proof-integrity.md           # After Stage 7
    │   └── gate-05-economic-meaning.md          # After Stage 9
    └── logs/
        └── stage-log.md                         # Running progress log
```

---

## Pipeline Overview

| Stage | Name | Key Output | Gate After | HiL After |
|-------|------|-----------|-----------|-----------|
| 0 | Intake | research_intake.md | — | — |
| 1 | Puzzle Refinement | research_puzzle.md | — | **HiL-1** |
| 2 | Literature Positioning | literature_positioning.md | **Gate 1** | — |
| **2a** | **Empirical Reality Check** | empirical_reality_check.md | **Gate 1b** | **HiL-2** |
| 3 | Theory Persona Council | persona_council.md | — | **HiL-3** |
| **3b** | **Canonical Model Matching** | canonical_model_match.md | **Gate 2b + 2c** | — |
| 4 | Model Primitives | model_primitives.md | **Gate 2** | **HiL-4 ★ HARD STOP** |
| 5 | Assumption Audit | assumption_audit.md | — | — |
| 6 | Proposition Generator | candidate_propositions.md | **Gate 3** | **HiL-5** |
| 7 | Proof Sketch | proof_sketches.md | **Gate 4** | — |
| 8 | Counterexample Finder | counterexamples_and_edge_cases.md | — | **HiL-6** |
| 9 | Economic Interpretation | economic_interpretation.md | **Gate 5** | — |
| 10 | Manuscript Skeleton | manuscript_skeleton.md | — | ✓ DONE |

---

## ⚠️ Standing Rule: Empirical Claims in Any Stage Output

**Before using a real-world market, institution, country, policy, or industry as the motivating example — in any stage output, any manuscript section, or any introduction paragraph — the skill must explicitly distinguish between these four categories:**

| Category | Definition | Required treatment |
|----------|-----------|-------------------|
| **(1) Stylized assumption** | A simplification that is known to deviate from the real world, adopted for tractability | Label it: "We assume for tractability that…" or "As a stylization, we treat…" |
| **(2) Publicly supported fact** | A claim confirmed by web search in the current session (market share data, policy text, survey statistics) | Cite the source; record it in `empirical_reality_check.md` |
| **(3) Unverified contextual claim** | A claim that sounds plausible but has not been confirmed by web search | Label it: "We conjecture that…" or describe the setting as hypothetical |
| **(4) Potentially false assumption** | A claim contradicted by available evidence | Do NOT include it as empirical motivation; the paper must reframe or the pipeline must reroute |

**The model may proceed only if:**
- All unsupported claims are explicitly labeled as stylized assumptions or hypothetical context, AND
- No potentially false assumption is presented as an established fact about a named real-world setting.

**This rule applies to every stage output**, not only Stage 2a. It is enforced by Gate 1b (Reality Fit Gate) at Stage 2a, and can be flagged again at Stage 9 (Economic Interpretation Gate) if a manuscript draft introduces new unverified empirical claims.

---

## Quality Gate Logic

Eight gates protect the pipeline. Each gate runs immediately after its assigned stage. Read the gate prompt file, evaluate the preceding output, and produce a gate verdict.

**Gate PASS:** continue to the next stage.

**Gate FAIL:** do NOT automatically loop back. Instead, output:

```
⚠️  GATE [N] FAILED — [Gate Name]

Failure reason: [specific reason with evidence]
Severity: [MINOR | MAJOR | CRITICAL]
Recommended loopback: Stage [X] — [Stage Name]

To proceed with a caveat (accepting the risk), type: PROCEED WITH CAVEAT
To loop back and revise, type: LOOP BACK TO STAGE [X]
```

Wait for the researcher's explicit decision. If they proceed with caveat, append a `⚠️ CAVEAT:` block to the relevant output file and continue. If they loop back, re-run the indicated stage before continuing.

**If a gate fails a second time on the same stage,** present the failure but allow the researcher to proceed with caveat regardless.

| Gate | Name | Prompt File | Runs After | Recommended Loopback |
|------|------|------------|-----------|----------------------|
| 1 | Novelty Risk Gate | `prompts/gate-01-novelty-risk.md` | Stage 2 | Stage 1 (reframe puzzle) |
| 1b | Reality Fit Gate | `prompts/02a-empirical-reality-check.md` (Gate 1b section) | Stage 2a | Stage 1 (restate context) or Stage 3b (change model family) |
| 2b | Canonical Fit Gate | `prompts/gate-02b-canonical-fit.md` | Stage 3b | Stage 3b (revise matching) |
| 2c | Theory Lineage Gate | `prompts/gate-02c-theory-lineage.md` | Stage 3b | Stage 3b (complete lineage) |
| 2 | Model Coherence Gate | `prompts/gate-02-model-coherence.md` | Stage 4 | Stage 4 (revise primitives) |
| 3 | Non-triviality Gate | `prompts/gate-03-non-triviality.md` | Stage 6 | Stage 5 or 4 |
| 4 | Proof Integrity Gate | `prompts/gate-04-proof-integrity.md` | Stage 7 | Stage 6 (revise propositions) |
| 5 | Economic Meaning Gate | `prompts/gate-05-economic-meaning.md` | Stage 9 | Stage 9 (deepen interpretation) |

---

## Human Checkpoint (HiL) Protocol

At HiL stages, **stop and present** the output to the researcher. Use the exact format below for each checkpoint. Do not continue until the researcher responds.

### HiL-1 — Research Puzzle Review (after Stage 1)

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  HiL-1 | Research Puzzle Review
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[Paste the key sections of research_puzzle.md here]

Please choose one:
  APPROVE     — Proceed to Stage 2 (Literature Positioning)
  REDIRECT    — Provide revised framing; I will re-run Stage 1
  CLARIFY     — Ask me a question before deciding
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

### HiL-2 — Literature Positioning + Novelty Review + Reality Check (after Stage 2 + Gate 1 + Stage 2a + Gate 1b)

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  HiL-2 | Literature Positioning + Novelty Review + Reality Check
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Gate 1 result: [PASS / FAIL — one-line reason]

Key positioning findings:
[3-5 bullet summary of literature_positioning.md]

Gate 1b (Reality Fit) result: [PASS / CONDITIONAL PASS (REFRAME) / FAIL — one-line reason]

Reality check summary:
  Supported facts:       [list]
  Unsupported:           [list]
  Potentially false:     [list]
  Recommendation:        [PROCEED / REFRAME / REROUTE]

Please choose one:
  APPROVE     — Proceed to Stage 3 (Persona Council)
  ADJUST      — Specify which positioning to change; I will revise
  SCOPE DOWN  — Narrow the claim to sidestep the novelty risk; specify
  REFRAME     — Confirm the paper will describe a stylized market (not the real market)
  REROUTE     — Specify the corrected empirical setting or alternative model family
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

### HiL-3 — Persona Council Review (after Stage 3)

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  HiL-3 | Theory Persona Council Review
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Verdict summary:
  Mechanism Theorist:        [ACCEPT / CONCERN / REJECT] — [one line]
  Mathematical Referee:      [ACCEPT / CONCERN / REJECT] — [one line]
  Economic Intuition Ref.:   [ACCEPT / CONCERN / REJECT] — [one line]
  Journal Positioning Ref.:  [ACCEPT / CONCERN / REJECT] — [one line]
  Brutal Skeptic:            [ACCEPT / CONCERN / REJECT] — [one line]

Council synthesis: [2-3 sentence summary]

Please choose one:
  APPROVE     — Accept the synthesis and proceed to Stage 3b
  OVERRIDE [Persona] — Disagree with a specific verdict; specify why
  REVISE      — Provide changes to the puzzle or approach; I will re-run Stage 3
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

### HiL-4 — Model Primitives + Equilibrium Concept ★ HARD STOP (after Stage 4 + Gate 2)

This is a mandatory hard stop. The equilibrium concept determines everything downstream. Do not proceed without explicit researcher confirmation.

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  HiL-4 ★ HARD STOP | Model Primitives + Equilibrium Concept
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Gate 2 result: [PASS / FAIL — one-line reason]

Model summary:
  Agents:               [extracted from model_primitives.md]
  Timing:               [extracted]
  Information:          [extracted]
  Action spaces:        [extracted]

★ Proposed equilibrium concept:
  [EXTRACTED — e.g., "Bayesian Nash Equilibrium"]
  Justification: [extracted 1-2 sentences]

★ Social planner benchmark:
  [EXTRACTED — e.g., "First-best (unconstrained optimum)"]

This choice is IRREVERSIBLE without re-running Stage 4.

Please choose one:
  CONFIRM     — Confirm the equilibrium concept; proceed to Stage 5
  CHANGE TO [concept] — Specify a different concept; I will revise Stage 4
  RESTRUCTURE — Provide structural changes to the model; I will re-run Stage 4
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

### HiL-5 — Proposition Review (after Stage 6 + Gate 3)

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  HiL-5 | Candidate Propositions Review
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Gate 3 result: [PASS / FAIL — one-line reason]

Candidate propositions:
  [P_1] [Proposition type] — [one-line statement]
  [P_2] [Proposition type] — [one-line statement]
  ...

Please choose one:
  APPROVE ALL — Proceed to Stage 7 (Proof Sketches)
  SELECT [P_1, P_3, ...] — Keep only listed propositions; defer others
  REVISE [P_n] — Specify the revision; I will update before continuing
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

### HiL-6 — Counterexample Resolution (after Stage 8)

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  HiL-6 | Counterexample Resolution
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Counterexamples found:
  [CE_1] Breaks [P_n] when [condition] — Severity: [HIGH/MED/LOW]
  [CE_2] ...

For each result-breaking counterexample, decide:
  MODIFY ASSUMPTION [A_n] — Narrow the scope to rule it out
  WEAKEN CLAIM [P_n]      — Reduce the claim to avoid the broken case
  ACCEPT AS BOUNDARY      — State a revised domain and recheck the revised claim
  DISCARD [P_n]           — Remove this proposition from the paper

[Researcher specifies decisions per counterexample]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

---

## Stage Execution Instructions

For each stage:
1. Print a stage banner: `[STAGE N/10] Stage Name`
2. Read the stage prompt file listed below
3. Read all specified input files
4. Execute the stage — generate output following the prompt's template
5. Write output to `outputs/<filename>.md`
6. Append a structured entry to `logs/stage-log.md`:
   `[STAGE N — Stage Name] <ISO timestamp> | completed`
7. Update `state.json`: set `current_stage`, append to `completed_stages`, update `last_checkpoint`
8. If a gate follows: read the gate prompt file, evaluate the output, write gate result to `gates/gate-0N-*.md`.
   Then append to `logs/stage-log.md`:
   - On pass: `[GATE Nb — Gate Name] <ISO timestamp> | PASS`
   - On fail: `[GATE Nb — Gate Name] <ISO timestamp> | FAIL [SEVERITY] — <one-line reason>`
   After the researcher decides, append the decision:
   - `[GATE Nb — Gate Name] <ISO timestamp> | researcher: LOOP BACK TO STAGE X`
   - `[GATE Nb — Gate Name] <ISO timestamp> | researcher: PROCEED WITH CAVEAT — <note or "no note">`
9. If a HiL follows: present the checkpoint and wait for researcher input. After receiving the response,
   append to `logs/stage-log.md`:
   `[HiL-N — Checkpoint Name] <ISO timestamp> | researcher: <choice> — <notes or "no notes">`
   Also record the decision in `state.json` under `human_decisions`.

### Stage 0 — Intake
- Prompt: `prompts/00-intake.md`
- Output: `outputs/research_intake.md`
- Inputs: `initial_context/hypothesis.md`
- Gate: none | HiL: none → proceed immediately to Stage 1

### Stage 1 — Puzzle Refinement
- Prompt: `prompts/01-puzzle-refinement.md`
- Output: `outputs/research_puzzle.md`
- Inputs: `outputs/research_intake.md`
- Gate: none | HiL: **HiL-1**

### Stage 2 — Literature Positioning
- Prompt: `prompts/02-literature-positioning.md`
- Output: `outputs/literature_positioning.md`
- Inputs: `outputs/research_puzzle.md`
- Gate: **Gate 1** | HiL: none → proceed to Stage 2a

**⚠️ MANDATORY: Web-verify every citation before writing it to `literature_positioning.md`.**
For each paper identified in Stage 2, use available web search or retrieval tools to confirm the following details.
1. Author(s) and year are correct
2. Title is the actual published title (not a plausible-sounding variant)
3. Journal name, volume, issue, and page numbers are correct
4. The paper actually exists (search `"author year title site:scholar.google.com"` or similar)

Mark each citation as one of:
- **VERIFIED** — confirmed via web search (include the URL or source)
- **UNVERIFIED** — could not confirm; flag explicitly and DO NOT include in any manuscript bibliography

LLMs hallucinate plausible-sounding but nonexistent papers, especially for applied/empirical China literature. A citation that looks real is not the same as a citation that is real. Never include a citation in any output without web verification.

### Stage 2a — Empirical Reality Check / Institutional Context Check
- Prompt: `prompts/02a-empirical-reality-check.md`
- Output: `outputs/empirical_reality_check.md`
- Inputs: `outputs/research_puzzle.md`, `outputs/literature_positioning.md`
- Gate: **Gate 1b** (Reality Fit Gate — defined inside `prompts/02a-empirical-reality-check.md`) | HiL: **HiL-2** before Stage 3

**Purpose:** Before committing to a model structure, verify that the real-world context described by the researcher matches the factual requirements of the proposed model family. Use web search to check market concentration data, institutional rules, and evidence for claimed group or regional differences. This stage does NOT build a model — it only checks that the model's implicit factual assumptions are not contradicted by publicly available evidence.

**Gate 1b verdict logic:**
- **PASS**: All key factual assumptions SUPPORTED or WEAKLY SUPPORTED → present HiL-2 before Stage 3.
- **CONDITIONAL PASS (REFRAME)**: 1–2 assumptions UNSUPPORTED but not POTENTIALLY FALSE → proceed with a caveat: the paper must describe the setting as stylized, not claim to describe a specific real market. Document the reframing in `empirical_reality_check.md`.
- **FAIL (REROUTE — Stage 1)**: Any assumption POTENTIALLY FALSE, or 3+ UNSUPPORTED → stop; researcher must restate the puzzle with a corrected or explicitly hypothetical setting.
- **FAIL (REROUTE — Stage 3b)**: The proposed canonical model family is inconsistent with verified market structure → redirect Stage 3b to a different model family.

**⚠️ If Gate 1b fails, do NOT proceed to Stage 3.** Present the gate failure in the standard format and wait for the researcher to decide: loop back to Stage 1, commit to a hypothetical/stylized framing, or redirect to an alternative model family.

### Stage 3 — Theory Persona Council
- Prompt: `prompts/03-persona-council.md`
- Output: `outputs/persona_council.md`
- Inputs: `outputs/research_puzzle.md`, `outputs/literature_positioning.md`, `outputs/empirical_reality_check.md`
- Council format: 5 personas, 2-round council — independent assessment (Round 1) followed by cross-review and synthesis (Round 2)
- Gate: none | HiL: **HiL-3**

### Stage 3b — Canonical Model Matching
- Prompt: `prompts/03b-canonical-model-match.md`
- Output: `outputs/canonical_model_match.md`
- Inputs: `outputs/research_puzzle.md`, `outputs/literature_positioning.md`, `outputs/persona_council.md`, `model_library/` (all files)
- Gate: **Gate 2b** (Canonical Fit) then **Gate 2c** (Theory Lineage) — run both sequentially | HiL: none → proceed to Stage 4
- Note: if the research involves human capital, labor, automation, or AI-labor topics, the prompt explicitly requires checking `model_library/human_capital_and_labor/`
- Note: if the research involves market structure, pricing, platforms, or entry/competition topics, check `model_library/io/`
- Note: if the research involves trade patterns, trade liberalization, exporter behavior, or gains from trade, check `model_library/comparative-advantage-ricardian.md`, `model_library/heckscher-ohlin.md`, `model_library/new-trade-theory-krugman.md`, `model_library/melitz-firm-heterogeneity.md`

### Stage 4 — Model Primitives
- Prompt: `prompts/04-model-primitives.md`
- Output: `outputs/model_primitives.md`
- Inputs: `outputs/research_puzzle.md`, `outputs/persona_council.md`, **`outputs/canonical_model_match.md`** (NEW — must use the handoff block)
- Gate: **Gate 2** | HiL: **HiL-4 ★ HARD STOP**
- Note: Stage 4 must explicitly adopt the "Inherit from the canonical model" elements listed in `canonical_model_match.md`; any deviation must be noted and justified

### Stage 5 — Assumption Audit
- Carry the [assumption ledger](references/claim-audit.md) forward by identifier when drafting, revising or interpreting propositions.
- Prompt: `prompts/05-assumption-audit.md`
- Output: `outputs/assumption_audit.md`
- Inputs: `outputs/model_primitives.md`
- Gate: none | HiL: none → proceed to Stage 6

### Stage 6 — Proposition Generator
- Prompt: `prompts/06-proposition-generator.md`
- Output: `outputs/candidate_propositions.md`
- Inputs: `outputs/model_primitives.md`, `outputs/assumption_audit.md`
- Gate: **Gate 3** | HiL: **HiL-5**

### Stage 7 — Proof Sketch
- Prompt: `prompts/07-proof-sketch.md`
- Output: `outputs/proof_sketches.md`
- Inputs: `outputs/candidate_propositions.md`, `outputs/model_primitives.md`, `outputs/assumption_audit.md`
- Gate: **Gate 4** | HiL: none → proceed to Stage 8

### Stage 8 — Counterexample Finder
- Keep the initial claim, any valid counterexample and the separately named repair. Recheck changed premises and dependent results before continuing. Use `formal-econ-lean` for requested machine checks.
- Prompt: `prompts/08-counterexample-finder.md`
- Output: `outputs/counterexamples_and_edge_cases.md`
- Inputs: `outputs/candidate_propositions.md`, `outputs/proof_sketches.md`, `outputs/assumption_audit.md`
- Gate: none | HiL: **HiL-6**

### Stage 9 — Economic Interpretation
- Prompt: `prompts/09-economic-interpretation.md`
- Output: `outputs/economic_interpretation.md`
- Inputs: `outputs/candidate_propositions.md`, `outputs/proof_sketches.md`, `outputs/counterexamples_and_edge_cases.md`, `outputs/model_primitives.md`
- Gate: **Gate 5** | HiL: none → proceed to Stage 10

### Stage 10 — Manuscript Skeleton
- Prompt: `prompts/10-manuscript-skeleton.md`
- Output: `outputs/manuscript_skeleton.md`
- Inputs: ALL prior outputs in `outputs/`
- Gate: none | HiL: none → **PIPELINE COMPLETE**

---

## State Management

Initialize `state.json` from `templates/state.json` only for a new project. Update after every stage and gate. Track Gates 1b, 2b and 2c separately in the working copy, adding their keys to `gate_results` and `gate_retry_counts` as needed.

Key fields to maintain:
- `current_stage` — record the exact stage at its start, using integers 0–10 or the strings `"2a"` and `"3b"` for the intermediate stages.
- `stage_status` — `"in_progress"` | `"awaiting_hil"` | `"gate_failed"` | `"completed"`
- `completed_stages` — append stage name on completion
- `gate_results` — record the actual verdict, severity and reason per gate, including any conditional pass and required reframing.
- `human_decisions` — record researcher responses at each HiL
- `caveats` — append when gate failure is overridden with caveat
- `finished` — set `true` when Stage 10 completes

---

## Resume Protocol

When asked to resume a project, including via `--resume <workspace_path>`, use its existing local workspace. For an archived copy, identify the active working copy before writing.
1. Read `state.json` from that workspace
2. Check `current_stage` and `stage_status`
3. If `stage_status == "awaiting_hil"`: re-present the HiL checkpoint and wait
4. If `stage_status == "gate_failed"`: re-present the gate failure and ask researcher to decide
5. If `stage_status == "in_progress"`: re-run the current stage from the start (prior output may be incomplete)
6. If the stage completed, check the log for outstanding gates or checkpoints before advancing. A finished outline stays complete unless the researcher requests further work.

---

## Error Handling

- **Missing input file:** Check the existing workspace and stage log. Recover a missing prerequisite only within the requested scope and preserve completed work.
- **Completely ambiguous hypothesis:** Ask ONE clarifying question in Stage 0 before proceeding
- **Gate fails twice on same stage:** Present failure, allow researcher to proceed with caveat regardless
- **Model incoherence unresolvable after two Stage 4 attempts:** Require researcher to manually provide a model sketch before continuing

---

## Completion

Stage 10 ends with `outputs/manuscript_skeleton.md`. Set `"finished": true` in `state.json` for the completed outline. Report the actual workspace, completed stages, gate decisions, caveats, unresolved proofs and files produced. Report any additional deliverables separately.

### Optional manuscript and PDF

Continue only for the deliverables requested. Preserve the distinction between a manuscript outline, a full draft, LaTeX source and a compiled PDF. An outline needs no TeX installation.

1. **References.** Before adding a bibliography, verify each proposed citation against reliable publication records. Check authors, title, year and applicable venue, volume and pages. Reuse verified Stage 2 sources. Record URLs and exclusions in `outputs/references_verified.md`. Omit uncertain entries and disclose unresolved references.

2. **Manuscript.** When asked for a full draft, develop the approved outline into academic prose. Keep the model, assumptions, proofs, comparative statics and scope of each result intact. Label sketches, conjectures and unproved steps. Include welfare or empirical predictions only where supported. Follow the project style or use [the economics style guide](templates/author_style_guide_econ.md). Use author names from the supplied manuscript or the user's instructions. Leave the byline empty if unknown or anonymous. The skill's MIT attribution belongs in this package.

3. **LaTeX.** When source or PDF output is requested, typeset the requested content in `outputs/manuscript.tex` or the designated local file. Prefer the project's template. For a standalone article, the following preamble is a fallback.

   ```latex
   \documentclass[12pt]{article}
   \usepackage[margin=1.2in]{geometry}
   \usepackage{amsmath,amsthm,amssymb}
   \usepackage{microtype}
   \usepackage[authoryear,round]{natbib}
   \usepackage{xcolor}
   \definecolor{linkgreen}{RGB}{0,120,100}
   \usepackage[colorlinks=true,linkcolor=linkgreen,citecolor=linkgreen,urlcolor=linkgreen]{hyperref}

   % Use \Large (not default \LARGE) so title fits in 2 lines
   \makeatletter
   \renewcommand{\maketitle}{%
     \begin{center}%
       {\Large\bfseries \@title \par}%
       \vskip 1.5em%
       {\normalsize \@author \par}%
       \vskip 0.8em%
       {\normalsize \@date}%
     \end{center}%
     \vskip 2em%
   }
   \makeatother

   \theoremstyle{plain}
   \newtheorem{proposition}{Proposition}
   \newtheorem{lemma}{Lemma}
   \newtheorem{corollary}{Corollary}
   \theoremstyle{definition}
   \newtheorem{assumption}{Assumption}
   \newtheorem{definition}{Definition}
   \theoremstyle{remark}
   \newtheorem{remark}{Remark}

   \title{<Project title>}
   \author{}
   \date{\today}
   ```

4. **PDF.** For a requested PDF, use the project's build command in the local workspace. For the standalone example run the following from the workspace's `outputs/` directory, checking the exit status after each pass.

   ```
   pdflatex -halt-on-error -interaction=nonstopmode manuscript.tex
   pdflatex -halt-on-error -interaction=nonstopmode manuscript.tex
   ```

   Inspect the final log for errors and unresolved citations or references. Confirm a fresh PDF before recording `"pdf_generation": "success"` in `state.json`. On failure, record `"pdf_generation": "failed"`, retain the source and report the specific dependency or build error. Do not claim delivery of a stale PDF.

---

## Implementation Notes

- Always use absolute paths for file reads and writes
- Print stage banners clearly so the researcher can track progress
- Never modify `initial_context/hypothesis.md` after it is written
- When in doubt about a stage output's quality, note concerns in the output file rather than silently lowering quality
- Stage outputs use Markdown. The manuscript skeleton may contain LaTeX fragments.
- Resolve `prompts/`, `templates/` and `model_library/` relative to this skill. Resolve research files, logs and build outputs relative to the selected project workspace.

---

## Attribution

**theoretical-economics-claude-skill** is developed by:
- **Chen Zhu** — China Agricultural University (CAU)
- **Xiaolu Wang** — China Agricultural University (CAU)
- **Weilong Zhang** — University of Cambridge

Based on **pAI/MSc** by Mahmoud Abdelmoneum, Pierfrancesco Beneventano, and Tomaso Poggio (MIT + Perseus Labs).
Technical report: https://dspace.mit.edu/handle/1721.1/165377

Repository: [**pAI-Econ-claude**](https://github.com/maxwell2732/pAI-Econ-claude) ([MIT License](LICENSE))
