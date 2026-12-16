# T23 PROGRESS (branch t23/reader-parity)

## Run 1 - R1 READER LINE BOXES - PARTIAL (run 1 of 3); trace + measurement only, no engine change

No model call, nothing pushed, held-out not opened. About 60 minutes. All three switches stay OFF; every download is identical to T22 final.

Baseline twin totals (ratchet = T22 final, all switches OFF): Organized structure **2,435**, As Printed **2,434**.

### 1. Each switch ON alone, frozen twins today (`docs/t23_check/r1_sg_on.*`, `r1_lev_on.*`)

| switch ON | Organized structure | As Printed structure | pairs better | pairs worse |
|---|---|---|---|---|
| none (ratchet) | 2,435 | 2,434 | - | - |
| `SECTION_GAP` | 2,435 | **2,501 (+67)** | bancofcal_xyz AP 50 -> 1, scan_utep AP 124 -> 120 | isu AP 124 -> 169, photo_carson AP 532 -> 571, unm AP 113 -> 139, scan_carson AP 507 -> 513, photo_utep AP 124 -> 128 |
| `LEVEL_ODD_BOXES` | **2,426 (-9)** | **2,402 (-32)** | garcia AP 129 -> 73, fiserv 116 -> 106 / 108 -> 105, photo_carson Org 482 -> 474, ellis Org 51 -> 50 | photo_carson AP 532 -> 552, scan_utep Org 104 -> 111, isu AP 124 -> 130, scan_carson Org 417 -> 420, ou AP 213 -> 214 |
| `CENTRED_TITLE` | not run (out of time) | | | |

### 2. SECTION_GAP: why twins disagree (traced, property found, not built)

- The bancofcal "scan gets 2 of 4 section rows" from T22 run 15 is NOT a fault with the switch ON. The scan already gets blank rows before `Operations` and `Investing Activities` from the OLD absolute rule (gap > 1.5 sizes), because the reader sizes those 12 pt headings at 7.2 and 9.5 pt. `gaprows.py` counted only rows the switch ADDS, so it looked missing. With ON the pair is 1 structure difference.
- The real cause on isu, unm (and by the same mechanism the others): `_section_gap` divides the extra white by the row's OCR `size` (ink height / 0.7) and by box edges padded by that size. Both are noisy on OCR: the same heading reads 10.6 pt on one member and 12.7 pt on the other. Ratio of extra white to size, digital vs scan member: isu `TAX DATA` 1.17 / 0.94, isu `TOTAL:` 1.33 / 0.88, unm `Employee | UNM ID ...` 1.18 / 0.91, unm `Taxes` 0.84 / 1.08. A threshold of 1.0 sits inside that noise, so each twin opens rows in different places.
- **Baseline pitch agrees between twins** (`local_docs/t22_parity/r1_secdbg.py`): pitch from the row above to this row, digital / scan: unm 24.3 / 24.0 and 18.1 / 18.5; isu 22.6 / 22.8 and 22.1 / 23.6; bancofcal 29.0 / 28.1 and 30.0 / 29.8. The page's ordinary pitch (median): unm 12.5 / 12.4, isu 6.7 / 6.7, bancofcal 13.0 / 13.1. Extra pitch / ordinary pitch: unm `Employee` 0.94 / 0.94, `Taxes` 0.45 / 0.49; isu 2.4 / 2.4; bancofcal `Operations` 1.11, `Financing` 1.23 / 1.15.
- **Property for next run:** a section gap is a baseline pitch that exceeds the page's ordinary pitch by at least K ordinary pitches (room for one more ordinary line). Baselines and pitch do not depend on how the boxes are drawn (ink vs em, padding), so both twins measure the same thing. K must be relative and chosen so the digital evidence rows still qualify (bancofcal `Operations` 1.11, unm `Employee` 0.94): candidate K = 0.9, sensitivity 0.72 / 1.08 owed. This changes which DIGITAL rows get section rows versus T22 run 14's judged list; allowed (switch OFF, D-step gate), every change to be listed by class.

### 3. LEVEL_ODD_BOXES: the isu header fault (T22 run 9 TRUE) traced, not fixed

