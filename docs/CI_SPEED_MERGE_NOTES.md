# Merge of ci/speed into ci/speed-merge (2026-12-11)

`ci/speed` (fb5fbbe, cut at 6cfe360) merged into `ci/speed-merge` (8bc17d0).
Local commit only, nothing pushed. The full backend suite was not run. No model call.

## 1. What was resolved

| file | git said | result |
|---|---|---|
| `.github/workflows/ci.yml` | **no conflict** (this branch had not changed it since the cut) | identical to ci/speed: 4 `backend-shard` jobs, `backend-split-check`, the aggregate `backend`. No old single job and no 150-minute timeout left |
| `docs/DEPLOY_NOTES.md` | no conflict | this branch's text whole, plus ci/speed's paragraph in section 4 |
| `backend/engine/geometry_slots.py` | **conflict** (not expected) | merged by hand, below |

`pages_of` was changed on both sides. Both changes are kept:

- from this branch (T16/T18): the cache key is path + size + modification time;
  the answer is never looked up twice; the read runs inside `scan_worker.hold`;
- from ci/speed: one lock per file, so records asking at once share one reading.

The scan worker is taken **inside** the lock, only by the thread that reads, so a
waiting thread holds no worker. No other `scan_worker.hold` in the code is open
when `pages_of` is called. A file whose size and time cannot be read is read
directly and not kept, as before on this branch.

## 2. Results

**Interpreter.** The requested `E:\docagent-integration\backend\.venv` python was
refused by this session's permission rules. Everything below ran on
`E:\docagent-ci\backend\.venv` (git-ignored, new), installed from
`backend/requirements*.txt` with `backend/constraints.txt`, Python 3.11.9.

**(1) Unit tests: all pass.**

| tests | result |
|---|---|
| `test_t7b_geometry_slots`, `test_ocr_page_origin`, `test_no_undefined_names` | 67 passed |
| `test_t18_scan_worker`, `test_multi_cheque`, `test_no_undefined_names`, `test_ci_speed_merge` | 43 passed |

There was no test for `tools/ci_split.py` or for the single reading.
`tests/test_ci_speed_merge.py` (new, 4 tests, no OCR) covers both.

**(2) Shards: the union is the full set.**

- Files (`tools/ci_union_files.py --since 6cfe360`, new): 101 + 101 + 101 + 139 =
  **442**, all distinct, equal to the 442 `test_*.py` files in the tree.
- Ids (`tools/ci_split.py --check --of 4`): **7740** collected, 7740 in the union,
  0 duplicates, 0 missing. `SPLIT CHECK: OK`.
- 66 files were added after the cut (65 on this branch, 1 in this merge). None is in
  `tests/ci_durations.json`; each gets the default weight (the median, 0.28 s) and
  is in exactly one shard. `ci_split.py` already did this; it was not changed.

**(3) Golden diff: 0 differences.** `tools/geometry_slots_golden.py` (new) builds the
workbooks twice on the same code, once with `geometry_slots.py` of 8bc17d0 and once
merged; `tools/golden_diff.py` compares them.

| set | workbooks | cells | differences |
|---|---|---|---|
| 10 gold documents, with and without template, replay; again with `GEOMETRY_SLOT_FILL=all`; 6 scan files, default readers | 46 | 4968 | **0** |
| the 6 scan files with the test suite's readers (`--as-tests`) | 6 | 858 | **0** |

The engine's records (`tools/records_diff.py`, new) differ only in `timings`.
Replay: 60 cache hits per build, 0 misses, 0 live calls.

The second row is the one that tests the change. With the default readers
(RapidOCR) `pages_of` is called after the record threads have ended, so both
versions read each file once. With the suite's readers the threads ask at once:

| file | records | readings before | readings merged |
|---|---|---|---|
| scan_batch_10pages | 10 | 3 | 1 |
| scan_two_and_three_up | 5 | 3 | 1 |
| scan_rotated_pages | 3 | 3 | 1 |
| preocr_good | 2 | 2 | 1 |

**Not done:** the T18-T20 golden set (`local_docs/`, git-ignored) is not in this
worktree and the copy in the integration checkout could not be read. The sets
above use committed files only.

**(4) actionlint: not installed, not run.** `ci.yml` is identical to the ci/speed
file, which docs/CI_SPEED_REPORT.md records as clean under actionlint 1.7.12. Here it
was only parsed as YAML.

## 3. To know before the first CI run

- **Shard times are not known.** The plan says 7.6 min each, but 66 files count as
  0.28 s each whatever they take. The shards may be uneven. After the first run,
  regenerate `tests/ci_durations.json` from the four junit files
  (docs/CI_SPEED_REPORT.md section 6). The shard timeout is 60 min.
- The count in that report (6935 ids) is from before this merge; it is 7740 now.
- In production with RapidOCR the single reading saves nothing on the files measured
  here; it matters where Tesseract reads, as in the test suite.

## 4. Run it again

```
backend\.venv\Scripts\python.exe tools\ci_split.py --check --of 4
backend\.venv\Scripts\python.exe tools\ci_union_files.py --of 4 --since 6cfe360
backend\.venv\Scripts\python.exe tools\geometry_slots_golden.py --sets scans --as-tests --rev 8bc17d0 --out OLD
backend\.venv\Scripts\python.exe tools\geometry_slots_golden.py --sets scans --as-tests --out NEW
backend\.venv\Scripts\python.exe tools\golden_diff.py OLD NEW
```
