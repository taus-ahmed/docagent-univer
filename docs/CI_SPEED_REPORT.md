# CI-SPEED report

Branch `ci/speed` (from `6cfe360`), local commits only, nothing pushed.
Rule kept: no test deleted, skipped, weakened or loosened; same assertions,
same timeouts. Collected test ids are identical before and after (proof below).

## 1. Measurement

### CI history (backend job, `gh api .../runs/<id>/jobs`; full table in docs/ci_speed/ci_runs.md)

| run | commit | backend job | note |
|---|---|---|---|
| 77-80 | 67ddaf5, 50f9712 | 16-23 min | |
| 81-84 | 091673e, b47e1ae | 31-38 min | first jump (T8), not analysed further here |
| 85 | c8b38f8 | 2.5 min | native crash (PDFium), fixed in fd4e720 |
| 86 | fd4e720 | cancelled at 60 min / 62 % | |
| 87-89 | b7bb259, 6cfe360 | 89-100 min | |

Setup (apt, pip with cache) is under 1 minute in every run. All the time is
the `Backend tests` step. The 31-38 → 90+ jump is in **b47e1ae..c8b38f8**
(93 commits, runs T9-T14).

### Where the time went (job logs' `--durations=20`)

| test | run 83 (b47e1ae) | run 89 (6cfe360) |
|---|---|---|
| test_safety_properties::test_a_c_d_every_generated_scan | 291.8 s | 1720.7 s |
| test_review_invariant::test_gate_1_and_2_fixtures | 310.7 s | 1624.7 s |
| test_multi_cheque::...ten_cheques... | 117.5 s | 633.4 s |
| test_multi_cheque::...[scan_traps_4pages] | 58.3 s | 365.0 s |
| test_multi_cheque::...two_then_three_cheques... | 26.5 s | 364.7 s |
| test_multi_cheque::...[scan_rotated_pages] | 34.7 s | 197.8 s |
| test_multi_cheque::...[mixed_with_blank_middle] | < 12.8 s | 59.1 s |
| **whole suite** | **1833 s** (6160 passed) | **5826 s** (6713 passed) |

These seven scan-extraction tests went from about 851 s to 4965 s (+4114 s).
The suite as a whole grew by 3993 s, so everything else together got slightly
faster even with ~550 more tests.

Local baseline (Windows, 8 threads, CI env vars): **6852 passed / 64 skipped /
19 xfailed in 3193.7 s (53.2 min)**, docs/ci_speed/durations_before.txt.

## 2. The cause (measured, not guessed)

1. **Duplicate OCR from an unlocked cache.** Since `32c3eb3` (run-t9 stage 2)
   the documents of one file run on `DOCUMENT_CONCURRENCY` = 3 threads.
   `geometry_slots.pages_of` checked its per-file cache, then ran
   `perception.read_document(path, ocr=True)` over the WHOLE file, with no
   lock. All three threads missed together and each OCR'd every scanned page.
   Counted on the ten-cheque test: `read_document` **3** calls,
   `ocr_words` **30** calls for 10 pages.
2. **OpenMP oversubscription on Linux.** Ubuntu 24.04's Tesseract 5.3.4 links
   `libgomp` and starts one thread per CPU in every process. Three perception
   readers plus the OCR pool (`OCR_WORKERS=2`) on a 4-vCPU runner gave load
   ~9.6 and over a minute per page (`ps` in the reproduction).
3. **Why local runs never showed it.** On Windows the same test went only
   141 s → 122 s with the fix (no OpenMP effect). On Linux it is 7×.

Linux reproduction: WSL Ubuntu 24.04, the CI apt packages, Python 3.11 with
the pinned requirements, `taskset -c 0-3` (4 CPUs, like a public
`ubuntu-24.04` runner). Ten-cheque test:

| code | wall | CPU (user) |
|---|---|---|
| before (be5c025) | 1329 s | 5331 s |
| single-flight read (9f70c98) | 191 s | 590 s |
| + `OMP_THREAD_LIMIT=1` | 76 s | 90 s |

The other candidates in the prompt were checked: PDFium lock (a short render
lock, not on the scan path that dominates); replay cache (read-only in replay
mode, writes only in `record` mode); setup/pip/apt (< 1 min, pip cache
already on); per-test document loads (the scan fixtures are already
`scope="module"`). None of them explains more than a few minutes.

