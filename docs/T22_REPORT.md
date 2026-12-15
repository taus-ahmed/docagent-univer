# RUN T22 - SCAN PARITY - report

The owner's standard: a digital document and a scan or photo of the SAME document give the SAME workbook in every download. Only reading differences are allowed (listed apart); every structure difference is a fault. Scans and digital share ONE layout stage; reading is the only scan-specific part.

No model call in the whole run (replay only), nothing pushed, nothing deployed. Every step's detail, gates and EYEBALL list is in `docs/T22_PROGRESS.md` (runs 1-32).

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
| 9 Final | DONE | 30-32 | DEV rises classified (0 TRUE; 3 TRUE in the new I31, 1 TRUE in held-out I30, both listed); held-out I17 2,490 -> 2,467 (IS-* footer) |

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

Full DEV build `docs/t22_check/f_dev` (306 built, 0 failed). Checker `docs/t22_check/f_dev_chk.*` vs `docs/t21_check/p8_dev_chk.*`: I2 1/1 -> 2/2; I4 40/12 -> 38/12; I5 14/4 -> 15/5; I13 0/0 -> 0/1; I17 4,513 -> 4,529; I19 107/79 -> 109/81; all other old invariants equal. New: I30 1/0, I31 278/272 -> **4/1** after a checker fault was fixed (run 31: the writer and the checker turned the page's 0-1 colour into 8-bit numbers differently, so the same ink was off by one step per channel; `same_colour`, unit-tested).

Classified (runs 31-32), 0 TRUE among the rises:
- I2, I5, I19 +1 each: photo_carson_bank_6pg, the figures fixed in step 8 (`7187.52`, `6682.22`); the checker's own OCR reads them differently. CHECKER.
- I13 Org +1: fidelity_brokerage right-aligned dashes, judged CHECKER in run 20.
- I17 +16: both carson scans now list the repeated page-2 table heading on Layout check, the same as the digital twin already did. A parity improvement; I17 counts only data sheets.
- I31, 5 left: **3 TRUE** on fidelity_brokerage As Printed (N12, T15, N62, also G12's label): white bold text on a solid black cell. The page draws each screenshot frame as a black rectangle with a white rectangle painted on top of it, 7 pt smaller (a drop shadow). The fill picker takes the black one under the white one, and the font is then made white to contrast with it. What should happen: the rectangle painted LAST over a word decides its background. Not fixed in the final step (NEEDS OWNER / next loop, below). utep_paystub Org F11 / AP M9 (value 0, font 695970 where the page prints 4A4D65): not traced.

Open, found in step 9: run 29's ledger fix (photo_carson `Checks/withdrawals` 14,365.21) holds on the frozen capture but not on a live read of the photo (still 14355.21). Run 28's sign fix holds live. Not traced: it needs a live OCR session.

## HELD OUT (61 documents), measured ONCE

Build `docs/t22_check/f_held` (122 built, 0 failed). Checker `docs/t22_check/f_held_chk.*` vs `docs/t21_check/p8_held_chk.json` (T21 final), As Printed / Organized:

| invariant | T21 | T22 |
|---|---|---|
| I4 | 13 / 1 | 13 / 1 |
| I5 | 15 / 39 | 15 / 39 |
| I15 | 16 / 15 | 16 / 15 |
| I17 (one download only) | 2,490 | **2,467** |
| I18 | 20 / 7 | 20 / 7 |
| I19 | 18 / 17 | 18 / 17 |
| I21 | 12 / 7 | 12 / 7 |
| I30 (new in T22) | - | 1 / 0 |
| I31 (new in T22) | - | 0 / 0 |
| every other | 0 / 0 | 0 / 0 |

- **IS-* footer (step 2), measured on held-out for the first time:** all five IS-* documents, I17 11 -> 6 each. `prepared`, `meridian` and one of the two `by` are no longer in one download only: the `Prepared by: <name>` line is now in both. The step-2 rule works on documents it was never tuned on.
- **long_scan_25pg Organized row offset (I5 39):** unchanged; no T22 step was aimed at it. Its I17 631 -> 633 (+2 words; the checker shows only 8 examples, so the two words are not identified).
- **I30 1 new:** long_digital_25pg As Printed column F rows 549-595: 14 figures inset 1 and 10 inset 0 in one column. Judged **TRUE (minor)**: rows 549-567 come from page 15 and rows 569-595 from page 16, and every figure ends at the same x on both pages (402.9 pt). So the per-column gap is measured page by page when it should be measured once for a column that runs across pages. Same class as the single DEV I30 (mammoth, run 20). Not fixed in the final step.
- No other per-document change on held-out.

## Full backend suite

Run once on the final code (run 32), `docs/t22_check/suite.log`: **8,452 passed, 2 failed, 64 skipped, 22 xfailed, 1 deselected, 3,933 s**. T21's 4 known failures (test_s3a_party_fit x2, test_t21_p1_sentences, test_t15_l2_indent) now pass.

The 2 failures were stale tests. Each still asserted a scan-only exit that step 4 deleted on purpose (run 10, d0b0333: bold/label pairs and overset take the digital branch on every page):
- `test_t21_p1_stacked::test_no_cut_without_the_gap_or_the_weight_or_on_a_scan`: a bold label beside its value on a scan was expected to stay uncut.
- `test_t21_p2_ladder::test_words_that_only_touch_or_are_read_from_a_scan_stay_together`: an overprinted scan line was expected to stay unsplit.

Both now assert the owner's rule instead: the scan gives what the same digital line gives. Both files pass (33 tests); no engine code changed. The suite was not re-run as a whole.

## Switches

ON: `TEXT_ONLY_KEEPS_PAIRS`, `INDENT_OWN_BLOCK`, `FIGURE_GAP_PER_COLUMN`; plain fixes (no switch): D5, D6 (a)(b), step 6 jitter and furniture text, step 8's three reading rules.
OFF (built, measured, a TRUE fault or a twin rise keeps them off): `LEVEL_ODD_BOXES` (step 3), `SCAN_STROKES` (step 5), `SECTION_GAP` + `CENTRED_TITLE` (D2), `FOLD_BY_DISTANCE` (D3). `FIGURE_EDGE_INSET` (D4 first design) rejected.

## Not fixed (and why), and NEEDS OWNER

- **Audit step 8 (NEEDS OWNER):** record the scan members with the digital member's template so that the template download and Download Excel enter I29. It needs live model calls (cents to a few dollars) and the owner's approval.
- **Switches OFF** (above). Each is built and measured, and each is blocked by a fault stated as a property: line boxes in the reader (`LEVEL_ODD_BOXES`, `SECTION_GAP`, `CENTRED_TITLE`), line weight on scans (`SCAN_STROKES`), a column gained on a dense page (`FOLD_BY_DISTANCE`). Each needs a reader input before it can go ON.
- **D1 Organized half** (an indented line stays in the label column with an indent, decided per block): not built. NEEDS OWNER.
- **S3a `picture_areas` on scans** (logo words, `FDIC`, `EST. 1886` on carson pages): not built; it is a reader input. NEEDS OWNER.
- **Step 7 (paragraph rows, `$ 5 3 d e` junk on scans):** two reader rules measured and rejected (a width rule drops real digits). Open.
- **D6:** 2 content_check marks on right cells remain (target 0).
- **Live photo ledger (step 8):** see the DEV section. Open.
- **fidelity_brokerage black cell (TRUE, found in step 9):** when the page paints a rectangle over another, the topmost one should decide the background. Next loop.
- **I30 figure inset across pages (TRUE, minor, held-out long_digital_25pg):** a column that runs across pages gets a different inset on each page even though the figures end at the same x. The gap should be measured once per column, not per page. Next loop. DEV mammoth I30 and I31 utep: not judged.

## Prompt faults written during T22

- Step 9's cap of 3 runs does not fit the held-out build (~1.5-2 h), the suite (~1-2 h) and the report on this machine. Corrected plan: `T22_ALL_DONE.txt` is written only once `suite.log` has a result line, even if that is in a later invocation.
