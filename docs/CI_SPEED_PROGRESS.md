# CI-SPEED progress

Prompt: docs/RUN_CI_SPEED_PROMPT.md. Branch ci/speed (from 6cfe360). Local commits only, never pushed.

## Step 1: Measure
- [x] 1.1 collected ids: docs/ci_speed/tests_before.txt — **6935 tests** (1 deselected `live`)
- [x] 1.2 local suite with --durations=40 -> docs/ci_speed/durations_before.txt: 6852 passed / 64 skipped / 19 xfailed (= 6935), 3193.7 s (53.2 min), CI env vars, 8-core Windows
- [x] 1.3 CI job table -> docs/ci_speed/ci_runs.md
- [x] 1.4 cause found (see below)
- [x] 1.5 cause written with numbers (below; full text in docs/CI_SPEED_REPORT.md)

## Cause (measured)
- 7 scan-extraction tests went 851 s -> 4965 s on CI (b47e1ae -> 6cfe360); the rest of the suite did not slow down.
- 32c3eb3 (run-t9 stage 2) runs the documents of one file on DOCUMENT_CONCURRENCY=3 threads. geometry_slots.pages_of
  had an unlocked check-then-read cache, so all 3 threads missed together and each ran perception.read_document(ocr=True)
  over the WHOLE file: ten-cheque test read_document 3 calls, ocr_words 30 calls for 10 pages.
- Each reading runs Tesseract; Ubuntu's Tesseract 5.3.4 links libgomp and starts 4 OpenMP threads per process.
  3 readers + the OCR pool on a 4-vCPU runner = load ~9.6, one page > 1 min (ps in WSL).
- Linux reproduction (WSL Ubuntu 24.04, same apt packages as CI, taskset 4 CPUs), ten-cheque test:
  old 1329 s wall / 5331 s CPU; single-flight 191 s / 590 s; + OMP_THREAD_LIMIT=1 76 s / 90 s.
- Windows (no OpenMP effect) only 141 s -> 122 s, which is why local runs (53 min) never showed the CI jump.
- OMP_THREAD_LIMIT=1 output check: 16 page readings, default vs limit, 0 byte differences.

## Step 2: Fix
- [x] 9f70c98 single-flight perception read in geometry_slots.pages_of (same result dict, read once)
- [x] OMP_THREAD_LIMIT=1 in the backend shard env (CI only; ocr-pinned untouched); Tesseract output 16/16 readings byte-identical
- [x] full Linux suite with both, 4 CPUs: 1876.9 s (31.3 min); 60 failures all environment-only (corpus files without CI=true, Excel via WSL interop)

## Step 3: Split
- [x] f2c1dd6 4 shards by file (tools/ci_split.py, tests/ci_durations.json), backend-split-check, aggregate `backend`
- [x] own temp/cache/output per shard; PDFium lock per process; replay cache read-only in replay mode
- [x] union proof: 6935 = tests_before.txt, 0 dup, 0 missing (docs/ci_speed/union_proof.txt); CI step `--check`
- [x] contract-and-replay, ocr-pinned, frontend unchanged
- [x] deliberate failure in scratch worktree: shard step exit 1; aggregate fails; scratch removed

## Step 4: Nightly
- [x] docs/ci_speed/nightly_candidates.md written
- [x] nothing moved: expected CI ~10 min <= 30 min (no marker, no nightly workflow)
- [x] DEPLOY_NOTES.md: full ci workflow green on the exact commit before staging

## Step 5: Acceptance
- [x] collected ids identical before and after (union proof)
- [x] all 4 shards green locally, run at once: 6852 passed / 64 skipped / 19 xfailed = baseline
- [x] expected backend wall time: ~10 min (slowest shard 7.5 min + ~1.5 min setup), in the report
- [x] actionlint 1.7.12: no findings

## Step 6: Report
- [x] docs/CI_SPEED_REPORT.md

Spend: no model API calls made by tests or tools (0 live calls); WSL setup used only apt/PyPI.


## Notes
- Setup steps (apt, pip) are < 1 min in every run (pip cache already on). All the time is the `Backend tests` step.
- Jump 1: ~20 min (run 79/80, 50f9712) -> 31-38 min (runs 81-84, 091673e / b47e1ae).
- Jump 2: 31-38 min (run 83/84, b47e1ae) -> 89-100 min (runs 87-89, b7bb259 / 6cfe360).
  Run 85 (c8b38f8) crashed natively after 2.5 min; run 86 (fd4e720) was cancelled at 60 min / 62 %.
  So the jump is in b47e1ae..c8b38f8 (93 commits, run-t9 .. run-t14).

CI-SPEED STATUS: DONE
