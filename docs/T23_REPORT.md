# RUN T23 - READER PARITY - report

The owner's standard (unchanged from T22): a digital document and a scan or photo of the SAME document give the SAME workbook in all four outputs; only OCR reading differences are allowed. Every change is a general engine rule.

No model call in the whole run (replay only), nothing pushed, nothing deployed. Detail, gates and EYEBALL lists per run: `docs/T23_PROGRESS.md`.

## Steps

| step | result | runs | what moved |
|---|---|---|---|
| R1 Reader line boxes | CAPPED | 1-4 | `OUTSIDE_TABLE_OWN_TEXT` built and **ON** (run 4: 5 judged As Printed workbooks change, column moves only, 0 values; twin AP 2,434 -> 2,407). `LEVEL_ODD_BOXES`, `SECTION_GAP`, `CENTRED_TITLE` stay OFF |
| R2 SCAN_STROKES line weight | CAPPED | 5-6 | ink reader kept (OFF path only); no pixel-width rule separates printed weight on scans; `SCAN_STROKES`, `SCAN_WEIGHT_FLOOR` OFF |
| R3 Columns by position | CAPPED | 7-8 | stranded-column and mixed-pair faults fixed as properties; `FOLD_BY_DISTANCE` OFF |
| R4 Organized indent | CAPPED | 9-10 | fold + in-column indent built with a matrix-header guard; `ORGANIZED_INDENT_FOLD` OFF |
| R5 Colour and inset | DONE | 11-12 | `PAINT_ORDER_FILLS` **ON**, `FIGURE_GAP_ACROSS_PAGES` **ON**; I31 utep = checker fault, fixed |
| R6 Live read | CAPPED | 13-14 | `LEDGER_READINGS` **ON** (the live path now reaches the ledger rule); `DATE_ORDER` **ON** (0 live acts) |
| R7 Paragraphs in both downloads | CAPPED | 15-16 | `PROSE_BETWEEN_ANY_ORIGIN` built, OFF: figure values on short lines still lost |
| R8 Final | DONE | 17-18 | DEV checker 0 TRUE rises, held-out I30 1 -> 0 (run 17); full suite 8,511 passed, 0 failed (run 18) |

## Switches: ON / OFF and why

| switch | file | state | reason |
|---|---|---|---|
| `OUTSIDE_TABLE_OWN_TEXT` | `as_printed.py` | ON | text beside a table, outside its gutter, keeps its own columns; gates passed run 4 |
| `PAINT_ORDER_FILLS` | `as_printed.py` | ON | the rectangle painted last over a word decides its background; gates passed run 11 |
| `FIGURE_GAP_ACROSS_PAGES` | `as_printed.py` | ON | one figure-gap decision per printed column across pages (I30); gates passed run 12 |
| `LEDGER_READINGS` | `two_readers.py` | ON | live photo reads now reach the ledger (balance) rule; run 13 |
| `DATE_ORDER` | `two_readers.py` | ON | a doubtful date breaking its sorted column is put back by one confusable digit, marked; 0 live acts; run 14 |
| `LEVEL_ODD_BOXES` | `perception.py` | OFF | per-pair twin rises (photo_carson AP, scan_utep/scan_carson Org, ou AP) |
| `SECTION_GAP` | `as_printed.py` | OFF | the pitch threshold sits inside twin pitch noise (isu, tcnj) |
| `CENTRED_TITLE` | `as_printed.py` | OFF | twin-neutral; the digital gate was never run |
| `SCAN_STROKES` / `SCAN_WEIGHT_FLOOR` | `perception.py` | OFF | printed line weight is not recoverable from scan pixel width (classes overlap completely) |
| `FOLD_BY_DISTANCE` | `column_fold.py` | OFF | scan_utep Organized +1 (a 0.2 pt near-tie); DEV moves not all judged |
| `ORGANIZED_INDENT_FOLD` | `structure_engine.py` | OFF | owed: 1-char floor sensitivity, Organized checker before/after, full-DEV Organized build |
| `PROSE_BETWEEN_ANY_ORIGIN` | `structure_geometry.py` | OFF | loses figure values on short lines (H24B `16054`, fidelity `19790`, boa `6`/`7`, SampleBill `22`) |

## The twin table (frozen readings, 26 pairs), before T23 -> after

Final code, all switches at their committed state: `python -m tests.test_twin_parity` -> `docs/t23_check/f_twin.md` (R8 run 1).

| output | same columns | same rows | same merges | pairs with 0 structure | reading | structure | moved (other column) | bordered D/S | border gap |
|---|---|---|---|---|---|---|---|---|---|
| Organized before (= T22 after) | 14 | 7 | 24 | 3 | 242 | 2,435 | 1,921 (386) | - | - |
| Organized after | 14 | 7 | 24 | 3 | 242 | **2,435** | 1,921 (386) | 17/5 | 12 |
| As Printed before (= T22 after) | 14 | 7 | 7 | 1 | 264 | 2,434 | 1,731 (970) | 3,833/566 | 3,267 |
| As Printed after | 14 | 7 | 7 | 1 | 265 | **2,407** | 1,711 (954) | 3,828/566 | 3,262 |

All of the As Printed drop is `OUTSIDE_TABLE_OWN_TEXT` (run 4). The other ON switches are not twin structure classes (fills, insets) or act on the live read only (`LEDGER_READINGS`, `DATE_ORDER`; the twins replay frozen readings). Reading +1 on As Printed: not traced. With every OFF switch ON alone the best measured were `PROSE_BETWEEN_ANY_ORIGIN` (AP 2,300, but a figure value is lost on DEV) and none of the R1/R3/R4 switches lowered the total without a per-pair rise.

