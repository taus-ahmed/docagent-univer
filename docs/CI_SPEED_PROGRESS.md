# CI-SPEED progress

Prompt: docs/RUN_CI_SPEED_PROMPT.md. Branch ci/speed (from 6cfe360). Local commits only, never pushed.

## Step 1: Measure
- [x] 1.1 collected ids: docs/ci_speed/tests_before.txt — **6935 tests** (1 deselected `live`)
- [x] 1.2 local suite with --durations=40 -> docs/ci_speed/durations_before.txt: 6852 passed / 64 skipped / 19 xfailed (= 6935), 3193.7 s (53.2 min), CI env vars, 8-core Windows
- [x] 1.3 CI job table -> docs/ci_speed/ci_runs.md
- [ ] 1.4 cause
- [ ] 1.5 cause written with numbers

## Notes
- Setup steps (apt, pip) are < 1 min in every run (pip cache already on). All the time is the `Backend tests` step.
- Jump 1: ~20 min (run 79/80, 50f9712) -> 31-38 min (runs 81-84, 091673e / b47e1ae).
- Jump 2: 31-38 min (run 83/84, b47e1ae) -> 89-100 min (runs 87-89, b7bb259 / 6cfe360).
  Run 85 (c8b38f8) crashed natively after 2.5 min; run 86 (fd4e720) was cancelled at 60 min / 62 %.
  So the jump is in b47e1ae..c8b38f8 (93 commits, run-t9 .. run-t14).
