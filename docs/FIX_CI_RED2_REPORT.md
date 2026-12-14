# FIX CI RED 2 - report (branch `fix/ci-red2`, from d41e4ef)

CI run #103 (commit d41e4ef) failed 4 tests. All 4 reproduced locally first.
No live model call (Gemini USD 0), no re-record, nothing pushed or deployed.

| item | cause (commit or switch) | fix (engine/test) | proof |
|---|---|---|---|
| 1 `test_s3a_party_fit` x2 (ERROR) | **e08f287** (N2, hidden text not read) changed the ENGIE prompt. That commit wrapped `test_round2_I1`'s replay of `run9_engie_BR4` in `every_glyph_read` but missed this file. Locally: CacheMiss. On CI: the render preflight fails, the changed request has no alias, so `ReplayEnvironmentError` in an UNMARKED test = ERROR | **test** (aef4b93): the fixture replays with `every_glyph_read()` (the recorded prompt), and the 2 ENGIE tests carry `@pytest.mark.replay`. Assertions unchanged. No re-record needed | 10 passed (exact key); 10 passed under `DOCAGENT_REPLAY_ALIAS_ONLY=1`; 10 passed under a simulated CI render mismatch + `DOCAGENT_REPLAY_ENV=skip` (`tools/_ci_red2_render_mismatch.py`), where d41e4ef's file gives exactly CI's 2 ERRORs |
| 2 `test_t21_p1_sentences::test_a_scanned_word_is_not_moved_to_the_line_beside_it` | switch **BESIDE_LEVEL_BOX** (ON at **af099ad**, run 91; bisect first bad af099ad, 184e0c1 good; switch off: passes). It moved `Alder`, a word set exactly in its own line's height (shares 1.0 of it) and only 0.55 of the line beside it, to that line, so the stray word after it could not follow | **engine** (26163a7) `perception._beside_their_words`, new switch `BESIDE_LEVEL_EVEN` ON: a word moves by its box only when it shares at least as much of the other line's height as of its own ("height cannot say which", as the rule states). Run 90's case (SampleBill's 13 pt `14`: 0.87 vs 0.85) still joins | new `test_word_set_in_its_own_lines_height_stays` (with switch-off reproduction); beside_level_box 10, sentences 13 passed; SampleBill's 214 perception lines identical with and without the correction (and still differ from LEVEL_BOX off, so the rule still fires) |
| 3 `test_t15_l2_indent::test_label_and_value_side_by_side_stay_two_columns` | commit **708eb5f** (run 76, `colon_prefix` / COLON_PREFIX: `Less: Accum. Depreciation  $118,800` one label; bisect first bad 708eb5f, 612112b good). Page geometry: on T15's page, `Accumulated depreciation` starts at the items' indent edge, where 7 other lines start (gap 0.61 type size). On the real pages the rule was made for (BS-2023-YE, BS-2024-PROJ-YE, BS-2024-Q1, BS-2024-Q2, tcnj), the words follow at a word space (0.28 size), with 0 other lines starting there | **engine** (b7593f5 + d9b5d72) `structure_engine.colon_prefix` takes the page's line starts (new `line_starts`); new switch `COLON_PREFIX_EDGE` ON: words after the colon that start where >= 2 other lines start keep the pair. Both callers (As Printed `page_cells`, Organized `_kv_rows`) pass them | 3 new unit tests in `test_t21_7b_colon_prefix.py` (the column-edge one ERRORs on d41e4ef's engine, passes now); t15_l2_indent 4/4; the 4 BS still read `Less: Accum. Depreciation` in ONE cell in both downloads |

Both engine fixes are corrections. No 7B switch was turned OFF.

## Proof common to items 2 and 3

- 40-document sample (`t20_dev_build --changed-only`, both downloads). Before =
  the 2 new switches False (= d41e4ef). After = ON. 80 + 80 built, 0 failed.
  `golden_diff`: 16,767 cells, **0 differences**. `t21_no_loss`: 0 with a
  difference. `fidelity_check` counts identical (I4 10/4, I5 6/2, I18 22/14,
  I21 2/6, I22 0/0).
- Full DEV Organized (153 documents), switches off vs on: `t21_dir_cmp`
  `{'same': 153}`, `golden_diff` 23,527 cells, 0 differences. Off is
  d41e4ef's code, i.e. dev132's (runs 107-109 changed no engine). So the 7B
  result (152 of 153 identical to dev131, garcia only) holds unchanged.
- Fidelity vs the baseline (Org dev132, AP dev121m, checker r108_c29n):
  unchanged by construction. Every rebuilt workbook is cell-identical to
  HEAD's, so no checker count can move. I did not re-run the full checker
  against cache26, which is not in this worktree.
- Golden (perception is imported on the template path): replay of the
  12-document sample (`r54_gold_rx`, `t21_gold_parts`), 37 hits, 0 misses,
  0 live. Template download + Download Excel vs
  `docs/t20_golden/base/v2`: 24 workbooks, 3,035 cells, **0 differences**. The
  tool's other 136 "differences" are workbooks outside the sample ("only in
  OLD"), as in runs 72/76.
- Module families (86 files: structure, panels, sentences, indent, scans,
  stack, colon, beside, as printed, layout, pair marks, ladder, organized,
  t15/t20 + s3a): 1031 passed, 40 skipped, 4 xfailed. It also found one
  failure from my first version: `test_t21_p3_pair_marks::test_kv_row_leaves_out_a_repeated_counter_and_its_mark_keeps_the_rest`
  (KeyError `x0` on a synthetic line without `x0`). Fixed in d9b5d72 (line
  start falls back to the line's leftmost word). The file then passed 40/40.
  - `test_s2_organized_v2::test_real_corpus_every_figure_on_a_laid_out_page_reaches_a_cell`
    was deselected. It is environmental: it needs >= 30 real corpus PDFs, and
    this worktree holds only the copied sample (23 laid out). On CI the folder
    is absent and it skips. Its real check ran by hand: 23 laid out, **0
    figures lost**.
- `tools/no_probe_names.py`: clean.

## Final run

```
4 CI tests (normal replay): 4 passed
s3a_party_fit + t21_p1_sentences + t15_l2_indent under simulated CI render mismatch, REPLAY_ENV=skip: 28 passed
```

## Switches changed

- NEW `perception.BESIDE_LEVEL_EVEN = True` (narrows BESIDE_LEVEL_BOX, which stays ON).
- NEW `structure_engine.COLON_PREFIX_EDGE = True` (+ `COLON_EDGE_LINES = 2`,
  `COLON_EDGE_TOL = 1.0`). Narrows COLON_PREFIX, which stays ON.
- No existing switch was turned off.

## Left

- Nothing of the 4 items.
- Not committed (scratch, untracked): `tools/_ci_red2_*.py`. Sources copied
  read-only from `E:\docagent-integration` into git-ignored folders:
  the 57 DEV PDFs, `local_docs/blindset_v2`, `local_docs/blindset_cache`.

Commits: aef4b93 (item 1), 26163a7 (item 2), b7593f5 + d9b5d72 (item 3), and the
commit holding this report. Not pushed. The owner's push command:
`git push origin fix/ci-red2`.
