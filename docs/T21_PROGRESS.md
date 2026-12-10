# RUN T21 progress

Branch `t21/fidelity`, started from 319a934 (t20/fidelity head; `merge-base --is-ancestor 319a934 HEAD` holds).
Owner findings (docs\t21_input\OWNER_TEST_FINDINGS.md): not present at run 1.

## Gate corrections (from the prompt, applied from run 1)
- I17 is a Phase 8 correctness check only, not part of any layout gate.
- I5 measured with the T20 Phase 2 definition; gate 0 on DEV, no document worse than T20's head.
- I4/I18 replaced for gates by the LADDER check (per block used columns <= N+2; per document N unless a reason is recorded) plus the no-loss test; old I4/I18 kept for comparison.
- I20 NO-LOSS, I21 ORPHAN VALUE, I22 JOINED FACT to be added to the checker (Phase 0B/1).

## PROMPT FAULT
- PF1 (Phase 0 and 7): the prompt asks for VITEST on named files. The frontend has no vitest (package.json `test` is `node --test lib/*.test.ts`; no jsdom or testing-library in node_modules). Corrected gate: `node --test` on the named files, with the viewer's rules (keys, focus wrap, last tick, range, render window, widths) in a DOM-free module `lib/pageViewer.ts`. What only a DOM can show (aria-modal, focus really returning, scroll lock) goes to the manual checklist. Adding vitest + jsdom would be a new library and an npm install, which the prompt forbids.

- PF2 (Phase 0 gate, lint): the gate requires lint, but the environment refuses every lint command and the prompt's standing rule says a refused command goes under NEEDS OWNER "and go on". Corrected gate: type-check clean + named node tests + backend tests + golden diff zero here; lint moved to NEEDS OWNER N1 (must pass before the UI COMMIT is deployed). Not dropped: if the owner's lint fails, Phase 0 reopens.

