# CI-SPEED: make the backend CI job fast without removing any test

Repo: E:\docagent-integration. Start from branch fix/review-fixes (commit 6cfe360). Create branch ci/speed.
Commit locally only. NEVER push. Never touch main. Never read .env or any key file. Do not touch Vercel.
Spend cap: $3 of model usage. Stop and write the report if you reach it.

## Why
The backend CI job takes 1h38m (run #89). At T8 it took 31-38 min. Locally it takes about 50 min.
A deploy gate that takes 1.5-2 hours is too slow. The owner wants about 30 minutes or less.
Rule: NO test is deleted, skipped, weakened, or loosened. Same tests, same assertions, same timeouts or stricter.

## Step 1: Measure (no changes yet)
1. Record the exact list of collected test ids now: `pytest --collect-only -q > docs/ci_speed/tests_before.txt`. Record the count.
2. Run the backend suite with `--durations=40` and save the output to docs/ci_speed/durations_before.txt.
3. Use `gh run list` / `gh api` to get job and step durations for the last 15 CI runs on this repo. Save a table (run number, date, commit, backend job minutes, slowest steps). Find where the jump from 31-38 min to 90 min happened. Name the commit range.
4. Find the cause. Check at least: tests that load models or documents per test instead of once per session; the PDFium process-wide lock (backend/engine/pdfium_lock.py) serializing work; replay cache misses causing real work; corpus-wide sweeps that run in the normal suite; fixtures that rebuild the same data; slow setup (pip, apt, model downloads) with no cache; test pollution that forces reruns.
5. Write down the cause with numbers. Do not guess.

## Step 2: Fix the real slowness
Fix what step 1 found. General fixes only: session-scoped fixtures, shared parsed-document caches, dependency caching in the workflow (pip, npm), no repeated downloads. Do not change product behavior.

## Step 3: Split the backend job into 3-4 parallel jobs
1. Split by test file or directory so each job takes about the same time (use the durations file). A shared split helper is fine (pytest-split or a small script that reads durations).
2. Each job must use its own temp, cache and output directories. No job may read another job's files.
3. Check that parallel runs do not break the PDFium lock or the replay cache.
4. PROOF that nothing was lost: collect test ids from all split jobs together; the union must equal tests_before.txt exactly (same ids, same count, no duplicates). Add a CI step that fails if the union differs from the full collection.
5. Keep contract-and-replay, ocr-pinned and frontend jobs as they are.
6. The workflow must still fail if any single test fails. Prove it locally by making one test fail on purpose in a scratch copy, then discard the copy.

## Step 4: Nightly corpus job
1. Find tests that sweep the whole corpus or take more than 2 minutes each. List them in docs/ci_speed/nightly_candidates.md with their durations. Do NOT move any until the list is written.
2. Mark them with a pytest marker. The normal push CI runs everything except that marker. A new workflow runs EVERYTHING (including the marker) nightly (cron) and on manual start (workflow_dispatch).
3. Rule before any deploy to staging: the full workflow must be green on the exact commit. Add a short line about this to docs/DEPLOY_NOTES.md.
4. If after steps 2-3 the push CI is already at 30 minutes or less, move nothing to nightly and say so.

## Step 5: Acceptance
- Collected test ids identical before and after (union proof).
- Every job green locally where possible.
- Expected backend wall time written in the report with the reasoning (slowest split job).
- Workflow YAML passes `actionlint` if available.

## Step 6: Report
Write docs/CI_SPEED_REPORT.md: the measurement table, the cause, what changed, before/after times (local numbers real, CI numbers marked "expected" until the owner's push), the exact test-count proof, and what the owner must check in the first CI run.
Commit in small steps on ci/speed. Last line of docs/CI_SPEED_PROGRESS.md: `CI-SPEED STATUS: DONE` only after step 5 passes.
