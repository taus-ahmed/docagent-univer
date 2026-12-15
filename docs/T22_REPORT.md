# RUN T22 - SCAN PARITY - report (DRAFT: DEV checker, held-out and suite sections are filled in step 9)

The owner's standard: a digital document and a scan or photo of the SAME document give the SAME workbook in every download. Only reading differences are allowed (listed apart); every structure difference is a fault. Scans and digital share ONE layout stage; reading is the only scan-specific part.

No model call in the whole run (replay only), nothing pushed, nothing deployed. Every step's detail, gates and EYEBALL list is in `docs/T22_PROGRESS.md` (runs 1-30).

## What is DONE and what is not

| step | result | runs | what moved |
|---|---|---|---|
| 1 Twins as a permanent check | DONE | 1 | `docs/twins.json` (26 pairs), frozen readings, `tests/test_twin_parity.py` + ratchet, checker I29 TWIN, layout-OCR lint (34 sites) |
| 2 IS-* footer (`Prepared by:` + value) | DONE | 2 | `TEXT_ONLY_KEEPS_PAIRS` ON; 0 DEV cells changed; held-out effect below |
| 3 size_em + one line builder | CAPPED, switch OFF | 3-7 | `LEVEL_ODD_BOXES` built (S5.1-S5.3 fixed with it ON), OFF: a TRUE header split on isu_paycheck |
| 4 Delete layout OCR branches | CAPPED | 8-10 | bold/label pairs, one-height records, overset deleted; lint 34 -> 30; gap bands and box starts rejected (twins worse) |
| 5 scan_lines emits rules/strokes | CAPPED, switch OFF | 10-11 | `SCAN_STROKES` built (AP border gap 3,267 -> 2,012 with it ON), OFF: line WEIGHT on scans (thin lines read medium/thick) |
| D1 Indent | DONE (As Printed) | 12, 13, 16 | `INDENT_OWN_BLOCK` ON; 0 value changes; Organized half OPEN (NEEDS OWNER) |
| D2 Section gaps, centred titles | CAPPED, switches OFF | 14-15 | `SECTION_GAP`, `CENTRED_TITLE` built, OFF (twins put section rows in different places: reader line boxes) |
| D3 Columns by position | CAPPED, switch OFF | 17-18 | `FOLD_BY_DISTANCE` built (tcnj target moved), OFF: fiserv gains a column, a type change on the photo |
| D4 Cell alignment and inset | DONE | 19-20 | `FIGURE_GAP_PER_COLUMN` ON; checker I30 new (15 -> 1 on the ratchet subset) |
| D5 Colour of a figure | DONE | 21 | plain fix; checker I31 new (AP 31 -> 3, Org 14 -> 0) |
| D6 Review marks and Legend | CAPPED | 22-23 | one note per sheet for a document doubt; "in no cell" checked; no DRAFT/model in layout downloads; sum check one table one page; page text settles a grounding doubt; 2 content_check marks on right cells remain |
| 6 Furniture / repeat tolerance | CAPPED | 24-25 | reader states its jitter; furniture read past gaps/stops; twin structure Org 2,515 -> 2,435, AP 2,539 -> 2,434; `picture_areas` NOT built (S3a, NEEDS OWNER) |
| 7 Paragraph filter by geometry | CAPPED, no change | 26-27 | two reader candidates measured and REJECTED (a width rule loses real digits) |
| 8 Reading ladder | CAPPED | 28-29 | sign read as a digit; balance-forward solve; same figure printed twice; twin reading Org 245 -> 242, AP 267 -> 264 |
| 9 Final | see below | 30- | |

## The twin table (frozen readings, 26 pairs), before T22 -> after

| output | same columns | same rows | same merges | pairs with 0 structure | reading | structure | moved (other column) |
|---|---|---|---|---|---|---|---|
| Organized before (= before step 3) | 14 | 7 | 24 | 3 | 231 | 2,515 | 1,920 (388) |
| Organized after | 14 | 7 | 24 | 3 | 242 | **2,435** | 1,921 (386) |
| As Printed before (= before step 3) | 14 | 7 | 7 | 1 | 271 | 2,539 | 1,795 (972) |
| As Printed after | 14 | 7 | 7 | 1 | 264 | **2,434** | 1,731 (970) |

By step: steps 2-5 and D1-D6 0 (shipped changes are not I29 classes, or the switch is OFF); step 6 -80 / -105 (all four carson scan workbooks; Organized reading 231 -> 245 because cells that now line up with the digital are compared and their reading differences counted); step 8 reading -3 / -3. Borders (As Printed): bordered cells digital/scan 3,833 / 566, gap 3,267, 9 pairs bordered alike (unchanged; `SCAN_STROKES` OFF). Lint ratchet (layout functions that test OCR): 34 -> 29.

Per pair (run 30): `python -m tests.test_twin_parity` (prints the table); stored in `local_docs/t22_parity/s9_twin_table.txt`.

## DEV, T21 final -> T22 final (checker), As Printed / Organized

Full DEV build `docs/t22_check/f_dev` (306 built, 0 failed). Checker `docs/t22_check/f_dev_chk.*` vs `docs/t21_check/p8_dev_chk.*`: I2 1/1 -> 2/2; I4 40/12 -> 38/12; I5 14/4 -> 15/5; I13 0/0 -> 0/1; I17 4,513 -> 4,529; I19 107/79 -> 109/81; all other old invariants equal. New: I30 1/0, I31 278/272. Classification TRUE vs CHECKER: (step 9, run 2).

Open, found in step 9: run 29's ledger fix (photo_carson `Checks/withdrawals` 14,365.21) holds on the frozen capture but not on a live read of the photo (still 14355.21). Run 28's sign fix holds live.

## HELD OUT (61 documents), measured ONCE

(step 9)

## Full backend suite

(step 9)

## Switches

ON: `TEXT_ONLY_KEEPS_PAIRS`, `INDENT_OWN_BLOCK`, `FIGURE_GAP_PER_COLUMN`; plain fixes (no switch): D5, D6 (a)(b), step 6 jitter and furniture text, step 8's three reading rules.
OFF (built, measured, a TRUE fault or a twin rise keeps them off): `LEVEL_ODD_BOXES` (step 3), `SCAN_STROKES` (step 5), `SECTION_GAP` + `CENTRED_TITLE` (D2), `FOLD_BY_DISTANCE` (D3). `FIGURE_EDGE_INSET` (D4 first design) rejected.

## Not fixed (and why), and NEEDS OWNER

(step 9)