## 3. What changed

| commit | change |
|---|---|
| 9f70c98 | `backend/engine/geometry_slots.py`: `pages_of` is single-flight per file. The first thread to miss reads; the others wait and share that reading. Same result dict. It's the same fix for production: a multi-document scanned file was being OCR'd up to 3 times there too. |
| f2c1dd6 | `.github/workflows/ci.yml`: the backend job becomes 4 shards plus `backend-split-check` plus an aggregate `backend` job; `OMP_THREAD_LIMIT=1` in the shard env; `tools/ci_split.py`; `tests/ci_durations.json` |
| 308732b | nightly candidates listed, nothing moved; deploy rule in docs/DEPLOY_NOTES.md |

- **Split** (`tools/ci_split.py`): files from `pytest --collect-only`
  (same pytest.ini, so the `live` deselection is the same), longest file first
  onto the lightest shard, weights from the Linux run after the fix; an
  unknown file gets the median weight. `tests/test_zz_*` run last in their
  shard. Expected test time per shard from the weights: 7.5 / 7.5 / 7.5 / 7.5 min.
- **Isolation**: every shard is its own runner, with its own checkout,
  `--basetemp "$RUNNER_TEMP/pytest-shard-N"`, `-p no:cacheprovider`, junit
  file and artifact name. PDFium's lock is per process and each shard is a
  separate process on a separate machine. The replay cache is only read.
- **Union proof in CI**: `backend-split-check` runs
  `tools/ci_split.py --check`, which collects the full suite and each shard
  and fails on any missing, extra or duplicate id. It also runs the pyflakes
  gate that used to be the job's first step.
- **Failure**: `fail-fast: false` so every shard reports. The `backend` job
  (`if: always()`) fails unless the shard matrix and the split check are both
  `success`. A failed, cancelled or skipped shard fails it.
- `OMP_THREAD_LIMIT=1` is set **only** in the backend shard env. Tesseract
  output with and without it: 16 page readings (8 committed scan/statement
  PDFs × psm 3 and 6), **0 byte differences**. `ocr-pinned` keeps the
  production default and still checks OCR on the pinned release.
- Unchanged: `frontend`, `contract-and-replay`, `ocr-pinned`,
  `live-canary.yml`. The accuracy harness still runs when the replay
  preflight passes (shard 1 only).
- **Nightly (step 4)**: docs/ci_speed/nightly_candidates.md lists the tests
  over 2 minutes or sweeping a set. **Nothing moved**: the expected CI time is
  already well under 30 minutes, so there's no `nightly` marker and no
  nightly workflow. Every test still runs on every commit.

## 4. Before / after

| | before | after |
|---|---|---|
| CI backend (run 89) | **98.2 min** (real) | **expected ~10 min**: slowest shard 7.5 min of tests (Linux 4-CPU weights) + ~1.5 min setup. If the GitHub runner is 1.5× slower than the WSL box, ~13 min. |
| CI whole workflow | 98.2 min (backend-bound) | expected ~10-13 min (frontend 1.5, contract 1.7, ocr-pinned 0.9 min in run 89) |
| Linux, 1 job, 4 CPUs | old ten-cheque test alone 1329 s | **full suite 1876.9 s (31.3 min)** with both fixes (real) |
| Local Windows, 1 job | 53.2 min, 6852/64/19 (real) | not re-run as one job |
| Local Windows, 4 shards **at once** on one 8-thread machine | | 15.0 / 16.1 / 16.1 / 18.8 min, all exit 0 (real; they share one CPU, so wall > CI) |

The Linux full run had 60 failures, all environment-only: 56 need
git-ignored corpus files (`tests/local_corpus.py` skips them when `CI` is set,
as on GitHub; WSL had no `CI`), and `test_excel_displays_the_trailing_minus`
reached Windows `powershell.exe` through WSL interop. CI passed all of these
on 6cfe360 (run 89), and the Windows shards passed them all.
docs/ci_speed/durations_after_linux.txt has the full output.

## 5. Test-count proof (docs/ci_speed/union_proof.txt)