## DEV, T22 final -> T23 final (checker)

Full DEV build `docs/t23_check/f_dev` (306 built, 0 failed). Checker `docs/t23_check/f_dev_chk.*` vs `docs/t22_check/f_dev_chk.*`, As Printed / Organized: I2 2/2 -> 4/4; I18 100/73 -> **99**/73; I19 109/81 -> 110/82; I30 1/0 -> **0**/0; I31 278/272 -> **0/0**; every other invariant equal (I17 4,529 = 4,529).

- I2 +2/+2, I19 +1/+1: all photo_carson_bank_6pg. The workbook now shows `$14,365.21` (the digital twin's printed figure, proved by the ledger rule, R6 run 13); the checker's own OCR reads `$14,355.21`. Same class as T22 run 29's `7,187.52`. **CHECKER.**
- I18 -1: isu_paycheck As Printed 12 -> 11 columns (`OUTSIDE_TABLE_OWN_TEXT`). I30 -1: mammoth col 4 (`FIGURE_GAP_ACROSS_PAGES`). I31 -278/-272: the run 12 checker fix and `PAINT_ORDER_FILLS`.
- **0 TRUE rises.**

Golden vs T22 final (`docs/t23_check/f_golden.txt`): 9 of 306 workbooks change. H25B 7, SampleBill 1,388, boa 17, cfpb_poster 11, isu 639 (As Printed; = run 4's judged counts exactly: column moves, 0 values), fidelity 6,893 (As Printed; fills/fonts, run 11), mammoth 1 (inset, run 12), photo_carson As Printed 1,646 / Organized 8 (the ledger fix). Values (`tools/t21_dir_cmp.py`, `f_dir_cmp.txt`): only photo_carson changes value, `14355.21` and `$14.305.21` -> `14365.21` in both downloads (what the digital prints). photo_carson As Printed widens 13 -> 14 columns: the Debits box value is now a figure, not text, so it right-aligns into its own column; the box is chart text the digital As Printed does not write at all (S3a picture areas, NEEDS OWNER). Not a fault of a T23 rule.

## Held-out (measured once)

Build `docs/t23_check/f_held` (122 built, 0 failed, 61 documents). Checker ONCE (`docs/t23_check/f_held_chk.*`) vs T22 final (`docs/t22_check/f_held_chk.*`), As Printed / Organized: **every invariant equal except I30 1 -> 0**: T22's one TRUE held-out fault (long_digital_25pg column F, page 16 figures one character in from page 15) is gone. That is `FIGURE_GAP_ACROSS_PAGES` working on a document it was never tuned on. I17 2,467 = 2,467; long_scan_25pg Organized I5 39 (unchanged; no T23 step aimed at it).

## Full backend suite

Run ONCE on the final code (`python -m pytest -q -p no:cacheprovider`, `docs/t23_check/suite.log`): **8,511 passed, 0 failed, 0 errors**, 64 skipped, 1 deselected, 22 xfailed, 4,158 s (1:09:18). T22: 8,452 passed, 2 stale failures (fixed since). Nothing to classify.

## What the owner should test

1. **Photo of the Carson bank statement** (`photo_carson_bank_6pg`), both downloads: the balance figure reads `14,365.21` (what the digital prints; T22 gave `14,355.21` / `$14.305.21`). On a LIVE upload, not only the frozen capture: this is the R6 fix.
2. **ISU paycheck, digital, As Printed** (`isu_paycheck`): the text beside the earnings table keeps its own columns, sheet is 11 columns wide (T22: 12), no value moved row.
3. **Fidelity statement, digital, As Printed**: cells that sat inside a black frame with a white box painted over it are now unfilled with dark text, as printed (T22: black fill, white text, e.g. N12 `6067.89`). No value changes.
4. **Multi-page digital statement, As Printed** (`mammoth_2pg`, and any long statement whose figure column runs across pages): figures after the page break carry the same inset as the figures above them (T22: `649.37` D43 one character further left than D7:D34).
5. **CFPB closing disclosure H25B, SampleBill, boa, cfpb poster, As Printed**: column moves only (text beside a table). Open each next to the PDF and say whether the new columns read better or worse; zero values changed.

## NEEDS OWNER

- R2: printed line weight on scans needs a second signal (grey level across the line before binarisation), or accept thin-for-all on scans.
- R6: the evidence date `07/06` lies IN order between `07/05` and `07/08`; no order rule can re-read it without a prior (a guess).
- R6: daily balance `$2,886.23` read `2686.23` - no movement column beside it, no equation.
- R6: S2 garbled labels (`Toeoe s`, `eest`, `Debite`) - no general reading rule tried.
- R7: `PROSE_BETWEEN_ANY_ORIGIN` would make the digital As Printed drop running fine print like the scan does, but loses figure values on short lines. Owner: accept a rule that reads every line of a region for figures (built nowhere yet), or keep the fine print in the digital download.
- R1/R3/R4: `LEVEL_ODD_BOXES`, `SECTION_GAP`, `CENTRED_TITLE`, `FOLD_BY_DISTANCE`, `ORGANIZED_INDENT_FOLD` built and OFF; each needs one more gated run (reasons in the switch table). Owner decides whether a later loop takes them.
- Not in this loop: recording scan members with the digital template (live calls), logo/letterhead words on scans (S3a picture areas), frontend.