- `local_docs/t22_parity/r1_levone.py` (levels one word at a time): only two levelled words move cells, each alone moves the same 22 cells (D -> E for the header values, `D15`, `D19`, `D32`, `D33`, `E34` -> `F34`): `Surcus` (the reader's `Status` of `Marital Status:`, box 4.8 pt tall beside `Merital` 7.9 pt on the same printed line) and `Account`. The levelling of `Surcus` is RIGHT: it puts the word on its own printed line.
- `r1_griddiff.py`: the grid solver gets the same cells and returns the same number of column lines; one line moves 240 -> 241 pt. So the column change happens AFTER the solver (a fold or empty-column pass), triggered by a 1 pt shift of one grid line next to a 10 pt micro column (230 / 240). Next: find the pass (`_fold_unsupported_columns` / `_drop_empty_columns`) and the fragile comparison. A 1 pt move of one line must not move 22 cells: that is a layout fragility exposed by a right reading, not a levelling fault.

Gates: no engine change, so gates 1-4 hold by construction (`tests/test_twin_parity` ratchet unchanged).
Generality: nothing built; the SECTION_GAP property above is stated on geometry only (baselines, median pitch). No names in engine code.

PROMPT FAULT: none.

NEXT RUN (R1, run 2 of 3):
1. Build the pitch rule in `as_printed._section_gap` (behind `SECTION_GAP`, OFF): measure pitch from row baselines (min baseline of the row's lines), ordinary = median pitch of the page, blank row when pitch - ordinary >= K * ordinary. Keep the old absolute rule. Unit test on synthetic geometry: two members of one page, one with em boxes and one with ink boxes padded by size, get the same blank rows (fails on the old `_section_gap`). Re-run `frozen_switch.py ... as_printed.SECTION_GAP=True` and the per-pair diff vs the ratchet; then `gaprows.py` on photo_carson (7 vs 1 rows in T22) and isu/unm.
2. LEVEL_ODD_BOXES: find the post-solver pass that moves isu D -> E on a 1 pt grid-line shift and state its property.
3. CENTRED_TITLE: frozen twins with it ON (not run yet).

EYEBALL (all downloads are unchanged today; these are the measurements):
- `docs/t23_check/r1_sg_on.md`: bancofcal_xyz.scan As Printed 1 structure difference with SECTION_GAP ON (50 OFF).
- `python local_docs/t22_parity/r1_secdbg.py isu_paycheck.scan scan` vs `... digital`: the `TAX DATA` row's last column (gap ratio) 0.94 vs 1.17, but the pitch column 22.8 vs 22.6.
- `python local_docs/t22_parity/r1_levone.py isu_paycheck_2ad26438 isu_paycheck.pdf as_printed`: only `Surcus` and `Account` move cells (22 each).
- `docs/t23_check/r1_lev_on.md`: garcia As Printed 129 -> 73 with LEVEL_ODD_BOXES ON.

## Run 2 - R1 READER LINE BOXES - PARTIAL (run 2 of 3); SECTION_GAP rebuilt on baseline pitch (still OFF), LEVEL_ODD_BOXES fault located

No model call, nothing pushed, held-out not opened. About 60 minutes. All three switches stay OFF.

### 1. SECTION_GAP: pitch rule built (`as_printed._section_gap`, `_ordinary_pitch`, `SECTION_GAP_PITCH = 0.9`)
- Rule: a row's baseline = baseline of its first line; ordinary pitch = median baseline-to-baseline pitch of the page (None under 3 pitches); blank row when pitch - ordinary >= 0.9 x ordinary. Old absolute rule (gap > 1.5 sizes) kept. `_ordinary_gap` (white over size) removed; it was used only by the OFF branch.
- Unit tests (`tests/test_t22_d2_gaps_titles.py`): restated in pitch terms; NEW `test_twins_of_one_print_get_the_same_section_rows` (em boxes vs ink boxes padded by a +/-25% noisy size, same baselines): the old rule gives the two members different rows (asserted in the test), the pitch rule gives `[4]` on both. 13 passed. As Printed suites 90 passed; generality 17 passed; `no_probe_names` clean.
- Frozen twins with ON (`docs/t23_check/r1_sgp_on.*`), As Printed structure per changed pair:

| pair | ratchet (OFF) | old rule ON (run 1) | pitch ON |
|---|---|---|---|
| bancofcal_xyz.scan | 50 | 1 | **1** |
| unm_paystub.scan | 113 | 139 | **113** |
| photo_carson_bank_6pg | 532 | 571 | 553 |
| scan_carson_bank_6pg | 507 | 513 | 513 |
| scan_utep_paystub | 124 | 120 | 120 |
| photo_utep_paystub | 124 | 128 | 128 |
| photo_irs_1099nec_ellis | 61 | 61 | 63 |
| isu_paycheck.scan | 124 | 169 | **176** |
| tcnj_financials.scan | 2 | 2 | **34** |
| total | 2,434 | 2,501 | 2,498 |
  Organized unchanged (2,435).
- Why isu/tcnj still differ (`docs/t23_check/r2_*.txt`, `local_docs/t22_parity/r1_pitchdbg.py`): the pitch numbers now AGREE between twins (tcnj 1.04/1.05, 1.00/0.95; isu `TAX DATA` 2.36/2.38, `TOTAL:` 2.29/2.51) - the remaining splits are rows sitting ON the threshold: tcnj scan `Service revenue` 0.93 fires, its digital twin does not; isu digital `Illnols State...` 0.92 fires, scan does not. Pitch noise between twins is about +/-0.1 ordinary pitches; K = 0.9 has digital evidence rows at 0.94 (unm `Employee`) and 1.0 (tcnj), so a single cut sits inside the noise.
- Verdict: NOT flipped. Gate fails (As Printed 2,498 > 2,434). Property to try next: a section gap is a pitch that is an OUTLIER against the page's pitch distribution - pitch - ordinary >= K x ordinary AND the pitch is separated from the next-larger ordinary-ish pitch by a gap (largest jump in the sorted pitches), so rows at 0.92-0.95 between 1.0-pitch sections and 0-pitch lines do not decide alone. Or: decide K per page from the sorted pitches' widest jump (relative, no constant from a document). Sensitivity 0.72/1.08 not run yet.

### 2. LEVEL_ODD_BOXES: the isu D->E fault located (no fix yet)
- `local_docs/t22_parity/r1_passdiff.py`: OFF vs ON (only `Surcus` levelled) differ at the very start of the passes in rows 34-35 only (stub `BuymsaLTinr`, `Account Trps`, `Account Number`, `Check /...`, `Lasue Chk`: one column left with ON). `_fold_unsupported_columns` then folds a column in OFF that ON keeps (it now holds those cells): 22 header cells move D->E.
- `local_docs/t22_parity/r1_spans.py`: those stub cells are cells of a detected TABLE (`tcols`), and `_table_lines` maps the table's first column to a document line: left = 240.0 (OFF) / 230.5 (ON) although the first cell's text starts at x 79.4. The table's boundary sits about midway between two lines (230.5 and 240/241) and `min(cand, key=abs(f - x))` in `_table_lines` picks the nearer by under 1 pt; a 1 pt move of one line flips it.
- Two faults, both general: (a) a table boundary snaps to the NEAREST line within `snap` even when two lines are about equally near (a tie decided by noise); (b) a cell whose text lies wholly LEFT of its table's first column (x1 < the column's x0) is clamped into column 0 and given a left edge 160 pt right of its text. Property for next run: (b) first - a cell outside its table's columns is placed by its own text, not by the table span; it is stated on geometry only and does not depend on the 1 pt shift.

Gates: SECTION_GAP stays OFF and the new branch is reached only with it ON, so every download is unchanged by construction (ratchet not re-run this run: no ON path changed). Unit tests above pass. Generality clean.

PROMPT FAULT: none.

NEXT RUN (R1, run 3 of 3 - last; then CAPPED):
1. LEVEL_ODD_BOXES: fix (b) in `_solve_document`/`_table_span` (a cell wholly outside its table's columns takes its own text edges); synthetic unit test; frozen twins with LEVEL_ODD_BOXES ON; isu As Printed must drop; digital golden/cell diff with the switch OFF (the fix itself touches digital: list every changed cell).
2. SECTION_GAP: try the widest-jump property; frozen twins; +/-20% sensitivity.
3. CENTRED_TITLE: frozen twins ON (still not run).
If a switch's gates do not pass in run 3, R1 is CAPPED with it OFF and the reason; go on to R2.

EYEBALL:
- `docs/t23_check/r1_sgp_on.md`: unm_paystub.scan As Printed 113 with the pitch rule ON (139 with the old rule).
- `docs/t23_check/r2_tcnj_s.txt` line 1: `Service revenue` 0.93 fires on the scan; absent from `r2_tcnj_d.txt`.
- `docs/t23_check/r2_isu_d.txt` vs `r2_isu_s.txt`: `TAX DATA` 2.36 / 2.38 and `TOTAL:` 2.29 / 2.51 - the twins agree on pitch.
- `python local_docs/t22_parity/r1_spans.py isu_paycheck_2ad26438 isu_paycheck.pdf as_printed 34,35 Surcus`: `BuymsaLTinr` x0 79.4 gets left 240.0 (OFF) / 230.5 (ON).

## Run 3 - R1 READER LINE BOXES - CAPPED (run 3 of 3); table-outside fix built (OFF, digital gate owed), CENTRED_TITLE measured, no switch flipped

No model call, nothing pushed, held-out not opened. About 60 minutes. All switches stay OFF; every download is identical to T22 final (the new switch is OFF too).

### 1. Fault (b) fixed as a property: `as_printed._outside_table`, switch `OUTSIDE_TABLE_OWN_TEXT` (OFF)
- Property: a cell whose text lies wholly outside its table's columns (x1 <= first column x0, or x0 >= last column x1) is placed by its own text in `_solve_document`, never clamped by `_table_span` into the end column. Geometry only, no constant.
- Unit test `tests/test_t23_r1_table_outside.py` (synthetic: stub at x 80-120, table from x 230): fails on the old code (stub put in the 230 column, the table packed one column right), passes with the switch. 2 passed. With the As Printed suites (`test_t12/t13/t14_v2/t15/t22_d2`) and generality: 189 passed, 3 xfailed (known). `no_probe_names` clean.
- Frozen twins (`docs/t23_check/r3_off.md`, fix active, all other switches OFF; compare tool `local_docs/t22_parity/r3_cmp.py`): **isu_paycheck.scan As Printed 124 -> 97; no other pair changes.** Org 2,435, AP 2,434 -> 2,407.
- Why OFF: the fix also runs on digital documents. The DEV build with the fix (`tools/t20_dev_build.py --out docs/t23_check/r3_dev`, started this run, log `r3_dev_build.log`) had 53 of 306 workbooks at the end of the run; the golden diff vs `docs/t22_check/f_dev` was not read, so the digital gate is not met. Ratchet left at 124 (it is lowered in the commit that flips the switch).

### 2. LEVEL_ODD_BOXES ON with the fix (`docs/t23_check/r3_lev_on.md`): NOT flipped
- Totals fall (Org 2,435 -> 2,426, AP 2,434 -> 2,368; isu AP 124 -> 96, garcia AP 129 -> 73, fiserv 116 -> 106 / 108 -> 105) but four pairs RISE, and the ratchet is per pair: photo_carson AP 532 -> 552, scan_utep Org 104 -> 111, scan_carson Org 417 -> 420, ou AP 213 -> 214. These rises are the same as run 1 (the fix did not cause them). Not traced this run.
- Fault (a) (near-tie snap in `_table_lines`, isu cell at x 241 takes left 240 OFF / 230.5 ON, `docs/t23_check/r3_spans.txt`) still there; isu now only differs by 1 between OFF+fix (97) and ON+fix (96), so it no longer moves 22 cells.

### 3. CENTRED_TITLE ON (`docs/t23_check/r3_ct_on.md`): twin-neutral
- No pair changes vs OFF (Org 2,435, AP 2,407 = the fix's numbers). Twin gate passes; not flipped: its digital DEV gate (which titles get centred, golden vs f_dev) was not run this run. Cheap to finish: one DEV As Printed build with `--set as_printed.CENTRED_TITLE=True`.

### 4. SECTION_GAP: widest-jump property NOT tried (no time). Stays OFF at run 2's state (AP 2,498 with ON).

R1 CAPPED: LEVEL_ODD_BOXES OFF (per-pair rises on photo_carson AP, scan_utep/scan_carson Org, ou AP); SECTION_GAP OFF (threshold inside twin pitch noise, isu/tcnj); CENTRED_TITLE OFF (twin-neutral, digital gate not run); OUTSIDE_TABLE_OWN_TEXT OFF (digital gate not read).

Gates this run: every new branch is behind an OFF switch, so downloads and the twin ratchet are unchanged by construction. Unit tests above pass. Generality clean.

PROMPT FAULT: none. (Note: the prompt's cap rule ends R1 here although two switches are one DEV build away from their last gate; they are carried below, not re-opened as R1 runs.)

NEXT RUN (R2 SCAN_STROKES, run 1 of 2). Before it, cheap carry-over (no new R1 run):
1. If `docs/t23_check/r3_dev` is complete (306 workbooks; else rebuild it with `--set as_printed.OUTSIDE_TABLE_OWN_TEXT=True`): `tools/golden_diff.py docs/t22_check/f_dev docs/t23_check/r3_dev`; every changed cell listed by class. If only stub cells move and no value changes: flip `OUTSIDE_TABLE_OWN_TEXT` ON, lower the ratchet (isu AP 97, `python -m tests.test_twin_parity --write`), commit.
2. Then R2 as the prompt says.
Leave CENTRED_TITLE / SECTION_GAP / LEVEL_ODD_BOXES for R8 FINAL's switch list with the reasons above.

EYEBALL:
- `docs/t23_check/r3_off.md` row `isu_paycheck.scan | As Printed`: 97 (ratchet 124) with only the table-outside fix.
- `docs/t23_check/r3_spans.txt` OFF, row 34: the stub `x0 79.4` has `left 79.4` and no `boxed`; the table cell at `x0 241.0` still gets `left 240.0` (OFF) vs `230.5` (ON) - fault (a).
- `docs/t23_check/r3_lev_on.md` row `photo_carson_bank_6pg | As Printed`: 552 (ratchet 532) - why LEVEL_ODD_BOXES stays OFF.
- `docs/t23_check/r3_ct_on.md`: identical totals to `r3_off.md` - CENTRED_TITLE does not move any twin.

### Run 3 addendum (after the commit): the digital DEV build with the fix finished
- `docs/t23_check/r3_dev`: 306 built, 0 failed, 1,067 s. Golden vs `docs/t22_check/f_dev` (`docs/t23_check/r3_golden.txt`): **2,095 differences in 6 As Printed workbooks** (SampleBill 1,388, isu_paycheck 639, PO-2024-0041 33, boa_how_to_read 17, cfpb_poster 11, cfpb closing-disclosure H25B 7); 331 `value` (cells moving column show as value changes at a ref). Organized and Rule A untouched.
- NOT yet classified. Next run, item 1 becomes: classify these 6 (column of each value before/after, `local_docs/t22_parity/coldiff.py` / `exdiff.py`); flip `OUTSIDE_TABLE_OWN_TEXT` ON only if every change is an outside-table cell moving to its own column and no value is lost; SampleBill (1,388) is the one to look at first. The isu D->E header move from run 2 should show as the isu change.

## Run 4 - R1 carry-over (OUTSIDE_TABLE_OWN_TEXT classified, rule refined, still OFF); R2 not started

No model call, nothing pushed, held-out not opened. About 60 minutes. All switches OFF; every download identical to T22 final.

### 1. Run 3's 2,095 golden differences classified (`local_docs/t22_parity/r4_classify.py`, `docs/t23_check/r4_classify.txt`)
In all 6 workbooks: 0 values lost, 0 gained, 0 rows whose value set changed. Only column moves:
| workbook | cells moved | verdict |
|---|---|---|
| SampleBill | 104, 15 -> 13 columns | RIGHT: page 3's ID now sits in F under its label, as on page 1 (was I); the rest is the sheet shifting left 2 columns |
| isu_paycheck | 75, 12 -> 11 columns | RIGHT: the stub cells go D -> A (their own column), header shifts left one |
| boa_how_to_read | 3 | RIGHT: `Premium Checking` C -> B, now under the same column as `Regular Savings` (B) |
| cfpb_poster | 2 | RIGHT: `Account Summary` C -> B, over `Previous Balance` (B) |
| cfpb H25B | 1 | neutral: `FHA` option M -> N (printed 33 pt right of the table) |
| PO-2024-0041 | 4 | **WRONG**: the 4 totals E -> F, out from under the Amount column |

### 2. PO fault as a property, fixed (`as_printed._outside_table`, `OUTSIDE_TABLE_GUTTER = 1.0`)
- Cause (`local_docs/t22_parity/r4_outside.py`): only `$0.00` fired. It starts 2.1 pt past the table's last column x1 (534.6, taken from narrower text). It was placed by its own text and made a new column line, and the other 3 totals packed into it.
- Property: a cell is outside its table only if the white between its text and the table's end column is more than a column gutter, `OUTSIDE_TABLE_GUTTER` x the page body size. A word space is about 1/3 size. A figure overhanging a column's measured edge by part of a character is in that column. Geometry only; no constant from a document.
- Unit test `test_a_figure_set_just_past_the_end_column_is_in_it` (synthetic, both sides): fails on the old code. `tests/test_t23_r1_table_outside.py` + `test_t22_d2_gaps_titles.py`: 16 passed. `tests/test_engine_generality`: 4 passed. `no_probe_names`: clean.
- Detector (raw property vs verdict) on the 6 docs at gutter 0.8 / 1.0 / 1.2: identical verdicts. PO `$0.00` (gap 2.1, body 9.0) is excluded. Still firing: SampleBill 33.7 / 9.2, boa 13.7 / 11.0 (the closest: fires up to gutter 1.24), cfpb_poster 109 / 15.2, isu 123 and 96 / 6.3, H25B 32.6 / 9.0.
- Frozen twins with ON (`docs/t23_check/r4_ot_on.md`): isu_paycheck.scan AP 124 -> 97, no other pair changes. Org 2,435, AP 2,434 -> 2,407.
- NOT flipped: the full digital DEV build with the refined rule (`docs/t23_check/r4_dev`, `--kind as_printed --set as_printed.OUTSIDE_TABLE_OWN_TEXT=True`) had 39 of 306 workbooks at the end of the run (this machine builds about 2.6/min today). Expected: run 3's 5 good workbooks, PO unchanged. Not verified yet.

Gates: switch OFF, so downloads and the ratchet are unchanged by construction. Unit tests, generality, no_probe_names pass.

PROMPT FAULT: none.

NEXT RUN:
1. Finish `docs/t23_check/r4_dev` (re-run the same command; it skips built files): `backend/.venv/Scripts/python.exe tools/t20_dev_build.py --out docs/t23_check/r4_dev --kind as_printed --set as_printed.OUTSIDE_TABLE_OWN_TEXT=True`. Then `tools/golden_diff.py docs/t22_check/f_dev docs/t23_check/r4_dev` and `r4_classify.py` on any changed workbook. Flip `OUTSIDE_TABLE_OWN_TEXT = True` only if exactly SampleBill / isu / boa / cfpb_poster / H25B change, with 0 values lost. Then lower the ratchet (isu AP 97, `python -m tests.test_twin_parity --write`), run the checker on those 5 (no new TRUE breach), and commit.
2. R2 SCAN_STROKES (run 1 of 2). `perception.scan_strokes` already scales widths relative to the page's median line (`SCAN_RULE_PT * t / base`). Measure why thin lines still map to medium/thick (`_weight` thresholds in As Printed vs the 0.5 pt base, the median being a thick line on pages with few rules).

EYEBALL:
- `docs/t23_check/r4_classify.txt`, PO-2024-0041: E30:E33 -> F30:F33 under the run-3 rule. With the gutter, `$0.00` reads `fires False` in the r4_outside output, so the totals stay in E.
- SampleBill As Printed (r3_dev): `12345678912345` page 3 in F80 under `ESI ID Number:` (F79), as on page 1 (F6/F5); T22 final had it in I80.
- boa_how_to_read As Printed (r3_dev) rows 34-35: `Premium Checking` B34 and `Regular Savings` B35 share column B (T22 final: C34 / B35).
- cfpb_poster As Printed (r3_dev) B16 `Account Summary` over B17 `Previous Balance` (T22 final: C16 over B17).
- `docs/t23_check/r4_ot_on.md`: As Printed structure 2,407 (ratchet 2,434), only isu_paycheck.scan changes.

### Run 4 addendum: the DEV build finished - OUTSIDE_TABLE_OWN_TEXT flipped ON
- `docs/t23_check/r4_dev`: 153 As Printed built, 0 failed. Golden vs `docs/t22_check/f_dev` (`docs/t23_check/r4_golden.txt`): As Printed differs in exactly the 5 judged workbooks with run 3's counts (SampleBill 1,388, isu 639, boa 17, cfpb_poster 11, H25B 7). **PO-2024-0041: 0 differences** (the gutter fix). The other 153 entries are `file`: Organized not built (`--kind as_printed`; the rule is As Printed only).
- Checker (`tools/fidelity_check.py --kind as_printed`, before/after, `docs/t23_check/r4_checker.txt`): no new breach. isu loses `I18` (12 columns > ceiling 11). The others are identical, with only addresses shifted (SampleBill I21 M58 -> K58).
- Ratchet lowered (`python -m tests.test_twin_parity --write`): As Printed 2,434 -> **2,407** (isu_paycheck.scan 124 -> 97). Organized 2,435.
- Tests: `test_t23_r1_table_outside`, `test_t22_d2_gaps_titles`, `test_t12*/t13*/t14_v2*/t15*`, `test_twin_parity`, `test_engine_generality`: 328 passed, 3 xfailed (known T20 xfails).
- `OUTSIDE_TABLE_OWN_TEXT = True`.

NEXT RUN (replaces item 1 above): R2 SCAN_STROKES (run 1 of 2), as item 2 above says.

## Run 5 - R2 SCAN_STROKES line weight - PARTIAL (run 1 of 2); reader + weight rule built behind OFF switches, measured, nothing flipped

No model call, nothing pushed, held-out not opened. About 60 minutes. `SCAN_STROKES` and the new `SCAN_WEIGHT_FLOOR` stay OFF; every download is unchanged (both new branches are reached only with `SCAN_STROKES` ON; `scan_lines` widths `hw`/`vw` and the new `px` key are read only by `scan_strokes`).

### 1. Measurement (`local_docs/t22_parity/t23r2_widths.py`, no OCR: render + straighten + `scan_lines.find`; `docs/t23_check/r5_widths.txt/.json`)
- 26 scan pages with lines, pixel widths vs the digital twin's drawn widths (pdfplumber). One printed width spans many pixel counts: photo_carson draws 0.216 / 0.72 pt; the photo measures 1-7 px at 0.28 pt/px, so the scan reads 0.3-2.0 pt for those lines. Flatbed scan_carson p2: four 0.72 pt rules read 4-5 px.
- Digital twins DO draw heavy lines: w2 2.0 pt (16 thick), utep up to 1.44, ellis / unm / garcia 1.0+ (12 / 31 / 31 medium). A rule that maps everything to thin would be wrong.

### 2. Built (OFF)
- `scan_lines._ink_thickness` / `_lines_measured`: width = median dark rows ACROSS the line per column, not the rows its whole length spans (a tilted line spans more rows than its ink). `find` also states `px` (one pixel in points). The `filled` band decision still uses the span (unchanged). Measured effect on the twins: **none so far** (the first 6 photo pages give identical widths, `r5_widths_ink.txt`; straightening already removes the tilt). The full comparison was still running at the end of the run.
- `perception.SCAN_WEIGHT_FLOOR` (OFF) + `SCAN_WEIGHT_QUANTUM = 1.0` + `_scan_pixel_pt`: weight = measured width - the page's thinnest line (ink spread every line carries) - one pixel of binarisation, floored at `SCAN_RULE_PT`. Pixel from `px`, or for older readings the smallest step between measured widths.
- `tests/test_t23_r2_scan_weight.py` (4, synthetic): tilted 2 px line measures 2 pt (old reader: 8 pt, FAILS on old code); hairlines + ordinary rules stay thin (median anchor makes them medium/thick, asserted); a 2.5 pt rule stays thick; pixel recovered from an older reading. With `test_t22_s5_scan_strokes`, `test_engine_generality`, `test_layout_ocr_lint`: 18 passed. `no_probe_names`: clean.

### 3. Scored against the digital classes (`local_docs/t22_parity/t23r2_classes.py`, `docs/t23_check/r5_classes.md`)
| rule | scan lines heavier than any line the twin draws ("over") | pages with digital heavy lines that keep a heavy line (of 11) |
|---|---|---|
| median anchor (T22, current ON path) | 75 | 7 |
| floor, q = 0.8 / **1.0** / 1.2 | 38 / **33** / 22 | 5 / 5 / 5 |
| floor, q = 2.0 | 16 | 4 |
- Better on overshoot, worse on keeping heavy lines, and not flat under +/-20% (38 / 22). Remaining overs: fiserv.scan 10 medium (twin 3), scan_carson p6 10 medium (twin 0), ou_check / isu (twin draws nothing: OCR-read files), scan_ccsu 2 medium + 1 thick. Lost heavy: photo_ellis, photo_w2, photo_utep, unm, tcnj (photos and dense pages: every line reads 1-3 px, so nothing stands out).
- Verdict: NOT flipped. Pixel width alone on a photo does not separate 0.72 pt from 1.0-1.5 pt (one printed width spans 1-7 px). Gate (frozen twins, DEV rebuild, checker) not run: the rule is not good enough to pay for a rebuild.

Gates: both switches OFF, downloads and ratchet unchanged by construction. Tests above pass.

PROMPT FAULT: none.

NEXT RUN (R2, run 2 of 2 - last):
1. Read `docs/t23_check/r5_widths_ink.txt` (the ink reader on all pages). If no page changes vs `r5_widths.txt`, say so; keep it (it is correct, OFF path) or revert it - decide and state.
2. Weight from a property more stable than one pixel count: measure each line's ink width along its length (median AND spread along the line); a line is heavy only when its width exceeds the page floor by more than the page's own width noise (spread of widths of lines that print alike, e.g. the inter-quartile range of all lines on the page), relative, no constant from a document. Score again with `t23r2_classes.py` (target: over below 33 AND heavy kept >= 7 of 11, flat under +/-20%).
3. If it passes: frozen twins with `SCAN_STROKES` + `SCAN_WEIGHT_FLOOR` ON (border gap, pairs bordered alike), DEV rebuild of the 25 OCR-read documents (`s6_list`), golden vs T22 final, checker. If not: R2 CAPPED with both OFF; go to R3.

EYEBALL:
- `docs/t23_check/r5_widths.txt` line 1: photo_carson p1 measures 1-5 px for lines the twin draws at 0.216 and 0.72 pt.
- `docs/t23_check/r5_classes.md` row `ou_check_stub.scan.pdf`: median 29/17/11 (thin/medium/thick) vs floor 53/4/0; the file draws no vector lines (read by OCR).
- Same file, row `scan_irs_w2_2021.pdf`: digital 87/0/16 (16 thick 2.0 pt rules); floor q=1.0 keeps 2 thick, median 0.
- Same file, row `photo_irs_1099nec_ellis.pdf`: digital 12 medium; every rule reads thin under every rule (photo widths all 1-3 px).

### Run 5 addendum: the ink-reader measurement finished (`docs/t23_check/r5_widths_ink.txt`, scored in `r5_classes_ink.md`)
- The ink-across reader DOES act, on flatbed scans only (photos unchanged): the 7-8 px outliers shrink (scan_ellis 7,8 -> 4,5; scan_ccsu 7,8 -> 5,5; idaho 4 -> 2; unm 4 -> 3). These were lines whose span included touching ink (a glyph or a crossing line), not tilt.
- Score with the ink reader: over 75 -> **14** (floor q=1.0), heavy kept 7 -> **4 of 11**. Sensitivity q 0.8 / 1.2: over 16 / 7, heavy kept 4 / 2 - still not flat on heavy kept. The median anchor on ink widths: over 72, heavy kept 5.
- So overshoot is close to solved (reader + floor); the open fault is the other side: real heavy rules (w2 2.0 pt, utep up to 1.44, ellis 1.0) read thin, mostly because a 1.0 pt line and a 0.72 pt line differ by about one pixel at 0.24-0.34 pt/px. NEXT RUN item 1 is settled: keep the ink reader. Item 2 stands (target: over <= 14, heavy kept >= 7, flat).

## Run 6 - R2 SCAN_STROKES - CAPPED (run 2 of 2); no rule separates printed weight on scans, both switches OFF

No model call, nothing pushed, held-out not opened. Every download unchanged (`SCAN_STROKES`, `SCAN_WEIGHT_FLOOR` OFF).

### 1. Ink reader: KEPT (run 5 addendum settled it: acts on flatbed scans, 7-8 px touching-ink outliers shrink; only `scan_strokes` reads `hw`/`vw`, OFF path).

### 2. Noise-relative rule tried (`local_docs/t22_parity/t23r2_noise.py`, `docs/t23_check/r6_noise.md`)
- Rule: heavy only when width - page floor > k x page noise (IQR of the page's widths, at least one pixel). Scored on `r5_widths_ink.json`:
| k | over | heavy kept (of 11) |
|---|---|---|
| 0.8 | 33 | 5 |
| 1.0 | 26 | 4 |
| 1.6 | 14 | 4 |
| 2.0 | 5 | 2 |
- Worse than run 5's floor rule (14 / 4) on every k. Target (over <= 14, heavy kept >= 7, flat) not met.

### 3. Why no pixel-width rule can meet it (property, measured on the same json)
- Pages whose twin draws ONLY thin lines spread 4-7x in pixel width: photo_carson p1-p5 1-5 / 1-7 px, scan_carson p4 1-4, scan_ccsu 1-5.
- Pages whose twin draws heavy lines spread LESS: unm 3-4 px (1.3x, 31 medium), photo_utep 1-2 (2x), mcguire 1-2 (2x), tcnj 4-8 (2x).
- Across documents at the same 0.24 pt/px: saltlake draws only 0.48 pt and reads 7-8 px; unm draws 1.47 pt and reads 3-4 px. The order is reversed.
- So any rule (absolute, median-relative, floor-relative or noise-relative) that keeps a heavy line on unm/utep/mcguire also makes heavy lines on carson; the classes overlap completely in pixel width. Printed weight on these scans is not recoverable from line width alone (blur, toner, camera, binarisation dominate a 0.3 pt difference). Would need a second signal (ink darkness/grey level across the line, read from the greyscale image before binarisation) - not stated as a step here: NEEDS OWNER (more reader work vs. accepting thin-for-all on scans).

R2 CAPPED: SCAN_STROKES OFF (weights unreliable; with it OFF a scan's lines still give boxes/cells, only rule weight/border style is not carried), SCAN_WEIGHT_FLOOR OFF.

Gates: no ON path changed; downloads and ratchet unchanged by construction. No code changed this run (one measurement script).

PROMPT FAULT: none.

NEXT RUN: R3 D3 columns by position (FOLD_BY_DISTANCE), run 1 of 2.

EYEBALL:
- `docs/t23_check/r5_widths_ink.json` saltlake_paycheck.scan: px 3-8, digital 0.48 pt only; unm_paystub.scan: px 3-4, digital 1.47 pt.
- `docs/t23_check/r6_noise.md` row photo_carson p4: digital 0/0 heavy, px 1-7.
- `docs/t23_check/r6_noise.md` row unm_paystub.scan: digital 31 medium, every k reads 11 thin.
- `docs/t23_check/r5_classes_ink.md` totals: floor q=1.0 over 14 / heavy kept 4 - the best rule found, still short.

## Run 7 - R3 D3 FOLD_BY_DISTANCE - PARTIAL (run 1 of 2); stranded-column fault fixed as a property, switch OFF (one twin pair +1)

(Same session as run 6, after R2 was CAPPED.) No model call, nothing pushed, held-out not opened.

### 1. Fault 1 (a column gained on a dense page, T22 run 18 fiserv 15 -> 16) fixed as a property
- Property: position (closest printed edges first) orders the folds only when it folds AS MANY columns as the row-count order. Closest-first can let a column absorb its printed neighbour and then share a row with a column only the other order could fold. Both orders are tried on the cells' own `col`/`colspan` (put back after each trial, `on_merge` not called); the real pass then runs with the chosen order. No threshold, no constant.
- `backend/engine/column_fold.py`: `fold_columns` -> trial + `_fold(..., by_distance)`. With `FOLD_BY_DISTANCE` OFF the path is the old one exactly (`by_distance` False, no trial).
- Tests (`tests/test_t22_d3_fold_distance.py`, synthetic, neutral text): `test_position_never_strands_a_column` (B/C share an edge; folding them first leaves 3 columns, row order 2) FAILS on the old code, passes now; `test_trial_folds_leave_no_trace_and_tell_on_merge_once`. File 6 passed; with `test_t21_7b_refold`, `test_t15_l1_columns`, `test_engine_generality`, `test_layout_ocr_lint`: 41 passed. `no_probe_names`: clean.

### 2. Frozen twins with ON (`docs/t23_check/r7_fold_on.md/.json`, compare `r3_cmp.py`)
- Totals Org 2,435 -> 2,436, AP 2,407 -> 2,406. Per pair: photo_carson AP 532 -> 531 (down); **scan_utep_paystub Organized 104 -> 105 (up: ratchet blocks the flip)**.
- Trace (`local_docs/t22_parity/r7_utep.py`, `docs/t23_check/r7_utep_cells.txt`): in BOTH members `employer paid benefits` moves one column left (digital 8 -> 7, scan 9 -> 8) - parity-neutral. Digital also moves a one-letter cell `e` (row 21, 8 -> 7) and `ytd` (row 29, 7 -> 6); the scan's counterpart header reads `year to date` (a reading difference) and moves 9 -> 8. The +1 is the digital `e` changing column with no scan cell to match it. Not yet stated as a property (is `e` a stray glyph fragment that should hold no column, like `_no_readable_char`?).

### 3. Fault 2 (photo_carson L143 date/text type change) - NOT traced this run.

### 4. DEV build with ON (`docs/t23_check/r7_dev`, both downloads, `--set column_fold.FOLD_BY_DISTANCE=True`, log `r7_dev_build.log`): started, 45 files at the end of the run; may finish detached. Not diffed.

Gates: switch OFF -> downloads and ratchet unchanged by construction. Unit tests above pass.

PROMPT FAULT: none.

NEXT RUN (R3, run 2 of 2 - last):
1. Finish `r7_dev` (same command; it skips built files): `backend/.venv/Scripts/python.exe tools/t20_dev_build.py --out docs/t23_check/r7_dev --set column_fold.FOLD_BY_DISTANCE=True`. `coldiff.py docs/t22_check/f_dev docs/t23_check/r7_dev .as_printed.xlsx` and `.regular.xlsx`: fiserv must keep 15 columns; list every workbook that changes; any column count rise or type change blocks.
2. Trace the utep `e` cell (what word, what width; the digital page text at row 21) and the photo_carson L143 type change. Fix as properties if they are; else R3 CAPPED with the switch OFF.
3. Flip only if: 0 column rises, 0 type changes, 0 values moved, no twin pair rises, checker no new TRUE breach.

EYEBALL:
- `docs/t23_check/r7_utep_cells.txt`: `employer paid benefits` moves one column left in both members (digital 8 -> 7, scan 9 -> 8).
- Same file: digital `e` row 21 8 -> 7 - the single cell that raises scan_utep Organized 104 -> 105.
- `docs/t23_check/r7_fold_on.md` row `photo_carson_bank_6pg | As Printed`: 531 (ratchet 532).
- `tests/test_t22_d3_fold_distance.py::test_position_never_strands_a_column`: 4 columns, closest-first would leave 3, now 2 (as the row order).

### Run 7 addendum: the DEV build with ON finished (306 built, 0 failed, 1,030 s)
Column diff vs `docs/t22_check/f_dev` (`local_docs/t22_parity/coldiff.py`; `docs/t23_check/r7_coldiff_ap.txt`, `r7_coldiff_org.txt`). Note: f_dev predates `OUTSIDE_TABLE_OWN_TEXT` (ON since run 4), so SampleBill / isu / boa / cfpb_poster / H25B moves are partly or wholly that switch's judged moves.
- **fiserv_merchant_5pg: no change** (T22 run 18: 770 moves, 15 -> 16 columns). The stranded-column fix works on the evidence that blocked D3.
- **photo_carson: no change** (T22 run 18: 41 moves and the L143 date/text type change). Fault 2 does not appear with the fix; not separately traced.
- As Printed: 12 workbooks, 332 moved cells, **0 value-multiset changes, 0 column-count rises** (isu 12 -> 11, irs6744_1099R 9 -> 8, the rest equal). tcnj (evidence) 36 moves, 4 columns. Still to judge: carson_bank_6pg digital `Date` D -> E on rows 112-119 (12), irs6744_1099R (75), pitt (8), photo_utep (5), portland_po (2), scan_carson (2).
- Organized: 3 workbooks, 11 moves, 0 value changes: garcia scan G -> F (6), utep_paystub (3: `YTD`, `e`, `EMPLOYER PAID BENEFITS`), scan_utep (2: `Year to Date`, `EMPLOYER PAID BENEFITS`) - the twin +1 above.

NEXT RUN (R3 run 2 of 2) item 1 is done; start at item 2 (utep `e`), then judge the AP moves listed above (carson `Date` D -> E first: is it now under its printed header?), then the checker on `r7_dev` and the flip decision.

## Run 8 - R3 D3 FOLD_BY_DISTANCE - CAPPED (run 2 of 2); mixed-pair distance fixed as a property, switch OFF (scan_utep Org +1 = a 0.2 pt near-tie)

No model call, nothing pushed, held-out not opened. About 60 minutes. `FOLD_BY_DISTANCE` stays OFF; every download unchanged (the changed function `_edge_distance` is reached only with the switch ON).

### 1. Run 7's AP moves split by switch
`coldiff.py docs/t23_check/r4_dev docs/t23_check/r7_dev .as_printed.xlsx` (r4_dev = OUTSIDE_TABLE ON, so only FOLD_BY_DISTANCE differs): 8 workbooks, 141 moves, 0 value changes (carson 12, irs6744 75, pitt 8, photo_utep 5, portland 2, scan_carson 2, tcnj 36, boa 1). SampleBill / isu / cfpb_poster / H25B moves were all OUTSIDE_TABLE's (judged run 4).

### 2. carson `Date` D -> E: WRONG, fixed as a property
- Digital page 3 (`pdfplumber`): daily-balance `Date` x0 236.7, under the checks' `Number` (225.6-255.8); the checks' `Date` is at 301.8. OFF puts it in D (Number column) - right. ON put it in E.
- Trace (`local_docs/t22_parity/r8_foldtrace.py scan_carson_bank_6pg digital as_printed 11373`): ON folds pair (5,6) instead of (4,5). Column 5 (left-aligned text 236.7-276.8) vs 4 (right-aligned figures 207.4-247.9) and 6 (right-aligned 276.4-296.4). `_edge_distance` for a MIXED pair took the nearer of the two edges: 28.9 vs 19.6 - the 19.6 is the text column's RAGGED right edge.
- Property: a left-aligned and a right-aligned column share no alignment edge; their distance is how far apart their printed boxes lie, negative when they overlap (more shared x = nearer). (4,5) = -11.2, (5,6) = -0.4 -> (4,5), as printed. Same-alignment pairs unchanged. No constant.
- `tests/test_t22_d3_fold_distance.py::test_a_mixed_pair_is_judged_by_its_shared_extent` (synthetic): FAILS on the old code (text folds into the figure column it ends beside, col 1), passes now. Gates: that file + `test_t21_7b_refold`, `test_t15_l1_columns`, `test_engine_generality`, `test_layout_ocr_lint`: 42 passed. `no_probe_names`: clean.

### 3. Frozen twins with ON + fix (`docs/t23_check/r8_fold_on.md/.json`)
- Org 2,436 (ratchet 2,435), AP 2,407 (= ratchet). photo_carson AP back to 532 (run 7: 531 - that -1 was carson's wrong move, now gone). **Only rise: scan_utep_paystub Organized 104 -> 105.**

### 4. scan_utep +1 traced - not the `e` cell (`local_docs/t22_parity/r8_utep_ex.py scan_utep_paystub regular`)
- The `e` (digital page 1, x 504-509.5, 5 pt, a fragment printed over `Earnin...` at 10 pt) is in the diff both OFF and ON; not the +1.
- The +1: digital `ytd` (row 29) moves 7 -> 6, the scan's `ytd` (row 29) stays in 7 (OFF they matched: `equal` 8 -> 7). `employer paid benefits` moves one left in both (digital 8 -> 7, scan 9 -> 8: still one apart, as OFF).
- Cause: the digital's third fold is a NEAR-TIE: pair (8,9) 61.2 pt vs (9,10) 61.4 pt - 0.2 pt decides; OFF's row order picks (9,10). The scan's same choice is clear (92 vs 144, pixel units). So position decides by noise on one member only.
- Property for later (NOT built - cap): when the closest candidate pairs are equally far apart within the page's edge noise, position gives no order and the row-count order decides. Needs a relative tie width (e.g. `edge_tolerance` of the column's boxes, or a fraction of the larger distance) + +/-20% sensitivity. With it, the digital keeps OFF's fold and the scan keeps ON's: both `employer paid benefits` would land in 8 (expected below ratchet; unmeasured).

### 5. DEV build with ON + fix (`docs/t23_check/r8_dev`, log `r8_dev_build.log`): started in the background; 41 of 306 at the end of the run (this machine ~4/min today). Not diffed.

R3 CAPPED: FOLD_BY_DISTANCE OFF. Reasons: scan_utep Organized +1 (near-tie, property stated, not built); DEV moves still unjudged with the mixed-pair fix (irs6744 75, tcnj 36 evidence, pitt 8, photo_utep 5, portland 2, scan_carson 2, boa 1).

Gates: switch OFF -> downloads and ratchet unchanged by construction. Unit tests above pass.

PROMPT FAULT: none.

NEXT RUN: R4 D1 ORGANIZED HALF (run 1 of 2). Cheap carry-over first, NOT a new R3 run (same as R1's carry-over in run 4): if `docs/t23_check/r8_dev` is complete (306; else re-run `backend/.venv/Scripts/python.exe tools/t20_dev_build.py --out docs/t23_check/r8_dev --set column_fold.FOLD_BY_DISTANCE=True`, it skips built files), `coldiff.py docs/t23_check/r4_dev docs/t23_check/r8_dev .as_printed.xlsx`: carson must show 0 moves. List the rest for R8 FINAL's switch table. Do not build the tie rule outside a step that owns it; list it in R8 as the one item between FOLD_BY_DISTANCE and ON.

EYEBALL:
- carson_bank_6pg As Printed (r7_dev) rows 112-119: second daily-balance `Date` group in E (under checks `Date` 301.8) - wrong; printed at 236.7 under `Number` (D). OFF (r4_dev) has D.
- `python local_docs/t22_parity/r8_foldtrace.py scan_carson_bank_6pg digital as_printed 11373`: ON second merge `lo=5` (old distance), OFF `lo=4`.
- `docs/t23_check/r8_fold_on.md` row `photo_carson_bank_6pg | As Printed`: 532 (= ratchet) with the fix.
- `python local_docs/t22_parity/r8_utep_ex.py scan_utep_paystub regular`: `ON only struct_moved ('ytd', (29, 6), (29, 7))` - the whole +1.

### Run 8 addendum: DEV build with ON + mixed-pair fix finished (`docs/t23_check/r8_dev`, 306 built, 0 failed, 1,051 s)
- As Printed vs `r4_dev` (`docs/t23_check/r8_coldiff_ap.txt`): **carson_bank_6pg: 0 moves** (run 7: 12, the wrong Date D -> E). 7 workbooks, 129 moves, 0 value changes, 0 column-count rises (irs6744 9 -> 8). Unchanged from run 7 apart from carson: irs6744 75, tcnj 36 (evidence), pitt 8, photo_utep 5, portland 2, scan_carson 2, boa 1 - still to judge in R8.
- Organized vs `f_dev` (`r8_coldiff_org.txt`): same 3 workbooks as run 7 (garcia scan 6, utep 3, scan_utep 2), 0 value changes.
- The carry-over in NEXT RUN is done; R4 starts directly.

## Run 9 - R4 D1 ORGANIZED HALF - PARTIAL (run 1 of 2); fold + in-column indent built behind `ORGANIZED_INDENT_FOLD` (OFF), DEV measured, moves not all judged

No model call, nothing pushed, held-out not opened. About 65 minutes. Switch OFF; every download unchanged.

### 1. Built (`structure_engine._indent_fold`, `_indent_fold_block`, `_left_text`; writer hook in `excel_organized.render_regular`)
- Runs in `_ladder` after the column fold, before `drop_unprinted`, while cells carry their printed `x0`.
- Fold (T22 run 16 property): in one block (page + `_rid`), column K whose cells are all left-aligned LABEL text (not `_value_shaped`), each on a row where K-1 is empty (page-wide), each between two rows K-1 fills, moves into K-1 with `indent` = floor((x0 - K-1's block edge) / char). Step < 1 char = indent 0; step < 0 or > `INDENT_MAX_CHARS` = no move. Never a whole-column fold.
- In-column (the twin case: the scan's solver already put the level in one column): a block column of >= 3 labels; base = shallowest label's x0; a left-aligned label >= 1 char deeper, between two edge rows, gets floor(step). The edge is decided by x0, not the reading's alignment flag (the tcnj scan's `Total operating expenses` reads `align=right` at x0 72.7, the edge).
- Character unit = median width per character of the page's words (ALONG the line). The first build used 0.5 x line size: tcnj scan 4.32 vs digital 6.0 -> indents 8 vs 6. The scan's `size` is ink height (R1 finding). Horizontal unit: 6.24 / 6.41 -> both 5. Floor in both passes (round gave digital 6, scan 5).
- Writer: a cell with `indent` gets `Alignment(horizontal=al or "left", indent=...)`.
- `tests/test_t23_r4_organized_indent.py` (7, synthetic, neutral text): fold with indent 3 and the other block's title stays; not between level rows -> stays; a figure in the column / 13-char step -> stays; < 1 char -> indent 0; the in-column twin case gets the same indent 3; a value-shaped text is no level; the writer shows indent 3 and 0. The first fails on old code (no pass; cells stay in col 1). With `test_engine_generality`, `test_layout_ocr_lint`, `test_t14_n1_touching`, `test_t20_p3_align`, `test_t20_p1_columns`, `test_t21_7b_refold`, `test_twin_parity`: 88 passed (before the value-shaped guard; after: d1 file + generality 11 passed). `no_probe_names` clean.

### 2. Evidence (`docs/t23_check/r9_tcnj`, ON): tcnj digital `Depreciation/Wages/Supplies expense(s)` B8:B10 -> A8:A10 indent 5; scan A8:A10 indent 0 -> 5. Same on both twins.

### 3. Gates (ON)
- Frozen twins (`docs/t23_check/r9_fold_on.md`): Org 2,435, AP 2,407 = ratchet, no pair changes (indent is not a structure class; the tcnj column move did not change its count).
- DEV Organized build (`docs/t23_check/r9_dev`, 153 built, 0 failed, 550 s), golden vs `docs/t22_check/f_dev` (`r9_golden.txt`): 53 Organized workbooks change; `r9_classify.txt`: **0 values lost / gained, 0 rows whose value set changed in all 53**. 39 are indent/align only. 14 have column moves:
  - RIGHT (deeper label into its level): tcnj 9 (B->A), bancofcal_xyz and its scan 18 each (B->A, `Customers`..: the D1 evidence pattern), cfpb H25B/H25E/H24B 3 each (`✓ Property Taxes`.. D->C).
  - WRONG, fixed after the build by the value-shaped guard (not rebuilt): garcia scan `63-400XXXX` B->A, scan_ellis `10-XXXXXXX` B->A, mcguire scan `128-00-XXXX` D->C (and `OMB No. 1545-0029` E->D, still to judge).
  - NOT judged: feb2225 88 moves, 7 -> 6 columns (a header block `Fourth Quarter` / `Full Year` / years shifts left: the fold emptied a column and `drop_unprinted` removed it - likely wrong for a matrix heading); scan_utep `Current`/`Hours` E->D (header words); photo_carson `Main` C->B; ellis photo `country` E->D; fidelity `Account Number:` C->B.
  - Align-only noise: a lone indent the writer's `_indents` resets to 0 leaves `horizontal='left'` on a text cell (no display change, golden `align` class: e.g. ucla B30, wells B57).
- Checker: not run.

PROMPT FAULT: none.

NEXT RUN (R4, run 2 of 2 - last):
1. Rebuild `r9_dev` with the guard (`--force`), golden + `r9_classify.py docs/t22_check/f_dev docs/t23_check/r9_dev docs/t23_check/r9_changed.txt`. The ID moves must be gone.
2. feb2225: trace (likely a header row of a matrix: a cell in K with K-1 empty on a HEADING row). Candidate property: a row that holds 2+ cells right of K (a heading or record row) is no label level - the fold needs K's cells to be the only text of their row left of the figures. Same check for scan_utep `Current`/`Hours`.
3. Writer noise: write `horizontal='left'` only when the indent is > 0 after `excel_align` (or let `_indents` drop the left too).
4. If every remaining move is RIGHT: checker before/after on Organized, flip `ORGANIZED_INDENT_FOLD`, ratchet check, commit. Sensitivity of the 1-char floor (0.8/1.2) owed.

EYEBALL:
- `docs/t23_check/r9_tcnj/tcnj_financials_3c424fe0.regular.xlsx` A8:A10 `Depreciation expense`.. indent 5 (T22 final: B8:B10); the scan twin's A8:A10 indent 5 (T22 final: 0).
- `docs/t23_check/r9_dev/bancofcal_xyz_f2f197ef.regular.xlsx` A10 `Customers` (T22 final B10), with indent.
- `docs/t23_check/r9_classify.txt` `irs6744_1099NEC_1099K_garcia_scan`: `63-400XXXX` B12 -> A - the wrong move the guard removes.
- `docs/t23_check/r9_classify.txt` `feb2225`: 88 moves, 7 -> 6 columns - the unjudged block.

## Run 10 - R4 D1 ORGANIZED HALF - CAPPED (run 2 of 2); matrix-header guard + writer clean-up built, DEV re-judged, switch OFF (checker and 1-char sensitivity not run)

No model call, nothing pushed, held-out not opened. About 75 minutes. `ORGANIZED_INDENT_FOLD` stays OFF; every download unchanged (the guard is inside `_indent_fold_block`, the writer clean-up acts only on cells the fold gave an `indent`).

### 1. Run 9's unjudged moves traced (`local_docs/t22_parity/r10_indmoved.py <pdf>`: blocks where the fold moved cells)
- feb2225 (88 moves, 7 -> 6 columns): RIGHT. `Investment gains/losses`, `Operating earnings` (x0 58.3) under `Net earnings includes:` (x0 45.0) fold B -> A indent 2; column B then holds nothing and `drop_unprinted` removes it, so the whole sheet shifts one column left (`Fourth Quarter` D -> C etc.). Not a matrix-heading fault.
- scan_utep `Current` / `Hours` E -> D: WRONG. Heading words of a pay matrix (`Description | Rate | Hours | Earnings`) printed right of `HOURS AND EARNINGS`; `Hours` has `Description` and `Rate` LEFT of it on its row.
- fidelity `Account Number:` C -> B (indent 3, under `Fidelity Account ...`, value stays in D): acceptable (a sub-label printed 8 pt deeper under the account title).
- photo_carson `Main` C -> B (indent 7): OCR splits `122 W | Main` over two rows; `Main` joins the address column. Acceptable; the split is a reading difference.

### 2. Built (OFF path only)
- Property (`structure_engine._text_left_of`): a deeper level STARTS its row. A text with other text printed left of it on its row is a heading or record cell of a matrix, not an indent. Applied to both the fold pass and the in-column pass. Geometry only, no constant.
- Writer (`excel_organized.render_regular`): `horizontal='left'` written only to carry an indent is removed when `excel_align` resets that indent to 0 (a lone indent). Removes run 9's align-only noise (0 such cells now, was e.g. ucla B30, wells B57).
- Tests `tests/test_t23_r4_organized_indent.py`: +`test_a_heading_with_text_left_of_it_is_no_deeper_level`, +`test_the_writer_leaves_no_alignment_when_the_indent_is_reset`; both FAIL on the HEAD code (`local_docs/t22_parity/r10_oldtests.py`), 9 passed now. `test_engine_generality`, `test_layout_ocr_lint`, `test_t20_p3_align`, `test_t21_7b_refold`: 26 passed. `no_probe_names`: clean.

### 3. DEV gate (ON)
- Rebuilt run 9's 53 changed Organized workbooks with the guard (`docs/t23_check/r10_list.json` via `r10_mklist.py`; `r10_dev`, 0 failed). The guard only removes folds and the writer change only touches folded cells, so run 9's 53 are a superset of what can change.
- Golden vs `docs/t22_check/f_dev` (`r10_golden.txt`): **19 Organized workbooks change (was 53)**. `r10_classify.txt`: **0 values lost / gained, 0 rows whose value set changed**. Column moves in 6 only: bancofcal_xyz + scan 18 each (B -> A, RIGHT, D1 evidence), tcnj 9 (RIGHT), feb2225 88 (RIGHT, above), fidelity 1 and photo_carson 1 (acceptable, above).
- Gone with the guard: scan_utep headers, garcia/ellis/mcguire IDs, ellis photo `country`, and also cfpb H25B/H25E/H24B `✓ Property Taxes` (run 9 judged RIGHT; the check-box items have text left of them on their row). A lost right case, listed for the owner.
- Indent-only changes: 64 cells at indent 1, 1 at 2, 3 at 3, 8 at 5, 14 at 6. The indent-1 cells (RCP receipts A6:A11, carson A133:A139, ou A31:A32, utah_paystub_2 + scan A24:A25, garcia scan A41/A44) sit exactly on the 1-char floor: the +/-20% sensitivity of the floor (0.8 / 1.2) is still owed and decides them.
- Frozen twins ON: see addendum.
- Checker (Organized before/after): NOT run (time).

R4 CAPPED: `ORGANIZED_INDENT_FOLD` OFF. Owed before ON (R8 switch list): the 1-char floor sensitivity (64 indent-1 cells), the Organized checker before/after, and a full-DEV Organized build to confirm the superset argument.

PROMPT FAULT: none.

NEXT RUN: R5 COLOUR AND INSET (run 1 of 2).

EYEBALL:
- `docs/t23_check/r10_dev/feb2225_b5e7df56.regular.xlsx` A14 `Investment gains/losses` indent 2, under `Net earnings includes:` (T22 final: B14); the sheet is one column narrower (7 -> 6).
- `docs/t23_check/r10_dev/scan_utep_paystub_10d9f84f.regular.xlsx`: `Current` / `Hours` stay in E (run 9 build: D) - not in `r10_golden.txt`.
- `docs/t23_check/r10_dev/bancofcal_xyz_scan_af834d8d.regular.xlsx` A10 `Customers` with indent (T22 final B10), same as its digital twin.
- `docs/t23_check/r10_golden.txt` `RCP-2024-0031` A6:A11 indent 1 - the floor cases to judge with the sensitivity build.
- `docs/t23_check/r10_dev/photo_carson_bank_6pg_39c8b8cc.regular.xlsx` B7 `Main` under `122 W` (T22 final C7); its indent 7 is a lone indent, reset to 0 by the column rule, and no `left` is left behind.

### Run 10 addendum: frozen twins with ON (`docs/t23_check/r10_fold_on.md/.json`)
Organized 2,435, As Printed 2,407 = ratchet; `r3_cmp.py` lists no pair that changes. The twin gate passes; the switch stays OFF for the reasons above (floor sensitivity, checker).

## Run 11 - R5 COLOUR AND INSET - PARTIAL (run 1 of 2); (i) paint order built and flipped ON (`PAINT_ORDER_FILLS`), (ii) I30 and (iii) I31 utep not started

No model call, nothing pushed, held-out not opened. About 60 minutes.

### 1. Cause of the fidelity black cells (`local_docs/t23_r5/r11_fill.py`)
- The page draws each screenshot frame as a CMYK black rect (z 0) and a CMYK white rect painted after it (z 1), 6.5 pt smaller. The CELL picker (`PM.box_at`, smallest box) already took the white one. The black came from `as_printed._page_fills` (panel fills over every row): it skipped the white box (`hex_fill` None) and painted the black frame over all 2,884 positions of both panels; the writer's contrast repair (`excel_fit.fix_contrast`) then made the dark text white. Paint order was lost: `page_model.dedupe` sorts boxes by position.

### 2. Built
- `page_model.fill_boxes`: each filled box carries `z` = its place in the content stream (paint order).
- `as_printed._fills_on_top` (switch `PAINT_ORDER_FILLS`): each sheet position takes the fill of the box painted LAST over it; a white top box leaves it unfilled. Same row/column mapping as before; runs of one colour on a row are one entry. Boxes without `z` (stored perceptions) keep the old pass. No constant.
- `tests/test_t23_r5_paint_order.py` (6, synthetic): white panel over dark frame -> only the uncovered strip stays dark; a bar painted after its panel shows on top; a panel painted after a bar hides it; no `z` -> old fills; no overlap -> identical to old. The OFF test records the old black (the first test fails on old code). With the As Printed suites (`test_t12/t13/t14_v2/t15*`, `test_t7_page_model`, `test_t22_d2`, `test_t23_r1`) and generality: **314 passed, 3 xfailed** (known T20). `no_probe_names`: clean.

### 3. Detector (`local_docs/t23_r5/r11_detect.py`, `docs/t23_check/r11_detect.txt`, `r11_detect_all.txt`)
- Every DEV PDF page, every pair of overlapping filled boxes of different colour: does the old list order already show the later-painted box? With words in the overlap: 36 page-pairs; **only fidelity (6) disagree** (white over dark). INT-AUD-2024-001, STMT-2024-01..05, boa_how_to_read, SampleBill agree. Without the words condition (`--all`): also state_expense_report (1), bancofcal_xyz (8), sonoma_invoice (1), SampleBill (1).
- Built ON (`docs/t23_check/r11_on`, 8 workbooks: fidelity + all 7 other detector documents) vs `r4_dev` (`r11_golden.txt`): **only fidelity changes**: fill 2,884 (black -> none), font 2,260 (white -> page colour/default), align 1,749 (empty cells losing a bare style object, no visible change). 0 value changes. The other 7: 0 differences. The rule acts only where the detector says, so the remaining DEV workbooks are unchanged by construction (no overlapping fills of different colour).

### 4. Gates
- Checker fidelity As Printed before/after (`r11_chk_before.txt` / `r11_chk_after.txt`): **I31 3 -> 0** (N12, T15, N62 font FFFFFF printed 4B5E60); every other line identical.
- Twin ratchet ON (`python -m tests.test_twin_parity`, `docs/t23_check/r11_twin.txt`): Organized 2,435, As Printed 2,407 = ratchet, pass. Scan pages carry no filled rects; bancofcal_xyz digital unchanged.
- Rule A / Organized: `_page_fills` is As Printed only.
- Sensitivity: no threshold in the rule (none to vary).
- `PAINT_ORDER_FILLS = True`.

Not done (owed): the cell picker (`PM.box_at` smallest box) is still by area, not paint order; it agrees on every DEV case (detector) - noted, not changed. `dedupe` keeps the first of two same-size boxes by position, not the last painted; no DEV case seen.

PROMPT FAULT: none.

NEXT RUN (R5, run 2 of 2 - last):
1. (ii) I30: measure the figure gap once per column across pages (`FIGURE_GAP_PER_COLUMN` pass): a column that continues on the next page (same x edges within the column tolerance) shares one gap. Evidence DEV mammoth (T22 run 20); held-out long_digital_25pg stays unopened until R8. Synthetic test, DEV detector, digital diff.
2. (iii) trace utep_paystub Org F11 / AP M9 (value 0, font 695970 vs printed 4A4D65) and the second untraced I31 case from the T22 report.

EYEBALL:
- `docs/t23_check/r11_on/fidelity_brokerage_75511bcf.as_printed.xlsx` N12 `6067.89`: no fill, dark font (T22 final / r4_dev: black fill, white font).
- Same file G12 `Change from Last Period:` and T15 `6067.89`: no fill, dark font.
- Same file Z3 `INVESTMENT REPORT`: font white -> default (no fill).
- `docs/t23_check/r11_golden.txt`: SampleBill, boa_how_to_read, STMT-2024-01, INT-AUD-2024-001, bancofcal_xyz, state_expense_report, sonoma_invoice: 0 differences.

## Run 12 - R5 COLOUR AND INSET - DONE (run 2 of 2); (ii) I30 across pages built and flipped ON (`FIGURE_GAP_ACROSS_PAGES`), (iii) utep I31 traced = checker fault, fixed

No model call, nothing pushed, held-out not opened. About 60 minutes.

### 1. (ii) I30: one gap decision per printed column across pages
- Cause (DEV mammoth_2pg As Printed, col D rows 3-43, I30 `[0, 1]`): `excel_as_printed._column_gaps` keyed groups by (block, column, PAGE). The sheet joins the two pages with no blank row (the table continues), so one sheet block holds one printed column split into two groups: page 1's credits got the gap (a left-aligned neighbour on row 3), page 2's `649.37` (D43) did not.
- Property (`_join_across_pages`, switch `FIGURE_GAP_ACROSS_PAGES`): two groups of one grid column are one printed column when (a) they lie in one sheet block, or (b) one lies in the LAST block of page p and the other in the FIRST block of page p + 1, each holds >= 2 figures, and their right edges agree within one character (half the type size, the writer's inset unit). (b) is the held-out long_digital_25pg class (blank row at the break; not opened).
- First build of (b) without the last/first-block and >= 2 guards joined lone callout numbers on SampleBill (`12` K51, `13` K58, `23` K131 at the same x on several pages) and `0` H127 into columns of other pages (inset 0 -> 1): WRONG, one figure is no column. Guards added (`test_a_lone_figure_or_a_mid_page_block_does_not_run_on`).
- Tests (`tests/test_t22_d4_figure_inset.py`, synthetic): `test_a_column_running_on_in_one_block_takes_one_gap` and `test_a_column_on_the_same_edge_after_a_page_break_takes_one_gap` FAIL on the old code (assert old `[1, 1, 0, 0]`), `test_another_edge_after_a_page_break_is_another_column`, the lone-figure test. File 16 passed.
- Detector / DEV: the rule can act only on a sheet holding 2+ pages; single-page documents are unchanged by construction. All 39 multi-page DEV PDFs rebuilt As Printed ON (`docs/t23_check/r12b_dev`, 0 failed; list `r12_multi.json`). Golden vs `r4_dev` (`r12b_golden.txt`): **only mammoth_2pg D43 indent 0 -> 1**; fidelity differs only by run 11's paint order (identical to `r11_on`, checked). 0 value changes.
- Checker mammoth before/after (`r12_mammoth_before.txt` / `_after.txt`): **I30 1 -> 0, no breach left**.
- Twin ratchet ON (`r12_gap_on.md`, `r3_cmp.py`): Org 2,435, AP 2,407, no pair changes.
- Sensitivity: (a) has no threshold; (b)'s one-character tolerance acts on no DEV document, so +/-20% cannot change DEV (stated, not built). Held-out is measured in R8.
- `FIGURE_GAP_ACROSS_PAGES = True`.

### 2. (iii) I31 utep_paystub Org F11 / AP M9 (`0`, font 695970, "printed 4A4D65"): CHECKER FAULT, fixed
- The cell is `Allowances: 0`, printed as a bare `0` at x 758.4 in colour (0.412, 0.349, 0.443) = 695971; the writer's 695970 is that glyph's own colour (one step). `printed_figure_colours` skipped bare whole numbers (`is_amount_text('0')` is False), so the only printing of value 0 it knew was the `TOTAL: 0.00` at y 297 (4A4D65), and the cell was judged against another printing.
- Fix (`fidelity_invariants.printed_figure_colours`): a bare whole number (1-15 digits) is a printing of that figure. Adding printings can only make a figure's colour set larger (fewer judged), never a new breach. Test `test_checker_i31_counts_a_bare_whole_number_as_a_printing` (fails on old code). utep AP and Org re-checked (`r12_utep_ap_chk.txt`, `r12_utep_org_chk.txt`): no I31.
- With run 11 (fidelity 3 TRUE fixed) the T22 report's 5 I31 cases are all closed.

Gates: tests `test_t22_d4_figure_inset`, `test_t22_d5_figure_colour`, `test_engine_generality`, `test_layout_ocr_lint`, `test_twin_parity`, `test_t23_r5_paint_order`, `test_t23_r1_table_outside`: 71 passed. `no_probe_names`: clean (a document name in a comment was removed).

R5 DONE: `PAINT_ORDER_FILLS` ON (run 11), `FIGURE_GAP_ACROSS_PAGES` ON, I31 checker fix. Owed (noted run 11): `PM.box_at` by area not paint order (agrees on every DEV case).

PROMPT FAULT: none.

NEXT RUN: R6 LIVE READ (run 1 of 2).

EYEBALL:
- `docs/t23_check/r12b_dev/mammoth_2pg_966ee963.as_printed.xlsx` D43 `649.37` indent 1, like D7:D34 above it (T22 final / r4_dev: 0).
- `docs/t23_check/r12_mammoth_after.txt`: no breach (before: I30 col 4 rows 3-43 `[0, 1]`).
- `docs/t23_check/r12_golden.txt` SampleBill K51/K58/K131/H127 indent 0 -> 1: the over-join the guards removed (`r12b_golden.txt`: SampleBill 0 differences).
- utep_paystub As Printed M9 `0`, font 695970; page: `0` at x 758.4 colour 695971 (`r12_utep_ap_chk.txt`: no I31).

## Run 13 - R6 LIVE READ - PARTIAL (run 1 of 2); why the ledger rule missed the live photo: found and fixed (shared reader, ON)

No model call, nothing pushed, held-out not opened. About 60 minutes. Tesseract/RapidOCR live reads only (local, no Gemini).

### 1. Cause (`local_docs/t23_r6/live_ledger.py`, live read of photo_carson p1; `frozen_doubt.py` for the capture)
- Not order, not boxes: `by_the_column` gives `$14,365.21` with INK boxes and with LEVELLED boxes alike (the live call sits inside `ink_boxes`; checked, no difference).
- INPUT: the T22 run-29 result came from `detect.py` applied to the FROZEN capture, whose doubt entries were stored after `reconcile_perception` pops `readings`. Live, the block's ending balance `$6,682.22` carries its spot readings `['$6,682 22', '', '$6,682.22', '$6,642 22']`; one minority reading (`6,642`) makes it not `firm`, so the whole block was skipped and `$14,355.21` was never solved. In the capture the same figure had only `other '$6,682 22'` (same digits) and looked firm. So the frozen fix held only because the capture had lost information.
- Also seen: with every neighbour taken as firm (the frozen view), the live `$6,682.22` itself would solve to `$6,692.22` from the misread 14,355.21 (word order saved it). Firmness by unanimity is fragile both ways.

### 2. Fix (property, shared reader, ON: `two_readers.LEDGER_READINGS = True`, `self_check.by_the_column(values=...)`, `LEDGER_COMBOS = 16`)
- A block figure readers read in several ways enters the equation with EACH of its own readings (same digit count; a reading without its point still reads its cents) instead of silencing the block. The existing tests still decide: ONE solution over every block, sign pattern and reading combination, one confusable digit from a reading of the target, >= 5 digits. A minority reading can neither prove a second value (two solutions -> nothing) nor block a proof. More than 16 combinations in a block: the block decides nothing. No constant from a document.
- Digital unchanged by construction (`origin == "ocr"` words only). Frozen captures: `r29/detect.py` over every frozen member: **0 changes** (they carry no `readings`, and the 2 photo hits are already in them), so the twin ratchet is unchanged: `tests/test_twin_parity.py` 29 passed.
- Live photo p1 after: `$14,355.21` -> `$14,365.21` (proved), Debits box `$14.305.21` -> `$14,365.21` (same, marked) - what the digital twin prints. `$6,682.22` unchanged.

### 3. Tests
- `tests/test_t22_s8_ledger.py`: old `test_a_block_with_another_doubtful_figure_solves_nothing` replaced by `test_a_neighbour_read_two_ways_enters_with_each_reading` (that block now solves: 9,820 gives a two-digit-away value, 9,520 the one-digit one); + `..._whose_readings_give_two_solutions_solves_nothing`, `..._read_without_its_point_still_reads_its_cents`, `test_without_readings_a_doubtful_neighbour_still_drops_its_block` (switch OFF = T22). With the switch OFF the two positive tests FAIL (old behaviour). File 12 passed.
- Reader family + generality + lint (`test_t22_s8_*`, `test_t21_p4_spots`, `test_t16_readers`, `test_t17_second_reading`, `test_t18_first_look`, `test_t18_third_reader`, `test_t17_ocr_safe`, `test_t21_p4_scan_furniture`, `test_engine_generality`, `test_layout_ocr_lint`): **184 passed**. `no_probe_names`: clean.

### 4. Detector (c): live read of every twin SCAN member, rule OFF vs ON on copies of each page (`local_docs/t23_r6/live_detect.py`, `docs/t23_check/r13_live_detect.txt`)
- 26 of 26 scan members read live, 0 failed. **2 hits, both the evidence** (photo_carson p1 `$14,355.21` -> `$14,365.21` proved, Debits box `$14.305.21` -> `$14,365.21` same). No other scan changes: there are no 3 other documents for EYEBALL (reported, not forced; same as T22 run 29).
- Sensitivity of `LEDGER_COMBOS` 13 / 19 (`r13_live_c13.txt`, `r13_live_c19.txt`, 26 of 26 read live each): **the same 2 hits and nothing else in both: flat.** The other ledger constants are unchanged from T22 run 29 (their sensitivity was measured there).
- Checker: the two cells are the ones the frozen capture already held since T22 run 29 (its checker run classified their I2/I19 as checker reading errors); no new cell value on any other document, so no new checker run.

R6 status: item 1 (live path reaches the ledger rule) DONE. Left for R6 run 2: a figure one confusable digit from a proved sum (the non-ledger case, e.g. daily balance `$2,886.23` read 2686.23), the date out of order (S1.3: `07/08/2019` read 07/06), garbled labels (S2) - general reading rules only, replay/live OCR only.

NEXT RUN (R6, run 2 of 2 - last):
1. (done in run 13: `LEDGER_COMBOS` sensitivity flat.)
2. S1.3 date order: a doubtful date between two firm neighbours of one date column, out of order, one confusable digit from a date that is in order -> that date, marked. Detector with `live_detect.py`-style OFF/ON over the 26 live members.
3. If time: S2 labels only as a general rule, else NEEDS OWNER.

EYEBALL:
- Live photo_carson p1 (`local_docs/t23_r6/p1b.log`): `$14,355.21` -> `$14,365.21` (Checks/withdrawals summary row); the digital prints $14,365.21.
- Same page, Debits box `$14.305.21` -> `$14,365.21`, still marked for review (`same`).
- `local_docs/t23_r6/p1.log` line 6: `$6,682.22` readings include `$6,642 22` - the minority reading that silenced the block before.
- `docs/t23_check/r13_live_detect.txt`: 26 `done`, 2 `HIT` lines, both photo_carson p1.

PROMPT FAULT: none. (Note for R8: frozen captures drop `readings`, so any reading rule that uses them can only be measured on a live read; `r29/detect.py` cannot prove such a rule.)

## Run 14 - R6 LIVE READ - CAPPED (run 2 of 2); S1.3 date-order rule built and ON (acts on no live scan); the evidence date is IN order, so no order rule can fix it (NEEDS OWNER); S2 not started

No model call, nothing pushed, held-out not opened. About 60 minutes. Live Tesseract/RapidOCR reads only.

### 1. The evidence, traced (`local_docs/t23_r6/p1b.log`, digital twin's printed dates)
- Digital p1 prints `07/05, 07/05, 07/08, 07/08, 07/08`. The live photo reads the first 07/08 as `07/06/2019` (readings `oroe2019`, `O70e2019`: no reader saw an 8).
- **`07/06` lies between `07/05` and `07/08`: it is IN order.** The owner's "breaks the date order" holds only for a column with no repeated dates. A rule that re-reads out-of-order dates cannot see this case; only a prior ("a repeated date is likelier than a new one", or "no postings on a Saturday") would, and that is a guess, not a reading. **NEEDS OWNER.**
- On the live photo, 57 dates are doubtful (every date column on pages 1-3). The second reader disagrees on nearly every date (`O7/01/2019`, `071022019`), so a date column has almost no firm neighbours.

### 2. Built (general rule, ON: `two_readers.DATE_ORDER = True`, `self_check.by_the_order`, `DATE_ORDER_MIN = 4`)
- A date column = numeric dates that share the word's left or right edge (1.2 word heights, the column tolerance already used in `self_check`). It counts as sorted when its firm dates (>= `DATE_ORDER_MIN`) never turn back. A doubtful date outside the span of its nearest firm neighbours above and below is out of order. It is replaced only by the ONE date that is one confusable digit (`DIGIT_TWINS`) from it, or from a reading of the same shape, exists, and falls inside the span. Month/day and day/month are both tried: every reading of the column that sorts it must give the same single answer. A date in order is never touched. A doubtful neighbour decides nothing.
- Written as `why="ordered"`. It stays MARKED (not in `quiet`); the Organized note says the date broke the order and the date in order was written.
- Hook after `_by_the_ledger` in `reconcile_perception`. `origin == "ocr"` words only, so digital is unchanged by construction. Frozen captures skip the reader (`_second_read`), so the twin ratchet is unchanged by construction: `test_twin_parity` + `test_t22_d5_figure_colour` 39 passed.

### 3. Tests (`tests/test_t23_r6_date_order.py`, synthetic, 10 passed; they fail on the old code because `_by_the_dates` did not exist)
Out of order -> one digit -> marked; one-digit candidate outside the span -> nothing; in order -> untouched; two candidates -> nothing; unsorted column -> nothing; doubtful neighbour -> nothing; < 4 firm dates -> nothing; day/month column; another column; switch OFF = T22; `_date_key`.
Reader family + generality + lint (`test_t22_s8_ledger`, `test_engine_generality`, `test_layout_ocr_lint`, `test_t21_p4_spots`, `test_t16_readers`, `test_t17_second_reading`, `test_t18_third_reader`, new file): **143 passed**. `no_probe_names`: clean.

### 4. Detector (c) (`local_docs/t23_r6/date_detect.py`, `docs/t23_check/r14_date_detect.txt`)
- 26 of 26 scan members read live, 0 failed, **0 HIT**. Doubtful dates left by the reader: photo_carson 57, photo_utep 3, ou_check_stub.scan 2, scan_carson 1. The rule acts on none: each is either in order or has a doubtful neighbour.
- So ON changes no live cell, no checker run needed. The rule is kept ON because the owner asked for it (finding 3), and it is safe to have: it acts only where the column order proves one date.
- Sensitivity: `DATE_ORDER_MIN` 5 (-20%) can only remove hits (0 -> 0 by construction). 3 (+20%) was **NOT run (time)**. Owed for R8: `date_detect.py --set DATE_ORDER_MIN=3`.

### 5. Not done in R6 (cap reached)
- Daily balance `$2,886.23` -> 2686.23 (no movement column beside it: no equation; T22 run 29). NEEDS OWNER.
- S2 garbled labels (`Toeoe s`, `eest`, `Debite`): no general reading rule tried. NEEDS OWNER.
- The real blocker for any date rule on the photo: dates are doubtful because the second reader reads `0` as `O` and drops `/`. A firmness test that reads only the readings that are dates (all date readings agree -> firm) would widen the reach. Not built: no evidence case needs it (the evidence is in order).

R6 CAPPED. Item 1 (ledger on the live path) DONE in run 13. S1.3 rule ON (0 live acts). Evidence date and S2: NEEDS OWNER.

PROMPT FAULT: R6 names "a date out of order between its neighbours" as the evidence (S1.3 second half), but the evidence date `07/06` sits between `07/05` and `07/08`. It is in order.

NEXT RUN: R7 PARAGRAPHS IN BOTH DOWNLOADS (run 1 of 2). Carry to R8: `DATE_ORDER_MIN=3` sensitivity.

EYEBALL:
- Digital carson p1 dates (top 711-763): `07/05, 07/05, 07/08, 07/08, 07/08`; live photo `docs/t23_check/r14_date_detect.txt` line 8: `07/06/2019` at top 926 (the first 07/08). In order, untouched.
- Same file, lines 1-8: every p1 ledger date doubtful (why=None), so no firm neighbour above `07/06`.
- `docs/t23_check/r14_date_detect.txt`: 26 `done`, 0 `HIT`.
- `tests/test_t23_r6_date_order.py::test_a_date_out_of_order_is_put_back_by_one_digit_and_stays_marked`: `03/09` between `03/04` and `03/06` -> `03/06`, why `ordered`.

## Run 15 - R7 PARAGRAPHS IN BOTH DOWNLOADS - PARTIAL (run 1 of 2); cause found, rule built behind `PROSE_BETWEEN_ANY_ORIGIN` (OFF), guard not yet scan-neutral

No model call, nothing pushed, held-out not opened. About 60 minutes.

### 1. Cause (`local_docs/t22_parity/r26_plans.py`, `local_docs/t23_r7/dig_p6_plan.txt` / `scan_p6_plan.txt`)
- carson page 6 has the SAME 81 lines on digital and flatbed scan (two side-by-side columns of fine print joined into one line each). The scan plan marks almost every region `note`; the digital plan leaves 19 regions `kv` between notes, and As Printed writes them (digital AP rows 179-217).
- The rule that turns them into notes is `structure_geometry._prose_between` (T18). It skipped any region with a non-`ocr` word: a scan-only rule (one of the lint ratchet's origin sites).

### 2. Built (OFF): `PROSE_BETWEEN_ANY_ORIGIN`
- ON: `_prose_between` reads every page, and a prose line must also have sentence case: `_sentence_case`, at least `SENTENCE_LOWER_SHARE` (0.25) of its letter words start lowercase. OFF = T22 exactly (the case test short-circuits).
- Why the case guard: the unguarded rule (first DEV build, 12 workbooks, `docs/t23_check/r15_unguarded_partial`) removed pitt_sample_w2 `Locality Name` | `700102 - Tax Collection District ...` from both downloads - a FIELD, not prose (WRONG). adp_w2 lost its `Important:` / `NOTE:` disclaimer paragraphs (right). Organized changes too: `fallback_plan` feeds both downloads.
- Guard at 0.5 (`_plain`'s share) brought scan worksheet lines back (`C. Total of lines B ...`, 4 of 10). At 0.25 one scan worksheet region still comes back (`F. Total of Column E $ M. Total of Column L $`, 2 of 10 = 0.20) plus the heading line `What To Do If You Think ... USE OF THE AVERAGE DAILY BALANCE ...` (kept on both twins now: parity, and a heading). `local_docs/t23_r7/variants.py MEMBER PAGES` prints OFF vs ON region kinds.
- 0.20 vs 0.25 sits on an evidence value: fails the +/-20% rule. NOT flipped.
- Digital carson p6 with 0.25: 15 regions kv -> note (`var_dig.txt`): all fine print; r1 `Account Reconciliation Form` and the heading line stay.

### 3. Tests
`tests/test_t23_r7_prose_any_origin.py` (synthetic, 11 passed; the ON tests fail on the old code: no switch, no `_sentence_case`). With lint, generality, twin parity: 47 passed. `no_probe_names`: clean. Switch OFF, so downloads and ratchet unchanged by construction.

### 4. DEV build ON (0.25) `docs/t23_check/r15_dev` (log `r15_dev_build.log`): running detached at the end of the run, 18 of 306. It is the detector for the 0.25 rule. If run 16 changes the guard, delete it and rebuild.

NEXT RUN (R7, run 2 of 2 - last):
1. Replace or add to the case guard with a property that leaves scans as they are: candidate "a line holding an identifier (a digit run of 4+ with no point) is a field row, not running text" (pitt) - the worksheet lines and the heading hold no such run. Check with `variants.py` on scan/photo/digital carson (scan/photo: OFF == ON wanted), then twins (`frozen_switch.py ... structure_geometry.PROSE_BETWEEN_ANY_ORIGIN=True`, `r3_cmp.py`).
2. DEV build ON, `local_docs/t23_r7/r15_classify.py NEW_DIR OUT` (lost FIGURE / SHORT / SENTENCE per workbook vs r12b_dev/r4_dev AP, f_dev Org). Ship only if no FIGURE and no table cell is lost; Organized changes must be paragraph cells too. Rule A untouched (slot path never calls `fallback_plan`; golden on the template download still owed).
3. If ON: delete the origin test (lint ratchet 29 -> 28).

PROMPT FAULT: R7 says only the digital As Printed changes; `fallback_plan` is shared, so digital Organized changes with it (same paragraph cells).

EYEBALL:
- `docs/t23_check/r12b_dev/carson_bank_6pg_f1aa9c97.as_printed.xlsx` rows 179-217: the fine print the rule removes (E179 `may have to pay the amount in question...`, F204 `Multiply each outstanding daily balance...`).
- `docs/t23_check/r15_unguarded_partial/pitt_sample_w2_a346fa66.as_printed.xlsx`: `Locality Name` / `700102 - Tax Collection District ...` missing (the unguarded fault).
- `local_docs/t23_r7/var_scan.txt`: scan r9 `F. Total of Column E $ ...` note -> kv under 0.25 (the open fault).
- `local_docs/t23_r7/var_dig.txt`: digital p6, 15 regions kv -> note.

### Run 15 addendum: DEV build ON (0.25) finished (`docs/t23_check/r15_dev`, 306 built, 0 failed, 1,035 s); classified (`docs/t23_check/r15_classify.txt`)
- 45 of 306 workbooks differ (22 documents, both downloads). Losses are mostly sentences and short paragraph fragments (fdic_checks AP 116, carson AP 57, boa AP 22, H24B 18, gallatin 11, MGMT-LTR 12, treasury_check 9/14 ...). Not judged cell by cell yet.
- FIGURE cells lost (gate: ship only if none is a value): carson AP `1.`..`4.` (list numbers of the fine print: right); **H24B `16054` (both), fidelity AP `19790`, `5`, `9` (Org `5`), boa `6`, `7` (both), SampleBill `22` (both): UNJUDGED.** The two 5-digit runs are exactly what the identifier guard (next-run item 1) would protect.
- photo_carson `14355.21` -> `14365.21` and `$14.305.21` -> `14365.21`: the R6 ledger fix (run 13) on the live read, not this rule.
- scan_carson AP gains 14 cells: the worksheet region (`F. Total of Column E`, `$` x4, ...) and the heading line + `shoe b t he` junk - the open scan fault named above.
- Gains elsewhere: carson Org +3, irs6744_1099R +2, ou_check_stub_scan +1 - unjudged.
- So the 0.25 rule does NOT pass: unjudged figure losses and a scan regression. Switch stays OFF. Next run: identifier guard, rebuild only the 22 changed documents first (`--match`), judge each FIGURE line.

## Run 16 - R7 PARAGRAPHS IN BOTH DOWNLOADS - CAPPED (run 2 of 2); identifier guard replaces the case guard (scan-neutral on carson), twins pass on As Printed, one Organized heading cell traced, DEV build not finished; switch OFF

No model call, nothing pushed, held-out not opened. About 60 minutes.

### 1. Guard replaced (`structure_geometry._holds_identifier`, `IDENT_DIGITS = 4`; `_sentence_case` / `SENTENCE_LOWER_SHARE` removed)
- ON: a line counts as running text only if it holds no identifier: a digit run of `IDENT_DIGITS`+ not part of a decimal or grouped figure (`700102`, `16054` yes; `1,204.50`, `12,345` no). Case decides nothing. OFF = T22 exactly (short-circuit).
- Why: the case guard (0.25) sat on an evidence value (scan worksheet line 0.20) and brought scan regions back. The identifier guard reads no case at all, so scan lines that were prose stay prose.
- `variants.py` (As Printed plans, pages 1-6): scan_carson and photo_carson **OFF == ON** (no region changes). Digital carson: 16 regions kv -> note (`local_docs/t23_r7/var_dig_ident.txt`): run 15's 15 fine-print regions + the heading line `What To Do If You Think ...`, which the scan already leaves out (parity).
- 4 is not from a document: the DEV evidence codes are 5-6 digits (`16054`, `19790`, `700102`). Sensitivity builds 3 and 5 owed (5 still covers all three).

### 2. Tests
`tests/test_t23_r7_prose_any_origin.py` rewritten for the guard (12 passed; ON tests fail on the old code: no switch, no `_holds_identifier`). With `test_engine_generality`, `test_layout_ocr_lint`: 19 passed. `no_probe_names`: clean.

### 3. Frozen twins ON (`docs/t23_check/r16_prose_on.md/.json`, `.log`, `r3_cmp.py`)
- As Printed **2,407 -> 2,300**: scan_carson 507 -> 450, photo_carson 532 -> 484, flowparse_invoice_tax.scan 5 -> 3. No AP pair rises.
- Organized total 2,435 = ratchet, but **scan_carson Org 417 -> 418** (flowparse_invoice_tax.scan 12 -> 11).
- The +1 traced (`local_docs/t23_r7/r16_missing.py`, `r16_heading.py`, `r16_rows.py`): digital Organized now writes the page-6 title `Account Reconciliation Form` on the main sheet (A177; OFF: only in Layout check). The scan's Organized main sheet holds nothing of page 6 at all (ends at row 186, all of p6 in Layout check, OFF and ON). Digital is RIGHT (a printed title); the scan miss is an older Organized page-level fault, not this rule. Not traced further (time). Per-pair rise -> not flipped on that alone either.

### 4. DEV build ON (`docs/t23_check/r16_dev`, log `r16_dev_build.log`): started, 17 tasks done at the end of the run (machine slow; the twin job ran beside it). Not classified. Re-run the same command to finish (skips built files): `backend/.venv/Scripts/python.exe tools/t20_dev_build.py --out docs/t23_check/r16_dev --set structure_geometry.PROSE_BETWEEN_ANY_ORIGIN=True --log docs/t23_check/r16_dev_build.log`, then `local_docs/t23_r7/r15_classify.py docs/t23_check/r16_dev docs/t23_check/r16_classify.txt`.

R7 CAPPED: `PROSE_BETWEEN_ANY_ORIGIN` OFF. Owed before ON (R8 switch list): (a) finish r16_dev and classify - ship only if no FIGURE value and no table cell is lost (run 15's H24B `16054` / fidelity `19790` should now stay; small `5`, `9`, `6`, `7`, `22` losses must be judged); (b) scan_carson Org +1 accepted as a scan fault or the scan's page-6 Organized miss fixed; (c) `IDENT_DIGITS` 3/5 builds; (d) Rule A untouched by construction (slot path never calls `fallback_plan`; grep checked this run), golden on the template download still not run; (e) if ON: drop the origin test in `_prose_between` from the lint ratchet (29 -> 28), lower the AP twin ratchet to 2,300.

PROMPT FAULT: none new (run 15's still holds: `fallback_plan` is shared, so digital Organized changes too).

NEXT RUN: R8 FINAL (run 1 of 4). First: finish `r16_dev` (command above) and classify it; then the R8 items in this file's order (DEV build + checker vs T22 baseline, switch table from runs 1-16).

EYEBALL:
- `local_docs/t23_r7/var_dig_ident.txt`: digital carson p6, 16 regions kv -> note (fine print, e.g. `A. The ending balance shown on ...`).
- `docs/t23_check/r16_prose_on.md` row `scan_carson_bank_6pg | As Printed | 450` (was 507).
- `docs/t23_check/r16_prose_on.md` row `scan_carson_bank_6pg | Organized | 418`: missing `account reconciliation form` (digital A177, scan none).
- `tests/test_t23_r7_prose_any_origin.py::test_a_field_row_with_an_identifier_is_not_running_text`: `... 700100 - ...` row stays label/value.

### Run 16 addendum: DEV build ON finished (`docs/t23_check/r16_dev`, 306 built, 0 failed, 1,089 s); classified (`docs/t23_check/r16_classify.txt`)
- 40 of 306 workbooks differ (run 15: 45). Gains only on photo_carson (the run 13 ledger fix, not this rule).
- **Still loses values: H24B `16054` (both downloads, next to `Estimated Cash to Close`), fidelity AP `19790`, `5`, `9` (Org `5`), boa `6`, `7` (both), SampleBill `22` (both).** The identifier guard does not protect them: they sit on SHORT lines (<= 5 words), which `_prose_between` lets through as `rest` without reading them. Also lost: `SUBTOTAL` labels (a table word) - unjudged.
- carson AP `1.`..`4.`: the fine print's list numbers (right).
- So the rule does NOT pass the R7 gate (a figure value is lost). Stays OFF; R7 CAPPED stands. Property for R8's switch list: a region holding any figure on any line (not only on its prose lines) is not running text - `_holds_identifier` and the cents test must read `rest` lines too. Untested.

## Run 17 - R8 FINAL - PARTIAL (run 1 of 4); twin table regenerated, full DEV build + checker done (0 TRUE rises), report drafted, held-out measured once (I30 1 -> 0)

No model call, nothing pushed, held-out not opened. About 60 minutes.

### 1. Run 16 owed item: `r16_dev` finished and classified in the run 16 addendum (40 workbooks; figure values lost on short lines). `PROSE_BETWEEN_ANY_ORIGIN` stays OFF (R7 CAPPED). Nothing more owed there for R8.

### 2. Switch state on the final code (grep of the module constants)
ON: `OUTSIDE_TABLE_OWN_TEXT`, `PAINT_ORDER_FILLS`, `FIGURE_GAP_ACROSS_PAGES` (as_printed), `LEDGER_READINGS`, `DATE_ORDER` (two_readers).
OFF: `LEVEL_ODD_BOXES`, `SCAN_STROKES`, `SCAN_WEIGHT_FLOOR` (perception), `SECTION_GAP`, `CENTRED_TITLE` (as_printed), `FOLD_BY_DISTANCE` (column_fold), `ORGANIZED_INDENT_FOLD` (structure_engine), `PROSE_BETWEEN_ANY_ORIGIN` (structure_geometry). Reasons in `docs/T23_REPORT.md`.

### 3. Twin table, final code (`python -m tests.test_twin_parity` -> `docs/t23_check/f_twin.md`)
- Organized 2,435 (= T22 after = ratchet), reading 242. As Printed **2,434 -> 2,407** (= ratchet since run 4), reading 264 -> 265 (+1, not traced), moved 1,731 (970) -> 1,711 (954), border gap 3,267 -> 3,262.
- No pair above the ratchet.

### 4. `docs/T23_REPORT.md` drafted (DRAFT): step table, switch table with reasons, twin table, NEEDS OWNER list. Open: DEV checker, held-out, suite, owner test list.

### 5. Full DEV build, final code (`tools/t20_dev_build.py --out docs/t23_check/f_dev --log docs/t23_check/f_dev_build.log`): **306 built, 0 failed** (~20 min).

### 6. DEV checker, final code vs T22 final (`docs/t23_check/f_dev_chk.json/.md/.out` vs `docs/t22_check/f_dev_chk.*`, per document with `tools/t21_p8_inv_by_doc.py`)
- AP / Org: I2 2/2 -> 4/4, I19 109/81 -> 110/82 (all photo_carson: the workbook shows the digital's `$14,365.21`, the checker's OCR reads `$14,355.21`: CHECKER, the T22 run 29 class). I18 100 -> 99 (isu, OUTSIDE_TABLE), I30 1 -> 0 (mammoth), I31 278/272 -> 0/0. All others equal. **0 TRUE rises.**
- Golden (`docs/t23_check/f_golden.txt`): 9 workbooks change, all from ON switches: the 5 run-4 workbooks with run 4's exact counts, fidelity AP 6,893 (paint order), mammoth 1 (inset), photo_carson AP 1,646 / Org 8 (ledger). Values (`f_dir_cmp.txt`): only photo_carson `14355.21`, `$14.305.21` -> `14365.21` (right).
- photo_carson AP 13 -> 14 columns: the Debits box value is a figure now and right-aligns into its own column H (was text in F). The box is chart text the digital As Printed leaves out (S3a). Judged: consequence of a right reading, not a T23 rule fault. Listed in the report.

### 7. Held-out build started detached (`tools/t20_dev_build.py --list docs/t20_check/heldout_list.json --out docs/t23_check/f_held --log docs/t23_check/f_held_build.log`); may be killed at session end. Re-run the same command (skips built files). Not opened, nothing read.

### 8. Held-out: build FINISHED inside the run (122 built, 0 failed, 1,014 s); checker run ONCE (`docs/t23_check/f_held_chk.json/.md/.out`) vs `docs/t22_check/f_held_chk.*`
- Every invariant equal except **I30 1 -> 0** (long_digital_25pg col F page 16 inset: T22's one TRUE held-out fault, fixed by `FIGURE_GAP_ACROSS_PAGES`). I17 2,467 =; long_scan_25pg Org I5 39 =. Held-out is now measured; do not open it again.

PROMPT FAULT: none new.

NEXT RUN: R8 FINAL (run 2 of 4).
1. Start the full suite and WAIT for it inside the run: `backend/.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider > docs/t23_check/suite.log 2>&1` (T22: 8,452 passed, 2 stale failures since fixed, ~65 min). Classify any failure (stale test vs engine fault).
2. Fill the report's suite section and the owner test list (5 items), remove DRAFT, then write `docs/T23_ALL_DONE.txt` only once suite.log has its result line.

EYEBALL:
- `docs/t23_check/f_dev/photo_carson_bank_6pg_39c8b8cc.regular.xlsx` C32 `14365.21` (was 14355.21; digital `carson_bank_6pg` As Printed E25 `14365.21`).
- Same, As Printed H23 `14365.21` (Debits box, was text `$14.305.21` in F23): own column now.
- `docs/t23_check/f_dev/isu_paycheck_2ad26438.as_printed.xlsx`: 11 columns (T22: 12); checker I18 gone.
- `docs/t23_check/f_twin.md` last table: As Printed 2,407, Organized 2,435.

## Run 18 - R8 FINAL - PARTIAL (run 2 of 4); full suite started, owner test list + NEEDS OWNER filled in the report

No model call, nothing pushed, held-out not opened.

### 1. Full backend suite started (`backend/.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider > docs/t23_check/suite.log 2>&1`), waited on inside the run. Result: see the addendum below (if no addendum: the run ended before the result line; re-run the same command).

### 2. `docs/T23_REPORT.md`: owner test list (5 items: photo_carson live `14,365.21`, isu AP 11 columns, fidelity paint order, mammoth inset across the page break, the 4 other OUTSIDE_TABLE workbooks) and two NEEDS OWNER lines (R7 figure-on-short-line rule, the five built-OFF switches) written. Suite section and DRAFT mark still open.

PROMPT FAULT: none new.

### Run 18 status at the end of the run (~60 min)
- Suite NOT finished: 51% after ~55 min, **0 F, 0 E so far** (slower than T22's ~65 min total; this machine ~9% per 20 min late in the run). Left running detached with a 2 h harness limit, which may kill it before the result line. `suite.log` has NO result line, so `docs/T23_ALL_DONE.txt` was NOT written.

NEXT RUN: R8 FINAL (run 3 of 4). If `docs/t23_check/suite.log` ends with a `N passed` line: classify any failure (stale test vs engine fault), fill the report's suite section, remove DRAFT, write `docs/T23_ALL_DONE.txt`. If not: start the suite again as the FIRST action (same command, run in the background with no time limit if the harness allows it; or split it into halves `tests/` with `-k`/paths across runs 3 and 4, writing `suite_a.log`/`suite_b.log`, then a combined result line in `suite.log`).

EYEBALL:
- `docs/T23_REPORT.md` "What the owner should test": 5 items, each names a workbook and the cell to look at.
- `docs/t23_check/suite.log`: partial, 0 F / 0 E at 51%.

### Run 18 addendum: the suite FINISHED (it survived the session end)
- `docs/t23_check/suite.log`: **8,511 passed, 0 failed, 0 errors**, 64 skipped, 1 deselected, 22 xfailed, 4,158 s (1:09:18). Nothing to classify.
- `docs/T23_REPORT.md`: suite section filled, R8 row DONE, DRAFT removed.
- R8 DONE: DEV checker (0 TRUE rises), held-out once (I30 1 -> 0), suite once (0 failed), report written. `docs/T23_ALL_DONE.txt` written.

NEXT RUN: none. T23 is complete; the owner reads `docs/T23_REPORT.md`.