```
shard 1: 85 files, 1605 test ids
shard 2: 84 files, 1668 test ids
shard 3: 84 files, 2175 test ids
shard 4: 123 files, 1487 test ids
tests_before.txt: 6935 ids (6935 distinct)
full collection now: 6935 ids
shard union: 6935 ids (6935 distinct)
union == tests_before (same ids, same count, no duplicates): True
full now == tests_before: True
```

Executed, the four local shards give 1602 + 1647 + 2160 + 1443 = **6852 passed**,
2 + 4 + 15 + 43 = **64 skipped**, 1 + 17 + 0 + 1 = **19 xfailed**, which is exactly the
single-job baseline. Their junit files hold 6935 distinct test cases.

Deliberate failure (scratch worktree, discarded afterwards): see section 7.

`actionlint` 1.7.12 (the `actionlint-py` wheel in a throwaway venv): `ci.yml`
gives no findings. shellcheck wasn't installed, so the `run:` scripts weren't
shellchecked.

## 6. What the owner must check in the first CI run

1. Four `backend shard N/4` jobs, `backend-split-check` and `backend` all appear,
   and `backend` is green only after all of them.
2. The `backend-split-check` summary says `SPLIT CHECK: OK` and
   `full collection: 6935 ids`. The count will grow as tests are added; the
   check compares against the live collection, not a fixed number.
3. The shard times. Each should be about 7-12 min. If one is far longer,
   regenerate `tests/ci_durations.json` from that run's junit artifacts (per
   file: the sum of `time` over its testcases).
4. The sum of passed/skipped/xfailed over the four shard logs equals what one
   job reported before (run 89: 6713 passed, 202 skipped, 20 xfailed on CI's
   machine).
5. If branch protection requires the old check named `backend`, it still
   exists, now as the aggregate job.

## 7. Deliberate-failure proof

In a scratch worktree of 308732b, a test `assert 1 == 2` was appended to
`tests/http/test_health_ready.py` (a shard-1 file), and shard 1 was run with
the exact commands of the workflow step (`set -euo pipefail`, `ci_split.py
--shard 1 --of 4`, `pytest ... "${files[@]}"`):

```
FAILED tests/http/test_health_ready.py::test_ci_speed_deliberate_failure - as...
1 failed, 1598 passed, 6 skipped, 1 xfailed, 57 warnings in 632.10s (0:10:32)
step exit=1
```

(The 4 extra skips against the clean shard 1 are tests whose git-ignored local
files don't exist in a fresh worktree.) The aggregate job's check, given a
failed shard result: `test failure = success` → exit 1; all success → exit 0.
The scratch worktree was then removed (`git worktree remove --force`); the
change never touched ci/speed.

## 8. Left open / notes

- A regression test for the single-flight read was **not** added, because
  the prompt requires identical collected ids. Recommended next: a test that
  runs `pages_of` from 3 threads with a counting fake `read_document` and
  asserts one call.
- Pre-existing, not changed: `pages_of` keeps one file at a time
  (`_CACHE.clear()`), so in production two files read concurrently
  (DOCUMENT_CONCURRENCY applies to files too) evict each other's perception.
  That's a production memory/speed trade-off to decide separately.
- Production could also benefit from `OMP_THREAD_LIMIT=1` (it runs
  Tesseracts in parallel the same way). It's not set in Dockerfile.backend;
  that would be a product change and was left alone.
- The first jump (≈20 → 31-38 min, 50f9712..091673e) wasn't analysed;
  the fix above targets the scan tests that dominate both jumps.
- The baseline run was in progress when the engine fix was written to disk.
  Already-imported modules were not affected; a test that starts a fresh
  interpreter could have loaded the new file. That doesn't change the
  conclusions (the CI numbers are from GitHub, the A/B numbers from separate
  checkouts).
- Tools installed for the measurement: `tesseract-ocr`, `tesseract-ocr-eng`,
  `tesseract-ocr-osd`, `poppler-utils` and `python3-venv` in the local WSL
  Ubuntu (as root via `wsl -u root`), plus `~/ci_speed` (clones, venvs,
  actionlint). Remove with `rm -rf ~/ci_speed` and `apt-get remove` if not
  wanted.
