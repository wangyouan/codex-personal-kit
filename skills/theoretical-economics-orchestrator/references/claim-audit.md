# Model, claim and evidence

Use only the parts relevant to the question. For a focused L2 answer, a few equations and sentences can cover the audit. Full projects append the records to the corresponding stage outputs. Keep prior claim IDs when revising.

## Freeze the question

Record version, source page or model clause, agents, timing, information, feasible choices, objective, domains, equilibrium concept, quantifiers, inequalities and conclusion. Record alternative readings if they change the result. Split mixed requests into parts. Explain nonformal economic judgments separately. For original models distinguish user assumptions from proposed modeling choices.

| Question | What settles it |
|---|---|
| Prove | Derive from the frozen assumptions. Probe simple cases first. A gap is unresolved. |
| Construct or disprove | Verify a witness against every premise and the target. Failed search leaves the question open. For nonexistence prove impossibility. |
| Decide | Pursue both a derivation and its negation. Use the correct negated quantifiers. Return proved, refuted or unresolved. |
| Characterize | Freeze the candidate condition F before testing both directions. Report a single proved direction as partial. Give changed F a new ID. |

## Assumption ledger

For each premise, definition and conclusion record ID, exact source or proposed choice, mathematical expression, status, dependent proof steps, evidence and effect of relaxation. Include inherited restrictions, implicit typeclasses, equilibrium selection and tie breaking. Record the conclusion as a target, never as support. Check for circular restatements and contradictions even in quoted premises.

| Status | Required basis |
|---|---|
| EXPLICIT | Present in the source or approved model. Identify where. |
| TECHNICAL_ONLY | Needed for representation and leaves the admissible objects and meaning unchanged. Explain why. |
| CANDIDATE | Proposed additional restriction with uncertain necessity. A failed proof is insufficient evidence. |
| SHOWN_NEEDED | Dropping the condition from a specified repair permits a verified counterexample satisfying the other conditions. Identify the witness and evidence type. This establishes nonredundancy in that repair, not a unique weakest repair or a full iff. |
| OUR_DEFINITION | A supplied object, convention or characterization. State its interpretation and fix it before proving. |
| DRIFT | Undisclosed strengthening, changed target or assumed conclusion. Stop and restore the source statement. |

Compare borrowed definitions clause by clause including domain, information, strictness and boundary conventions. Record identity, exact direction of a proved bridge, or distinct definitions. Example: a weak preference may permit indifference between different bundles. A linear order silently excludes this. A one-way implication only permits transfer in that direction.

## Challenge and repair

Exhibit a feasible instance to guard against empty premises. Inspect corners, equality, multiplicity and unused premises. A numerical search supplies leads. An exact witness must satisfy all original premises and violate the conclusion under the recorded reading. Dropping an original premise is a sensitivity exercise. Preserve P, the witness, and P′ with a precise change log. If there is no proof of P′, label it proposed. Keep proof-only fixes distinct from changes to statements. Recheck every downstream claim affected by a change.

Separate evidence collection from judgment. The auditor lists findings and reproducible checks without recommending a verdict. The judge rereads the source, repeats decisive checks and resolves each item with reasons. For single-agent work mark this as self-review. Distinguish proof sketch, proved on paper, machine-checked, refuted and unresolved. An incomplete proof can coexist with a true claim.

## L2 example and handoff

Let desired investment D and borrowing limits B and C be nonnegative, with C > B. Assume investment equals min(D, limit), holding D fixed. Strict improvement fails for (D,B,C) = (5,6,7). The repaired statement is strict improvement iff B < D. If B ≥ D, both investments equal D. Otherwise both D and C exceed B, so the new minimum exceeds B. Equality B = D gives no increase.

Translate the binding condition into a prediction for firms constrained **before** the shock. State the outcome, timing, direction, a plausible competing explanation and a pattern that would distinguish it. Demand shocks can change D, so proxy validity and identification remain open. Avoid defining constrained firms by realized outcomes. Hand proposed measurements to `econ-fin-empirical` without adding regressions. For `econ-fin-writing` preserve qualifiers, explain the theoretical increment in English or the relevant institutional boundary for Chinese policy claims.

Adapted from [FormalEcon, sections 2–4](https://arxiv.org/abs/2612.23709) and the user's AGY theory workflow. These local labels distinguish candidate restrictions and evidence strength. They are not the upstream ledger schema.
