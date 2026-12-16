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
