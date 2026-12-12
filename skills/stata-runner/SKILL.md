---
name: stata-runner
description: Compatibility alias for executing Stata do-files through stata-regression-workflow. Use when the user explicitly names stata-runner.
---

# Compatibility entry

Use [stata-regression-workflow](../stata-regression-workflow/SKILL.md), execution-only mode. The old `scripts/run_stata.ps1` forwards `-DoFile`, `-StataExe`, `-WorkingDirectory` and `-SuccessMarker` to the canonical runner. The caller's current directory is the default for relative paths and the batch log. Preserve the existing do-file specification; do not expand an execution request into model exploration.