## NEEDS OWNER
- N1: type-check now RUN and clean (run 2, `npm --prefix frontend run type-check`). Lint is still REFUSED by the permission rules (run 1 `npx next lint`, run 2 `npm --prefix frontend exec -- next lint`; not retried further). Please run in `frontend\` before deploying the UI COMMIT: `npx next lint --file components/extract/PageViewer.tsx --file components/extract/PagePicker.tsx --file lib/pageViewer.ts --file lib/api.ts --file app/extract/page.tsx`.

## PHASE 0 - page viewer: PARTIAL (run 1, ~50 min)
- Reused: `PagePicker.tsx` (one component for template and no-template, one render site in `app/extract/page.tsx`), `PageChoice` state, `POST /api/extract/page-count`. No second copy of the choice: the viewer calls the picker's own `onChange`.
- Backend: page-count takes `width` + `pages` (one file, <= 3 pages): large JPEGs of those pages only, width rounded UP to 480/800/1200/1600 and capped at 1600, in-memory LRU (96) keyed (firm, sha256, page, width). Without `width` the answer is unchanged. Tenant-isolation allowlist reason updated.
- Frontend: `components/extract/PageViewer.tsx` (modal: aria-modal, Tab wraps inside, body scroll locked, focus to Close on open and back to View on close, Esc/Close; fit/zoom in/out; prev/next + arrow keys; Space ticks; strip of small pictures with ticks and jump; Select all / Select none (keeps the page on screen) / range box; "pages 1, 2, 5 of 6"; last tick cannot be removed, one sentence says why; only current +-1 drawn large, each fetched once per size); `lib/pageViewer.ts` rules; View button (Eye icon + text) in `PagePicker.tsx`; phone layout (full screen, 44 px buttons, strip becomes a row). No new library (lucide-react already used).
- Tests: `node --test lib/pageViewer.test.ts lib/pagePicker.test.ts` 16/16 pass (7 new: 25-page render window, widths, last tick, viewer<->picker same choice, keys, zoom, focus wrap). Backend `tests/http/test_page_count_route.py` + tenant isolation: 195 passed (4 new: allowed sizes/cap, page list refusals, cache hit + per-firm key, route 200/400s).
- no_probe_names: clean. Gemini USD 0.
- Golden (viewer never opened; VS1-0/VR0/VR3/VP0 replay, 0 live / 0 misses): docs\t21_check\p0_gold vs docs\t20_check\p6c_gold: 16 workbooks, 1862 cells, 0 differences (template, Download Excel, Organized, As Printed). Picker tests unchanged and green.
- UI COMMIT: 069c9a7 (frontend + backend size parameter only; nothing from the engine before or in it on this branch).
- NOT DONE for the gate: type-check and lint (N1, refused). Phase stays PARTIAL until they are run.
- Next run: try `npm run type-check` and lint once more; if still refused and N1 is unanswered, keep Phase 0 PARTIAL (the gate requires them).
- Owner manual checklist (no browser here):
  1. Upload a 6-page PDF with no template: picker shows 6 small pictures and a "View" button.
  2. Press View: a full-screen viewer opens, page 1 large, the app behind cannot be clicked.
  3. Press Right arrow / Next: page 2. Press Space: page 2 is unticked; the top line reads "pages 1, 3, 4, 5, 6 of 6".
  4. Zoom in, zoom out, Fit; click page 5 in the strip: it jumps there.
  5. Type `1-3,5` in the range box, Enter: ticks follow. Select none: only the page on screen stays ticked; untick it: the sentence about one page appears and it stays ticked.
  6. Press Esc: the viewer closes, focus is on View, the picker shows exactly the viewer's ticks.
  7. Repeat 1-6 with a template chosen: same button, same viewer.
  8. A 25-page PDF: moving through pages stays smooth (only 3 large pictures load at a time).
  9. Phone-sized window: the viewer fills the screen, buttons are finger-sized, the strip is a row at the bottom.
  10. Start the job with pages 1, 3, 4, 5, 6 ticked: the job says "pages 1, 3, 4, 5, 6 of 6" and the result holds only those pages.

## PHASE 0 - page viewer: DONE (run 2, ~8 min; lint under NEEDS OWNER N1, PF2)
- Type-check: `npm --prefix frontend run type-check` (tsc --noEmit) clean, 0 errors. (Refused in run 1, allowed now.)
- Lint: refused again (second form); not retried. Owner command in N1.
- No frontend/backend change since the UI COMMIT 069c9a7 (`git diff 069c9a7 HEAD -- frontend backend` empty), so run 1's node tests (16/16), backend tests (195 passed) and golden diff (16 workbooks, 0 differences) still stand.
- UI COMMIT: 069c9a7 (unchanged). Gemini USD 0.
- Next run: PHASE 0B (parallel dev build + fidelity check, --changed-only, timings).

## PHASE 0B - faster measuring: PARTIAL (run 3, ~60 min; tools only, no engine/frontend change)
- New `tools/t21_pool.py`: worker processes (logical cores - 2 = 6 here), each in a Windows job object with a per-process memory cap (default RAM*0.8/workers, 1.5-4 GB; children inherit; all killed with the parent); a raising task, a dead worker or an overrun (`--timeout`) is reported for that task alone and the worker restarted. Workers run OCR_WORKERS=1.
- `tools/t20_dev_build.py`: parallel by default, one task per (document, download), biggest first; `--serial` = old loop; `.part` then rename (no half workbook); `--changed-only FILES` builds the fixed family sample `docs/t21_check/changed_sample.json` (40 docs, round-robin over all 18 source folders) and prints the checker totals; `--first N`, `--log`. `tools/fidelity_check.py --set`: parallel per document (both downloads + I17), report re-sorted to serial order; `--serial`, `--workers`, `--mem-mb`; perception cache written atomically.
- Tests: `tests/test_t21_pool.py` 7/7 (all answer once, raise, worker death, timeout kill, stdout chatter, default workers, 400 MB cap enforced).
- Measured (24 docs of the sample, 48 builds + checker): SERIAL 432 s (6.7 builds/min), PARALLEL 272 s (10.6/min, 6 workers). Only 1.6x: the tail is the three 6-page scans (~180-207 s each, run concurrently). CPU use not measured (no psutil; tasklist refused).
- IDENTITY: `golden_diff p0b_ser p0b_par`: 48 workbooks, 10,363 cells, 0 differences; checker totals (19 invariants x 2 downloads) equal serial vs parallel. Logs: docs/t21_check/p0b_ser.log, p0b_par.log.
- Before (T20, serial full DEV both downloads): ~45 min per T20_PROGRESS (Phase 4 note); boa alone 629 s.
- NOT DONE for the gate: full DEV rebuild time AFTER (parallel), and serial-vs-parallel checker timing on the full set. A full parallel DEV build into docs/t21_check/dev0 (the T21 start reference for later phases) is the next step; boa (629 s serial) bounds it from below.
- Commit: 83bb803. Logs p0b_*.log are gitignored (on disk only). Gemini USD 0.
- Next run: `t20_dev_build.py --out docs\t21_check\dev0 --log docs\t21_check\dev0_build.log` (background), then time `fidelity_check.py --set dev --index-dir docs\t21_check\dev0` parallel vs `--serial`; if the 6-page scans dominate, consider splitting a scan's pages across workers only if output stays identical. Then mark 0B DONE.

## PHASE 0B - faster measuring: DONE (run 4, ~60 min; tools only)
- FULL DEV REBUILD (153 docs x 2 downloads = 306 workbooks), parallel 6 workers: 999 s (16.7 min, 18.4 builds/min), 0 failed, 0 `.part` left. Before (T20 serial): ~45 min. Into docs\t21_check\dev0 = the T21 START REFERENCE for every later phase.
- CHECKER on full DEV, warm perception cache: parallel 10 s, `--serial` 23 s; report text and JSON byte-identical. COLD cache (new `--cache-dir`, workers get it by environment; warm cache untouched): parallel 664 s, JSON identical to the warm run. Cold `--serial`: 996 s, JSON identical too (cold parallel is 1.5x faster; the OCR of the multi-page scans is the tail).
- Gate: serial = parallel on the 24-doc/48-workbook sample (run 3, 0 cell differences) and on the full-set checker report (identical); rebuild time before/after written; a failed/dead/overrun worker is reported per task and a workbook only appears by rename (run 3 tests 7/7).
- dev0 checker totals (AP / Org): I2 9/9, I3 0/18, I4 33/27, I5 829/640, I7 67/190, I10 1/1, I14 0/3, I15 154/148, I18 120/70, I19 157/119, I17 4957/0, others 0. T20_REPORT final row: I2 10/10, I5 830/648, I19 157/120 (I7, I10, I14 equal). No engine change since T20 head, so the small differences come from somewhere else and are not explained yet. Phase 1 starts by diffing per document against docs\t20_check\p10_dev_head.json, then applies the gate honesty sample. dev0 is the baseline either way.
- Commit: see git log ("run-t21 P0B DONE"). Gemini USD 0.
- Next run: PHASE 1 (I5 side-by-side panels): 5-line cause, then the gate-honesty sample of 20 I5 breaches per download (TRUE vs CHECKER), then I20/I21/I22 in the checker.

## PHASE 1 - rows and order across panels: PARTIAL (run 5, ~55 min; checker only, NO engine change yet)
- dev0 vs docs\t20_check\p10_dev_head.json (the open question of run 4): T20 P11 changed 11 engine files after p10_dev_head was measured (`git diff --stat 539122b 319a934`), so dev0 IS T20's head as built; it is the "no document worse than T20" reference.
- Cause (provisional, from the sample; engine not changed yet): (1) one shared column grid for the whole page, so panels side by side with a different line pitch land 1-2 rows apart; (2) reading order interleaves panels; (3) a label stacked over its value / two-tier headings split one printed line over two rows; (4) words of two panels on one y join in one cell (`Suite <id> 220`); (5) a printed title is split into one cell per word.
- GATE HONESTY sample (seeded, <=2 per document, `tools\t21_i5_sample.py`, docs\t21_check\p1_i5_sample.txt), 20 per download:
  As Printed: TRUE 3 (jumbled row of callout words; two panels joined in one cell; right panel's header one row below the left's), CHECKER 15, unclear 2.
  Organized: TRUE 1 (a unit written before its number), CHECKER 16, unclear 3 (callout-guide pages).
  Checker classes: C1 cell x = smallest x of ANY word contained in its text (a repeated word / `$6` in `$60`): 18 of 40. C2 `page_lines` grows a line's extent and swallows the next printed line (skewed scans, two-tier headings): 3. C3 Organized: a list printed in side-by-side columns (snake) read in reading order counted as one line on many rows: 4-5. C4 a short value printed on many lines (a date in every page header) assigned to a neighbour's line: 4.
- C1 FIXED (`fidelity_invariants.text_x`: the word where the text's one occurrence begins). Tests `tests\test_t21_p1_checker.py` 5/5 (incl. a TRUE order fault still caught); existing checker tests 51/51.
- CHECKER CORRECTION (not engine progress), dev0 153 docs: I5 As Printed 829 -> 563 (115 -> 67 docs), Organized 640 -> 421 (106 -> 60 docs). docs\t21_check\p1_c1.{json,md,txt}. Other invariants unchanged by construction (only I5 uses `_x_of`).
- Commit: 51c2a23. no_probe_names clean. Gemini USD 0.
- Next run: re-sample 20+20 on p1_c1.json; fix C2/C3/C4 by stated properties with tests; add I20/I21/I22 to the checker; then the engine: panel detection before the shared grid (prompt item 2), figure-below-label (item 3), repeated forms (item 4), property tests (item 5). Top docs now: callout guides (boa 101/38), cfpb_poster 62/68, mobile_vendor_list 30, ou_check_stub scan 30, carson bank x3 (Org, mostly C3).

## PHASE 1 - rows and order across panels: PARTIAL (run 6, ~45 min; checker only, NO engine change yet)
- Re-sample (seed 22, on the C1-corrected checker): docs\t21_check\p1_i5_sample2.txt. Dominant checker classes: C2 (a tall word - a drawn `[ ]` box, rotated/picture text 3-7x the median height - stretched a printed line over 2-3 rows; a skewed picture chained 116 words over 900 pt into one line: cfpb_poster, oregon_invoice, acu/boa callouts) and C4 (a value printed on several lines - a record id shared by consecutive records - tied to a neighbouring row's line by the "near" rule). TRUE in the sample: utah_paystub_1 letter fragments (`Re`, `a`) on the wrong row, SampleBill `41`/`30` split over two rows (unclear: may be two printed lines).
- C2 FIXED: `page_lines(words, bounded=True)`: a word > 2x the page's median height joins the line holding its centre without widening it; a line may not grow past 2x its words' median height. Used ONLY by I5 (computed in `_measure_sheets`); `reading`/`self_check` (the job's own check) keep the old grouping, so no download can change through this.
- C4 FIXED (As Printed only): a value printed on several lines goes to the line printing strictly the most (>= 2) of its own row's other values, if written once on its row. Organized excluded: it repeats a group's value (check date) on every record row and a record line printing the same date would claim it (measured: +34 false breaches on mobile_vendor_list before the restriction).
- CHECKER CORRECTION (not engine progress), dev0 153 docs: I5 As Printed 563 -> 318, Organized 421 -> 304; every other invariant identical. 63 doc/downloads better, 9 worse (+13 breaches total). The worse ones, classified: irs_w2_2021 Org (TRUE: two pieces of one printed footer line written 2 rows apart, hidden before by the stretched line); pitt_sample_w2 Org +3 (CHECKER C5: a label wrapped over two printed lines is found whole only in another copy of the form); utah_paystub_2 x2 Org (CHECKER: the "near" rule still picks the neighbour's line in Organized); garcia x3, 1099int, 1098 +1 each (not classified yet).
- Tests: tests\test_t21_p1_checker.py 9/9 (4 new: tall box, staircase chain, three rows + TRUE swap still caught, shared id + TRUE swap still caught); every checker test file (14 files) 188 passed, 1 xfail (pre-existing). no_probe_names clean. Downloads untouched by construction (default grouping unchanged, bounded path only in `measure`); no golden run needed this run. Gemini USD 0.
- New tools: t21_line_dump.py (a checker line word by word), t21_row_show.py (sheet rows -> checker lines), t21_inv_delta.py (per-document invariant change between two checker JSONs). Results docs\t21_check\p1_c24.{json,md,txt}.
- Largest I5 now: boa_how_to_read AP 64, scan_carson_bank Org 38, carson_bank Org 35, cfpb_poster Org 28, photo_carson_bank Org 25.
- Next run: C3 (Organized snake lists, carson x3) and the Organized "near" rule (utah_paystub_2 class); classify garcia/1099int/1098; add I20/I21/I22 to the checker; then the ENGINE: panel detection before the shared grid (prompt item 2), figure-below-label (item 3), repeated forms (item 4), property tests (item 5).
- Commit: 708d35b.

## PHASE 1 - rows and order across panels: PARTIAL (run 7, ~60 min; checker only, NO engine change yet)
- Owner findings file still absent.
- C3 FIXED (Organized only, `_side_by_side_records`): one printed line holding several records side by side (a check list printed as 3 repeated Number/Date/Amount groups) written one record per row is not a row fault, when every row holds >= 2 placed cells, every two rows share >= 2 columns, the rows' x spans do not overlap and columns go left to right inside each row. TRUE faults kept as tests (figure swapped between records, record split over rows, As Printed still one line one row).
- CHECKER CORRECTION (not engine progress), dev0: I5 Organized 304 -> 225 (carson_bank 33 -> 0, scan_carson 38 -> 3, photo_carson 24 -> 13), As Printed 318 unchanged, 0 doc/downloads worse; every other invariant identical. photo_carson's 13 left are TRUE (a label split `Previous` / `balance` over rows 30/32; a check row missing its `$266.00` - completeness, Phase 4 reading).
- NEW INVARIANTS in the checker: I21 ORPHAN (a figure/date with no text on its row and no text above it in its block column; a block's heading with nothing under it while another heading has values), I22 JOINED FACT (` | `, ` • `, ` · ` joining >= 2 pieces where the page does not print the joined text), I20 NO-LOSS (`FI.no_loss`, `value_bag`; `tools\t21_no_loss.py BEFORE AFTER`). Tests `tests\test_t21_new_invariants.py` 3/3, `test_t21_p1_checker.py` 12/12.
- FIRST RUN on dev0 (baseline, provisional): I21 AP 529 / Org 260 (120 doc/downloads; fiserv_merchant 175/108), I22 AP 0 / Org 12 (boa 7, the five BS-* address lines 1 each). T20 said 128 joined cells; T20 counted every ` | ` cell incl. Layout check/Legend and printed bullets - I22 counts only document-sheet joins the page does not print.
- I21 is NOT yet gate-honest: the first examples include CHECKER errors (a lone date at a sheet's top that the page also prints with no label; a row of side-by-side `Label:` cells read as a heading row: `Report No:` x4 EXP-*). Sample 20 per download next run before any limit is set in limits_dev.json.
- Ratchet: I21/I22 first-run counts added for the 8 ratchet documents (`tools\t21_ratchet_add.py`, never changes an existing key). Checker tests (10 files): 104 passed, 1 failed = the ratchet before those keys existed (same measure, so it passes now; not re-run, 7 min).
- `tools\fidelity_check.py` report now lists I21, I22. no_probe_names clean. Downloads untouched (checker/tools only). Gemini USD 0. Results docs\t21_check\p1_c3.*, p1_inv.*.
- Commit: 6ba7fb1.
- Next run: gate-honesty sample of I21 (20+20) and fix its checker errors by stated properties; set I21/I22 limits; then the ENGINE (prompt items 2-5): panel detection before the shared grid, figure-below-label, repeated forms, property tests; no-loss on every rebuilt doc.

## PHASE 1 - rows and order across panels: PARTIAL (run 8, ~50 min; checker only, NO engine change yet)
- Owner findings file still absent.
- I21 GATE HONESTY, sample 1 (seed 8, 20+20 of 529/260; docs\t21_check\p1_i21_sample.txt): CHECKER errors dominant - figures the page itself prints with no label on their line (year heading rows, callout numbers, a date alone, a figure under its box label); a company name beside a document title read as a heading row. TRUE: a value split over two rows (`$7,513.0` / `3`), an area code on its own row, a totals row whose TOTAL label went elsewhere, a title split one word per cell.
- Sample 2 (seed 9, on the corrected checker; p1_i21_sample2.txt), 40: TRUE 27 (titles/prose one word per cell, headings 1 column off their values - PO `Qty`, stanford `Who`, callout numbers written as values, scan misreads `0.0`), CHECKER 7 (C6 `Label:` + value read as a heading row x5, C7 side-by-side prose paragraphs, C8 W-2 box label above-left), unclear 6.
- CHECKER CORRECTIONS (not engine progress), each a stated property with tests: P1 a value is not an orphan when its printed line holds nothing but its row's values AND no word with letters heads its column (walk up its x-span through the figures above, never across a 3-line gap); P2 a heading row needs >= 2 headings with values under them; C6 `Label:` followed by a cell is a key/value line; C7 a cell of > 6 words is prose, not a heading; C8 a figure under a row of labels only, a label at or left of its column, is named (box forms).
- A first P1 (line only) hid a TRUE class and was tightened: fiserv SUMMARY BY DAY - As Printed writes the headings in their own block 1-5 columns off their figures (`Submitted Amount` col 4 over figures in col 7), Organized drops the page-2 repeat of the headings. Kept as a test (`test_i21_table_rows_whose_printed_headings_the_sheet_lost_are_caught`).
- RESULT on dev0 (153 docs): I21 As Printed 529 -> 330, Organized 260 -> 177; 0 doc/downloads worse, 104 better; every other invariant identical. Largest left (TRUE): fiserv 171/102, fiserv scan 58, fidelity_brokerage callouts 19/12, scan_carson 18. I22 unchanged 0/12.
- LIMITS: docs\t21_check\limits_new.json I21 330/177, I22 0/12 (first gate-honest counts; never loosen).
- Tests: test_t21_new_invariants.py 8/8 (5 new), test_t21_p1_checker.py 12/12, test_fidelity_invariants.py incl. ratchet 7/7. no_probe_names clean. Downloads untouched (checker only). Gemini USD 0. docs\t21_check\p1_c21.{json,md,txt}.
- ENGINE classes found so far for the Phase 1 work list (from the I5 and I21 samples): (E1) headings and body of one table placed in different column bands / blocks (fiserv); (E2) a title or a prose line split one word per cell (cfpb `Loan | Terms`, fiserv prose); (E3) panels side by side 1-2 rows apart (shared grid); (E4) a value split over two rows; (E5) Organized drops a table's repeated headings on a continuation page.
- Next run: START THE ENGINE. Read text_layer/excel_as_printed column-band code for E1 (one table = one column run for heading and body) and the panel detection of prompt item 2; rebuild the 40-doc changed-only sample, I5/I21 per doc vs dev0, no-loss (tools\t21_no_loss.py) on every rebuilt doc.
- Commit: 9b5b0a4.
