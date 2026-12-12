# FIX CI RED - report (branch `fix/ci-red`, from 3ed1054)

CI run 48942140843 failed 5 tests. No live model call was made (Gemini USD 0).
Nothing was pushed, merged or deployed.

| # | test | outcome | commit |
|---|---|---|---|
| 1 | `tests/http/test_t21_p7_template_job_switch.py::test_the_job_asked_no_live_question_and_missed_none` | FIXED (test) | 8296843 |
| 2 | `tests/test_run_c_review_boxes.py::test_a_value_printed_twice_is_boxed_near_its_row_and_said_ambiguous`, `::test_every_located_value_on_the_content_page_gets_a_box` | FIXED (test, with page evidence) | be834e0 |
| 3 | `tests/test_t6_glued_cells.py::test_label_and_figure_are_two_cells` | FIXED (engine) | 17bf4b0 |
| 4 | `tests/test_t6_stage_b.py::test_right_block_ends_on_the_last_column_and_shares_rows` | FIXED (engine, same rule as 3) | 17bf4b0 |

## Item 1 - FIXED (test)

Cause: not a render failure seen by the test. The CI runner renders page images
differently from the recording machine, but the cache has an alias index, so the
preflight does NOT raise; native-text requests are served by ALIAS and counted in
`LLMCache.stats["alias_hits"]`. The test counted `stats["hits"]` only, so it read
`(0, 0)`. Reproduced locally with `DOCAGENT_REPLAY_ALIAS_ONLY=1` (exactly
`AssertionError: (0, 0)`).

Fix: count `hits + alias_hits` (every recorded answer served). Still asserted: no
live call, no miss, `asked3 == asked1 > 0`. The module now carries
`pytestmark = pytest.mark.replay`, the declaration `tests/conftest.py` uses, so
under `DOCAGENT_REPLAY_ENV=skip` a `ReplayEnvironmentError` becomes a named skip.

Local: 8 passed (normal replay), 8 passed (`DOCAGENT_REPLAY_ALIAS_ONLY=1`).

## Item 2 - FIXED (test), case (a): an engine rule changed on purpose

Both FAILED locally on this branch before the change.
First commit: `e08f287` (RUN T21 N2, owner decision: text a page holds but does
not show is not read; `text_layer.py`). Shown by reading the same file with
`tests/harness/all_glyphs.every_glyph_read` (the N2 switch off): the premises
return. Not the replay cache: this test writes its model answer from the page's
own text layer and makes no model call.

Page evidence: `HTR-043235.pdf` page 3 rendered (80 dpi). The page SHOWS a
"How to read your statement" page whose only transaction rows are
`05/10/13 Overdraft fee - 35.00` and `05/10/13 Safety Deposit Box Fee - 30.00`
(total `- 65.00`), each printed once. The 07/xx/12 rows (some printed twice) and
the overlay words interleaved into them ("See sample statement below ...") are
hidden layers under the drawn page. So today's reading is correct by the owner's
rule; the premises (a quote cleaner than its printed line; an amount printed
twice) no longer exist on the visible page.

Fix: the tests are about the review LOCATOR on interleaved/duplicated lines, so
the module fixture reads the file with every glyph (the helper's stated purpose:
mechanism tests that predate N2). New test
`test_n2_page_three_shows_two_fee_rows_each_once` pins today's reading. No
document needs re-recording. Local: 6 passed.

## Items 3 and 4 - FIXED (engine)

Both FAILED locally on this branch. Bisect (first-parent commits touching
`backend/engine`, each test run against that commit's `backend/engine` via
`tools/_ci_red_bisect.py --search`): both first fail at **`266cc80`** (RUN T21
run 53, the "ladder" in `structure_engine._stack_columns`: a label cut at a pair
mark whose left edge no other line shares goes on a row of its own).

Page evidence: each case is ONE printed line, a single text run:
`Cuenta 55019387 · Oficina 0049-1500` (item 3) and
`Conta 9081726354 · Agencia 0042` (item 4). The ladder lifted `Oficina` /
`Agencia` (role label, after a label/value pair) onto a new row, giving two rows
for one printed line, which breaks the one-row rule (T6 R2: a line of pairs joined
by a separator mark is one pair per two cells). In item 4 the extra row also left
`Rua Nova 10` in column 2 of 4 instead of on the last column. So this was a
regression (case b), not a test to update.

