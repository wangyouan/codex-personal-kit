# Verification record for a claim

Adapted from [FormalEcon](https://arxiv.org/abs/2612.23709) and the local AGY workflow. The [external project](https://github.com/formal-economics/formal-economics) supplies the library and its own ledger format. Keep the original sources, toolchains and caches outside the skills repository and OneDrive.

## Map the statement before proving

| ID | Source page or model clause | Lean binder, instance or target | Status and reason | Evidence and affected claims |
|---|---|---|---|---|
| P.A1 | Exact premise or absent | Include implicit instances | Source, representation or proposed restriction | What could fail without it |
| P.T | Conclusion and interpretation | Full target with quantifiers | Target | Both directions if applicable |

Apply the [shared claim audit](../../theoretical-economics-orchestrator/references/claim-audit.md) when available. For a standalone install distinguish printed assumptions, mathematically neutral encodings, authored definitions, candidate conditions, demonstrated dependencies and unsupported drift. Require a checked witness for machine-level necessity claims. Check assumptions for joint consistency, circularity, unused restrictions and weakening of the conclusion. Removing a binder can break elaboration alone. That does not prove economic necessity.

For example, assumed interior effort need not imply that compensation is strictly inside its bounds. Record any added restriction on compensation separately. For persuasion distinguish the affine interior of the simplex from its ambient interior. Preserve ties, selection conventions and weak versus strict improvements.

## Reuse and verification

When supplying `--library`, stage the required modules of a shared top-level namespace together. For example, an overlay with only `Rubinstein/Lecture02` may hide the cached `Rubinstein/Lecture01`. Preserve the relative paths and check that all imported artifacts match the source revision and toolchain.

- Consult `ledger/STATUS.md`, the relevant item under `ledger/*-reference` and the actual declaration. Inspect recorded interpretation and open findings even for DONE. STATED and PARTIAL leave gaps. A BOOK-ISSUE entry may be a record without a declaration. Check the counterexample and companion by their own IDs. Local tags do not replace upstream labels.
- Build missing imports only when needed in an isolated local workspace matching the source revision, `lean-toolchain` and Mathlib pin. With a prepared Lake workspace, `lake build Papers.KamenicaGentzkow2011.InducedBeliefs` targets one module. A full project delivery additionally requires a clean build of that project's declared targets. A cached import does not establish that modified sources rebuild.
- Use `#check` for signatures and `#print axioms` for each relied-on theorem. The helper accepts only `propext`, `Classical.choice` and `Quot.sound` or no dependencies. Reject `sorryAx`, custom axioms and native evaluation shortcuts. Inspect the source for `sorry`, `admit`, `axiom` and `native_decide`. Warnings outside a target's dependency chain still preclude claiming a complete file. The helper checks named declarations only. Read the printed types and warnings. For unsupported identifiers use direct Lean commands and retain their output.
- Run `python -B -X utf8 tools/check_ledger_tables.py` under the intended Python environment from the external root if checking upstream tables. This validates table structure only.
- Evidence pass records reproducible checks without a recommendation. A fresh judge rereads source anchors and reruns decisive probes, giving a reason for each accepted or dismissed finding. If no independent check was possible, name that limitation. After a repair repeat changed checks and re-audit dependent claims.

## Report

Keep separate rows for original, counterexample, and repair. Record whether proof work is complete, partial, disproved under the recorded reading, or unresolved. Include a source hash, external revision, toolchain, module build scope, named axiom sets, and independent review status. For empirical use include only predictions conditional on the accepted assumptions. A witness for one calibration cannot prove a general sign.
