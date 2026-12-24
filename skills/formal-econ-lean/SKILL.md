---
name: formal-econ-lean
description: "Use Lean 4 and the local FormalEconomics library to formalize or machine-check economic definitions, propositions, counterexamples, or characterization proofs. Audit agreement between a source and a Lean statement. Routine economic modeling stays with theoretical-economics-orchestrator at L2."
---

# Economic theory in Lean

Use for explicit Lean tasks and selected L4 claims. For a faithful translation or audit alone, stop at the requested deliverable. Keep local project work separate from the shared upstream checkout. Do not download dependencies, alter upstream files or build the whole library for an ordinary question.

1. Freeze the original statement, interpretation, domain and quantifiers. Map every premise, typeclass, definition and conclusion to a source location. Use [the verification record](references/verification.md). Record ambiguous readings. If they change the economics, present conditional answers or obtain a ruling.
2. Check the pinned local environment and relevant library records. Search `Rubinstein`, `Papers`, `Exams` and Mathlib before duplicating work. Compare all bundled conditions and prove the needed transfer direction when definitions differ.
3. In the local project, separate statement writing from proof work. The prover may change proof bodies and add justified lemmas. Return signature changes to the statement writer with a new ID and evidence. Search for feasible instances and small counterexamples early. For an open question examine the claim and its negation. For a characterization freeze the candidate and check both implications separately.
4. Compile the reviewed scratch source and inspect the actual theorem types and axiom reports. Check every requested part. A refutation must witness all premises and the negated conclusion. Keep P, witness and P′ separate. A proposed repair stays unproved until independently established.
5. Audit evidence before judgment. Reproduce decisive checks from the actual files, then verify repaired declarations and affected dependents. For authorized independent review, use a fresh reviewer outside the authoring context. Label self-review when necessary. Text-only reviewers cannot certify compiler output they did not run. Respect `research-orchestrator` exclusions and material permissions, including for snippets. Never require Claude.
6. Return status per claim, its scope, exact declaration and source, version, imports, command, exit status, dependencies, unresolved gaps and any disagreement with prose. Report source fidelity separately from machine validity. Never imply an entire paper, module or economic interpretation was verified by a declaration check.

## Offline commands

Use the project's Python 3.10+ interpreter (Anaconda `codex` on the user's Windows machine). Set `$verify` to this skill's `scripts/verify.py`. With no arguments it checks an existing installation only. The default is the process or Windows user setting `FORMAL_ECON_DIR`. Pass `--root` for an explicit trusted checkout.

```powershell
& $python -B -X utf8 $verify
& $python -B -X utf8 $verify --source .\Credit.lean --decl Credit.counterexample --decl Credit.increase_iff
```

Only run reviewed trusted files and dependencies. Lean metaprograms can execute code. The helper is a local diagnostic, not a sandbox. It uses the pinned installed elan binary and existing caches, sends the file plus checks to Lean via stdin and creates no proof files. Import `Lean` in the scratch file for the probes and close namespaces and sections before the end. Use fully qualified ASCII names. `--library` optionally prepends a trusted local module build directory. Keep diagnostics local.

Missing toolchain, cache, declaration or dependency reports mean incomplete verification. State the missing prerequisite and provide any valid paper derivation separately. Never turn setup failure into a counterexample.