Engine fix (`structure_engine._stack_once`, `pair_line_cut`): a LABEL cut at a
pair mark whose previous piece on the line is a label's value separates two
label/value pairs, a line of pairs, and is not lifted. The ladder still lifts
a label cut from a TEXT (`<mail> | EIN: <id>`), the case it was made for (its 3
tests pass). New unit test `test_cut_label_after_a_pair_stays_on_its_line`
fails on 3ed1054's engine and passes now. Output after the fix:
item 3 row `Cuenta | 55019387 | Oficina | 0049-1500`; item 4 row
`Conta | 9081726354 | Agencia | 0042`, `Rua Nova 10` on column 3 of 4.

Gates:
- `tools/no_probe_names.py`: clean.
- 40-document sample (`tools/t20_dev_build.py --changed-only`), built before
  (3ed1054's `structure_engine.py`) and after: 80 workbooks (Organized + As
  Printed), 0 failed both times. `tools/golden_diff.py before after`: 16,802 cells,
  **0 differences in 0 workbooks**. `tools/t21_no_loss.py`: 80 compared, 0 with a
  difference. With every workbook cell-for-cell equal, no fidelity invariant can
  change, so the separate `fidelity_check` count was not run (it would read the
  same workbooks). The 40 source files were copied read-only from
  `E:\docagent-integration` into this worktree's git-ignored folders.
- Template download / Download Excel: no writer on that path imports
  `structure_engine` (grep of `app/services/excel_slot|excel_legacy|excel_cells`,
  `slot_extractor`, `extractor`, `shape_inference`), so it stays byte-identical
  by construction. Same argument as T21 runs 53/57. The replay golden was not run.
- Tests: glued cells, stage B, pair marks, t1_structure, fidelity_invariants,
  t21_new_invariants, organized_layout, t_organized_tables: 125 passed, 5 skipped
  (local_docs absent). `-k "t21_p3 or t21_p4 or t21_p5 or stack or ladder"`: 262 passed.

## Commands run

All from `E:\docagent-ci` with `backend\.venv\Scripts\python.exe` (`py` below).
The scratch helpers `tools/_ci_red_*.py` are left untracked and were not committed.

```
py -m pytest <the 4 failing files> -q                      # before: 4 failed (item 1 passes locally)
py tools/_ci_red_alias_only.py tests/http/test_t21_p7_template_job_switch.py   # item 1 reproduced: (0, 0)
py -m tools._ci_red_probe_htr --all                         # item 2: page 3 text, shown vs every glyph
py -m tools._ci_red_render tests/test_pdfs/round2/HTR-043235.pdf 3 storage/ci_red_htr_p3.png 80
py -m tools._ci_red_bisect tests.test_t6_glued_cells test_label_and_figure_are_two_cells --search 49dbb1d HEAD
py -m tools._ci_red_bisect tests.test_t6_stage_b test_right_block_ends_on_the_last_column_and_shares_rows --search 54397ca HEAD
py -m tools._ci_red_ladder_probe                            # what the ladder lifts, grids
py tools/no_probe_names.py
py tools/_ci_red_copy_sample.py                             # 40 sample sources, read from E:\docagent-integration
py tools/t20_dev_build.py --changed-only backend/engine/structure_engine.py --out storage/ci_red_after
py tools/t20_dev_build.py --changed-only backend/engine/structure_engine.py --out storage/ci_red_before   # HEAD engine
py tools/t21_no_loss.py storage/ci_red_before storage/ci_red_after
py tools/golden_diff.py storage/ci_red_before storage/ci_red_after --max 0
```

## Final run of the 5 tests

```
tests/http/test_t21_p7_template_job_switch.py::test_the_job_asked_no_live_question_and_missed_none PASSED
tests/test_run_c_review_boxes.py::test_a_value_printed_twice_is_boxed_near_its_row_and_said_ambiguous PASSED
tests/test_run_c_review_boxes.py::test_every_located_value_on_the_content_page_gets_a_box PASSED
tests/test_t6_glued_cells.py::test_label_and_figure_are_two_cells PASSED
tests/test_t6_stage_b.py::test_right_block_ends_on_the_last_column_and_shares_rows PASSED
5 passed in 28.98s
item 1 under DOCAGENT_REPLAY_ALIAS_ONLY=1 (what CI does): 1 passed
```

The full backend suite was not run locally (per the brief); CI runs it.

## Push command for the owner

```
git push origin fix/ci-red
```
