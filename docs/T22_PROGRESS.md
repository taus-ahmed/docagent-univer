# RUN T22 PROGRESS

## Run 1 - Step 1 TWINS AS A PERMANENT CHECK - DONE

No engine change (only tests/, tools/, docs/, CLAUDE.md). No model call, nothing pushed.

What changed:
- `docs/twins.json` - the manifest: 26 pairs (scan member, digital member or its cut first pages, sha256 of both files, kind photo/scan, pages; `ground_truth: false` for isu_paycheck, whose "digital" text layer was itself OCR). Test data only.
- `tests/harness/twin_frozen.py` - FROZEN READINGS: captures what the reading stage hands the layout stage at four seams (`perception.read_document`, `perception.ocr_words` incl. scan_lines' edges, `picture_text.read`, `two_readers.reconcile_perception` incl. the pages it corrects; a page it re-lined is re-lined LIVE on replay). Everything after reading runs live (ocr_pages' line builder, letter spacing, tall fields, scan_noise, ruled rows, both layout engines). A seam asked for something not captured is a MISS, never a silently skipped page.
- `tests/fixtures/twins/*.pkl.gz` - 47 frozen readings (26 scans + 21 digital/cut), 1.0 MB in total.
- `tools/t22_scan_parity.py` - new `freeze [--force]` (re-freezes only when the READING stage changes; self-check: each member's replayed Organized workbook must equal the live one) and `frozen [--md --json]` (the twin table from frozen readings, no OCR, no PDF). `frozen_counts()` is shared by the test and the checker.
- `tools/fidelity_check.py --set twins [--examples N]` - checker invariant **I29 TWIN**: per pair and download, structure differences by class (moved, other column, split, joined, type/format, extra, missing) as breaches, reading differences listed with both readings (not breaches). First output: `docs/t22_check/i29_step1.md`.
- `tests/test_twin_parity.py` - per pair (26 parametrized), fails when a pair's structure count rises above `tests/fixtures/twins/ratchet.json`; `test_ratchet_is_current` fails when a count went DOWN without lowering the ratchet (`python -m tests.test_twin_parity --write`); synthetic test that a missing OCR reading is a loud miss.
- `tests/test_layout_ocr_lint.py` + `tests/fixtures/layout_ocr_ratchet.json` - no NEW `origin == "ocr"` / `page.get("ocr")` / `page["ocr"]` / `style_unknown` in a layout function. AST-based, per function. Allowed: reading modules (ocr_source, ocr_rapid, scan_noise, two_readers, third_reader, scan_lines, scan_worker, ink_weight, picture_text), perception's OCR functions, review marking (`_second_reading`, `mark_review_cells`, `scan_rules`), slot path (extractor, slot_extractor), the checker (fidelity_invariants), timings. **Ratchet today: 34 sites** in 30 functions (as_printed 9, structure_engine 8, perception 7, structure_geometry 3, title_lines 2, overset 2, box_starts/boxed_form/page_model 1 each). Synthetic test: a new branch in a layout module is caught, the same text in scan_noise is not.
- `docs/SCAN-PARITY-RULE.md` (the §6c rule text + how it is enforced) and the same rule in `CLAUDE.md` Common Gotchas (first bullet).

Gates:
1. Unit tests: `tests/test_twin_parity.py tests/test_layout_ocr_lint.py` 32 passed (2 min 9 s; the frozen build of 47 members x 2 downloads is most of it).
2. Digital unchanged: no file the engine imports changed (backend/ untouched), so Organized / As Printed / template download / Download Excel are unchanged by construction; no rebuild needed.
3. Parity ratchet - baseline set, and the frozen replay reproduces the audit's numbers exactly:

| output | pairs | same columns | same rows | same merges | pairs with 0 structure | reading | structure | moved (other col) |
|---|---|---|---|---|---|---|---|---|
| Organized | 26 | 14 | 7 | 24 | 3 | 231 | 2,515 | 1,920 (388) |
| As Printed | 26 | 14 | 7 | 7 | 1 | 271 | 2,539 | 1,795 (972) |

   Replay fidelity: all 47 members "replay identical" (live build vs replay, cell for cell; local_docs/t22_parity/freeze2.log). Live OCR = the audit's build on scan_ccsu_invoice and photo_carson_bank_6pg (Tesseract is deterministic here).
4. Checker: no engine change, so no new breach possible; I29 baseline organized 2,515 / as_printed 2,539.

Found on the way (fixed in the harness, not the engine): `two_readers.reconcile_perception` MUTATES the pages (corrected words, marks taken off, re-lining). The first freeze captured only its returned doubts, and carson photo replayed 182 / 995 cells off. The capture now keeps each page's post-reconcile state; all 47 identical after.

Notes / PROMPT FAULT: none. Caveat: the test was not run with `DOCAGENT_REPLAY_ENV=skip` (the shell refused to set the variable); it uses no replay cache, Poppler or Tesseract and carries no `replay` marker, so CI's skip policy does not touch it. CI cost: about 2 minutes on one shard.
Not done here (by the prompt's design): the nightly re-reading job of §6a (slow, reads the scans again); the template download and Download Excel in I29 (NEEDS OWNER, audit step 8).

NEXT RUN: step 2, IS-* footer (`label:` + value footer line kept by the text-only-page rule after the Phase 3 split), DEV only, no held-out.

EYEBALL:
- `docs/twins.json`: 26 pairs; e.g. `scan_carson_bank_6pg.pdf` paired with `carson_bank_6pg.pdf`, `fiserv_merchant_5pg.scan.pdf` with the cut first page `fiserv_merchant_5pg.first1.pdf`.
- `docs/t22_check/i29_step1.md`, first line: `I29 | organized 2515 | as_printed 2539`; the photo_carson Organized line lists `'$14,365.21'` (digital) vs `'$14,355.21'` (scan) as a READING difference, not structure.
- `docs/t22_check/i29_step1.md`: `mammoth_2pg.scan` shows `I29 0` in both Organized and As Printed (a clean scan already matches its digital twin).
- Run `backend\.venv\Scripts\python.exe -m pytest tests/test_twin_parity.py -q`: 29 passed. Add `if w.get("origin") == "ocr": pass` to any function in `backend/engine/structure_engine.py` and `tests/test_layout_ocr_lint.py` fails naming that function.
- `CLAUDE.md`, Common Gotchas, first bullet: "Scans and digital documents share ONE layout stage."

## Run 2 - Step 2 IS-* FOOTER - DONE

No model call, nothing pushed. Held-out documents NOT opened or measured (their effect is measured once in step 9).

What changed:
- `backend/engine/structure_engine.py`: new `_field_pair(rest, label_counts)` + `_label_counts(pages)` + `_is_label` / `_cell_text` / `_SPOKEN`; switch `TEXT_ONLY_KEEPS_PAIRS` (ON). In `_prose_out`, the T15 L5 text-only-page rule no longer removes a page whose remaining cells hold a FILLED FIELD: a label (at most 5 words, ends in `:`) standing ONCE as a label in the whole document, with its value in the next column of its row; the value is not a label, holds a letter/digit, and does not read as a sentence (ends in `!` `?` `…` or a lower-case word + `.`/`;`, or opens with a bracket/quote). Punctuation and geometry only, no label word tested. Only `_prose_out` changed, and its only caller is the Organized layout (`structure_engine.py:~6010`, `if not include_paragraphs()`).
- `tests/test_t22_s2_field_pair.py` (19 tests, synthetic cells): the footer pair keeps its page (heading stays, paragraph still leaves, no TEXT_ONLY reason); **with the switch OFF (= old code) the page is dropped**; an empty field / two labels / a long lead-in / a value two columns away or on another row are not pairs; a script page (`ANNA:` x2, `BEN (laughing):` | `Is that so?`, `Sound cue:` | `(a door opens...)`) is still text-only; a label named on another page is not a field; 10 value shapes (firm names incl. `Smith & Co.` are fields; `Thank you!`, `Outside rural ambience.`, `(breaking in)...` are not); ships on.
- `docs/HOW_LAYOUT_ENGINE_WORKS.md`: the rule, one bullet.

Design history (in this run): the first version (any `label:` + next cell) added 89 cells to **fdic_checks** Organized - a podcast script whose dialogue pages (`DARRYL:` | `(breaking in) Of course...`, `KELLY:` | `OK.`) were text-only and came back as broken stubs. That is not a filled field, so the rule was narrowed (label named once in the document; value not a sentence) and fdic_checks returned to cell-identical. Rejected, not shipped with a note.

Gates:
1. Unit tests: `test_t22_s2_field_pair.py` + `test_t15_l5_furniture.py` 30 passed; the `_prose_out` family (`test_t21_7b_prose_first_line`, `_panel_own_figures`, `_fused_runs`, `_prose_next_line`, `test_t21_p1_choices`, `test_t14_p1_headings`, `test_t9_stage4_regular`) 93 passed on the final code (docs/t22_check/s2_family_tests.log).
2. Digital unchanged: full DEV Organized build of the first version (docs/t22_check/s2_dev, 153 built, 0 failed, 862 s) vs `docs/t21_check/p8_dev` (the T21 final build = this branch's HEAD, see PROMPT FAULT): golden_diff 152 of 153 workbooks cell-identical (docs/t22_check/s2_golden_org.txt), only fdic_checks differed; after the narrowing fdic_checks rebuilt (s2b_dev): 317 cells, **0 differences**. The narrowing keeps a subset of the pages the first version kept, so the other 152 stay identical. As Printed: `_prose_out` is not on its path (it keeps text-only pages), not rebuilt. Template download / Download Excel: the slot path never calls `_prose_out`, so golden not run (see PROMPT FAULT).
3. Parity ratchet: `tests/test_twin_parity.py` + lint 32 passed, incl. `test_ratchet_is_current` (no count moved). Twin totals before = after: Organized 26 pairs, same columns 14, same rows 7, same merges 24, 0-structure pairs 3, reading 231, structure 2,515; As Printed 14 / 7 / 7 / 1 / 271 / 2,539. Expected: the fault is digital-only and no twin member has a footer pair on a text-only page; the ratchet did not go DOWN, which this step's target does not ask for.
4. Checker: every DEV workbook (digital and scan) is cell-identical to the baseline, so no invariant count can move: no new breach (baseline r108_c29n_dev132.json / p8_dev_chk.json).

PROMPT FAULT (gate 2 and gate 3 for a step that fixes a DIGITAL fault): step 2 is meant to change digital Organized (the IS-* footer), so "digital cell-identical" cannot be a hard gate for it, and "structure total must go DOWN" does not apply to a fault with no twin. Corrected gate used: every DEV digital change is listed and judged; a change that is not the targeted fault is redesigned (fdic_checks was). Result: zero DEV changes, the fix reaches only the held-out IS-* (measured in step 9). Also: the baseline named in the prompt (dev132 / dev121m) predates the fix/ci-red merge (4 Organized workbooks differ, T21_PROGRESS run 111); the T21 final build `docs/t21_check/p8_dev` IS this branch's HEAD before T22 and was used. Golden diff for the template download / Download Excel: `structure_engine` is imported by `perception_store.plan_pages` during extraction, but the changed function only runs inside the Organized builder; no replay golden run (80 documents) was spent on it. If the owner wants it run anyway: `t18_golden.py --only v2 --mode replay` vs docs/t20_golden/base/v2.

NEXT RUN: step 3, `size_em` at the reader boundary + one line builder (S5.1, S5.2, S5.3, S5.8 on the carson pair).

EYEBALL:
- `tests/test_t22_s2_field_pair.py::test_the_old_rule_dropped_the_pair` - set `TEXT_ONLY_KEEPS_PAIRS = False` in structure_engine.py and the footer page is empty; True (shipped) keeps `Reviewed by:` | `Northwind Partners LLP`.
- fdic_checks Organized (any build of this commit): the sheet ends at row 101 with `Layout check` listing the dialogue pages as text-only; NO `DARRYL:` / `KELLY:` rows on the data sheet.
- In step 9 (held-out, not opened now): IS-2023-ANNUAL Organized, page 2 footer should show `Prepared by:` | `Meridian & Associates CPA` on the data sheet, and the `Unaudited unless ...` sentence listed on Layout check, not on the sheet.
- `docs/t22_check/s2_golden_org.txt`: `153 workbooks ... differences in 1 workbooks` (fdic_checks, first version); after the narrowing, `golden_diff.py docs/t21_check/p8_dev docs/t22_check/s2b_dev --match "fdic_checks.*regular"` gives 0 differences.

## Run 3 - Step 3 SIZE_EM + ONE LINE BUILDER - PARTIAL (run 1 of 2)

No model call, nothing pushed. Held-out not opened.

Evidence first (frozen carson photo, `ocr_words` output): S5.1/S5.2/S5.3 are NOT a tolerance problem. The words that split their line have a box of the WRONG HEIGHT with the RIGHT centre: `balance` t557-572 (15 pt) beside `Previous` t561-568 (7.5 pt), centres both 564.5; `W` 14.7 pt and `Main` 4.5 pt beside `122` 8.3 pt, centres 142.5/141/143; p2 `NBR` 15.7 pt beside `131` 8 pt. The inflated box moves the baseline 4 pt and the line splits. Converting ink to em would not fix it: the OCR tolerance (0.5 x ink height ~ 0.35 em) is already about the text one (1/3 em).

What changed:
- `backend/engine/perception.py`: new `level_odd_boxes(words)` (reading, called in `ocr_pages` before `side_zone`/`_lines_for` on pages read by OCR; NOT on picture pages of digital documents) + switch `LEVEL_ODD_BOXES`, **shipped OFF** (reason below). Rule: an OCR word box more than 1.4x / less than 0.7x the height of the nearest NORMAL-height word (0.7-1.4x page median) within 3 median heights left/right, centres within 0.35 median, one box nesting in the other: takes that word's top/bottom/baseline/size; x and text stay; `box_levelled` marks it. Geometry only.
- `tests/harness/twin_frozen.py`: HARNESS FAULT fixed: the replay of `two_readers.reconcile_perception` overwrote each page's words with the captured (freeze-time) words, so ANY reader-boundary change made before reconcile was invisible in replay (my first measurement showed carson unchanged). Levelled geometry is now carried onto the captured words by id (reconcile changes texts and marks, never boxes). No effect when nothing is levelled (OFF = ratchet exactly).
- `tests/test_t22_s3_level_boxes.py` (7, synthetic): the old reading splits the line; the inflated box is levelled and the line is one; a shrunk box inside its neighbour; a 24 pt heading on a caption's baseline is NOT levelled; a far word is no neighbour; text-layer words untouched.
- `tests/test_layout_ocr_lint.py`: `level_odd_boxes` on the allowed list (a reading function).
- `tools/t22_frozen_switch_off.py`, `tools/t22_classdiff.py`: same-harness before/after by class.

Gates:
1. Unit: new 7 + lint 3 + twin parity 29 = 39 passed.
2. Digital unchanged: by construction (only words on pages read by OCR; picture pages of digital documents deliberately excluded) and the switch is OFF; DEV digital rebuild NOT run this run. Golden diff NOT run (perception.py is imported by the slot path's perception_store; with the switch OFF nothing can differ). Both are owed before the switch goes ON.
3. Parity, switch ON vs OFF (same harness; docs/t22_check/s3_level_off.json / s3_level_on.json/.md):

| output | same columns | same rows | same merges | 0-structure pairs | reading | structure | moved (other col) |
|---|---|---|---|---|---|---|---|
| Organized OFF (= ratchet) | 14 | 7 | 24 | 3 | 231 | 2,515 | 1,920 (388) |
| Organized ON | 15 | 7 | 25 | 3 | 228 | 2,505 | 1,919 (384) |
| As Printed OFF (= ratchet) | 14 | 7 | 7 | 1 | 271 | 2,539 | 1,795 (972) |
| As Printed ON | 14 | 7 | 7 | 1 | 268 | 2,491 | 1,740 (959) |

   Better: garcia As Printed 129->73, fiserv 116->106 / 108->105, 1099 ellis 51->45 / 61->57, carson Organized 529->525. WORSE (why it ships OFF): scan_utep Organized 104->111 (moved +6), photo_carson As Printed 596->604 (moved +4, extra +5, but other column -13, split -2), isu As Printed 124->130 (ground_truth false), photo_irs_w2 Organized 56->59 (but its column count now EQUALS the digital, other column 6->3: a true improvement exposing row moves), ou As Printed 213->214. Not classified yet, so the gate "no pair worse without a stated true improvement" is not met for utep / carson AP / isu / ou.
   Targets with the switch ON, carson photo As Printed (frozen): S5.1 `A25=Previous balance` one cell (was `A25=Previous | B25=balance`); S5.2 `Credits` leaves the previous-balance row (row 26 alone; was H25 on it); S5.3 `I5=122 W Main` one cell (was `J5=122 W | K5=Main`); the digital twin shows `A23=Previous balance`, `G5=122 W Main`, no `Credits` cell there. S5.8 NOT moved: page 1's `NBR 131` boxes are normal height (B44 still its own row) - a wrapped-value join fault, not a box fault.
4. Checker: switch OFF, outputs identical to the baseline; nothing to re-check.

NEXT RUN (step 3, run 2 of 2): turn LEVEL_ODD_BOXES on locally (`tools/t22_classdiff.py docs/t22_check/s3_level_off.json <on.json>`), classify the utep Organized +7 and carson As Printed +8 cell by cell (row shifts from a line that is now ONE line are expected; extra cells are not); fix or narrow; then the DEV digital rebuild + golden, flip ON, lower the ratchet (`python -m tests.test_twin_parity --write`). Then S5.8 (wrapped `NBR 131` join on OCR) and the `size_em` boundary conversion (as_printed's 4 OCR_CAP_HEIGHT sites) if the run allows; otherwise CAP the step.

EYEBALL:
- `docs/t22_check/s3_level_on.md` last table: Organized structure 2,505, As Printed 2,491 (vs 2,515 / 2,539 OFF).
- `backend\.venv\Scripts\python.exe -m pytest tests/test_t22_s3_level_boxes.py -q`: 7 passed; `test_the_old_reading_split_the_line` shows `beta` on its own line without the rule.
- With `LEVEL_ODD_BOXES = True` in perception.py, `local_docs/t22_parity/cells.py photo_carson_bank_6pg_39c8b8cc carson.pdf as_printed 1 Main` prints `I5=122 W Main`; with 0 it prints `J5=122 W | K5=Main`.
- Shipped today, nothing changes in any download (switch OFF): carson photo As Printed row 25 still shows `Previous | balance` until run 4 turns it on.

## Run 4 - Step 3 SIZE_EM + ONE LINE BUILDER - CAPPED (run 2 of 2)

No model call, nothing pushed. Held-out not opened. `LEVEL_ODD_BOXES` stays **OFF** (reason under gate 4), so by the prompt's rule step 3 is not done: CAPPED.

What changed:
- `backend/engine/perception.py` `level_odd_boxes`, two narrowings found by classifying run 3's regressions:
  1. **The wrong box is the odder one**: a word is levelled only when its height is further from the page median (log ratio) than the neighbour it copies. Run 3 pulled a normal `the` (6.6 pt) onto a shrunk `eror,` (4.7 pt) on carson p5.
  2. **`_spans_two_lines`**: a swollen box that half-covers normal-height words from TWO printed lines (fine print set closer than the box is tall) is left as read, never levelled onto a guess.
- `tests/test_t22_s3_level_boxes.py`: +2 synthetic tests (9 total), each FAILS on the run-3 rule.
- Switch comment updated with the reason it is OFF.
- Local tools (git-ignored, local_docs/t22_parity/): `onoff.py` (scan workbook OFF vs ON cell by cell), `peeklev.py` (each levelled word and its neighbours), `exdiff.py` (compare classes OFF vs ON, examples), `frozen_on.py`, `whoocr.py` (which pages reach the levelling), `tl.py`, `chkdiff.py`.

Classification of run 3's worse pairs:
- scan_utep Organized +7: **a true join exposing a row offset**. The tall `MON-UTEP` box joins `Monthly`, giving `MON-UTEP Monthly` in one cell, exactly as the digital twin prints it (C3). The header block moves up one row, and the position-based comparator counts each shifted cell as "moved". Its only extra/missing change is the comparator re-pairing `Pav Group:` / `[Pay Period`. The remaining offset comes from the digital twin's lone `State` row 1, a separate fault.
- photo_carson As Printed +8: the targets are fixed (`122 W Main`, `Previous balance` no longer split; other column -13, split -2). The +5 extra are fine-print paragraph fragments on pages 5-6 (`to the`, `product to determine`), and paragraphs are junk in both states (S4, step 7). The boxes levelled there sit on the right line (checked word by word). The narrowings did not change this count.
- photo_irs_w2 Organized +3: the column count now EQUALS the digital twin (other column 6->3); row moves exposed.
- isu As Printed +6 (`ground_truth: false`) and ou As Printed +1 (other column 131->116 with the narrowings): not classified further.

Gates (switch ON, measured; then switched OFF):
1. Unit: level boxes 9 + lint 3 + twin parity 29 = 41 passed with the switch OFF (final code). Perception family (10 files) run with the switch ON: 155 passed (12 min 24 s; docs/t22_check/s3_family_tests.log).
2. Digital unchanged: full DEV build with ON (docs/t22_check/s3_dev, 306 built, 0 failed, 1100 s) vs docs/t21_check/p8_dev: golden_diff 50 of 306 workbooks differ (docs/t22_check/s3_golden_dev.txt), 25 documents. **Every one has pages the engine reads by OCR**: 15 scans/photos, 5 receipt JPGs, saltlake_paycheck (1 image page), and 4 PDFs with a text layer whose pages the engine nevertheless reads 100% by OCR (isu_paycheck, stanford_receipts_5pg p3, utah_paystub_1, utah_paystub_2; checked by `whoocr.py`: every word on the levelled page has origin ocr). The other 128 documents are cell-identical. No page read from a text layer changed.
3. Parity, switch ON (final rule) vs OFF (= ratchet; docs/t22_check/s3_level_on3.json):

| output | same columns | same rows | same merges | 0-structure pairs | reading | structure | moved (other col) |
|---|---|---|---|---|---|---|---|
| Organized OFF | 14 | 7 | 24 | 3 | 231 | 2,515 | 1,920 (388) |
| Organized ON | 15 | 7 | 25 | 3 | 228 | 2,503 | 1,917 (385) |
| As Printed OFF | 14 | 7 | 7 | 1 | 271 | 2,539 | 1,795 (972) |
| As Printed ON | 14 | 7 | 7 | 1 | 268 | 2,483 | 1,732 (943) |

   With the narrowings, ON vs run 3's ON: scan_carson Organized 450->448, utah_paystub_2 As Printed 35->27, ou As Printed other column 132->116. The ratchet is NOT lowered (switch OFF; test_ratchet_is_current passes on the OFF counts).
4. Checker, full DEV on the ON build (docs/t22_check/s3_dev_chk.out/.json) vs p8_dev_chk: falls in I4/I5/I18/I21 (circle_k Org I18 2->0, carson AP I4 1->0, utep Org I21 3->1, ellis Org I18 4->3, circuit_city Org I5 2->1). **New breaches, all on OCR-read documents, NOT YET CLASSIFIED TRUE vs CHECKER**:
   - I2 +2 per download: circuit_city_1987 (receipt photo) Org C27 / AP C22 shows `'9'`; isu_paycheck.scan Org F34 `'11206'`, D37 `'0.68'` (AP F30, E32).
   - I18 (columns over ceiling): isu_paycheck AP 1->3 (12 columns, ceiling 11), ou_check_stub.scan AP 1->2 (17-18 vs 14), photo_irs_1099nec_ellis AP 1->3 (7-9 vs 6).
   - I19: photo_carson AP 1->2 (row 222: headings with no rows under them; row 171 is the old breach).
   - I4 Organized total 12->13 and I17 As Printed 4513->4546: not traced per document.
   This is why the switch is OFF: the gate needs zero new TRUE breaches, and these are unclassified.

PROMPT FAULT (gate 2 wording): "digital DEV document" should mean "a page read from its text layer". Four DEV PDFs carry a text layer the engine rejects (it OCRs every word), so a reading-stage change moves them legitimately. Corrected gate used: no page read from a text layer changes.

NEXT RUN: step 4 (step 3 CAPPED). First, 20 minutes on the step 3 remainder: classify the 9 new breaches above (open the workbooks in docs/t22_check/s3_dev). If all are CHECKER/true-improvement, flip `LEVEL_ODD_BOXES = True`, `python -m tests.test_twin_parity --write`, record. Then step 4. S5.8 (`NBR 131` join) and the size_em conversion of as_printed's OCR_CAP_HEIGHT sites stay open; they belong to step 4's "one-height records / as_printed ink/size fallbacks" families.

EYEBALL:
- `docs/t22_check/s3_dev/scan_utep_paystub_10d9f84f.regular.xlsx` (switch ON build): D1 reads `MON-UTEP Monthly`, as the digital utep's C3 does; in `docs/t21_check/p8_dev` the same scan has `Monthly` in D1 and `MON-UTEP` alone in D2.
- `docs/t22_check/s3_dev/photo_carson_bank_6pg_39c8b8cc.as_printed.xlsx`: page 1 shows `Previous balance` in ONE cell and `122 W Main` in ONE cell (the p8_dev build splits both).
- `docs/t22_check/s3_dev/circuit_city_1987_5dcf072a.regular.xlsx` C27 = `9`: the first breach to classify next run (compare with the receipt photo).
- `backend\.venv\Scripts\python.exe -m pytest tests/test_t22_s3_level_boxes.py -q`: 9 passed; `test_a_box_over_two_printed_lines_is_left_as_read` and `test_an_ordinary_word_is_not_pulled_onto_a_shrunk_neighbour` are the run-4 rules.
- Shipped today with the switch OFF: every download is identical to run 3's.

## Run 5 - Step 3 remainder (breach classification) - PARTIAL; step 4 NOT started

No model call, nothing pushed. Held-out not opened. `LEVEL_ODD_BOXES` stays **OFF** (4 of the 9 breaches still unclassified; see NEXT RUN). Step 3 stays CAPPED; this run spent its time on the 20-minute remainder the run-4 NEXT RUN asked for, and it ran over.

Classification of run 4's new breaches (switch ON build, docs/t22_check/s3_dev):
- **I2 isu_paycheck.scan Org F34 / AP F30 `11206`: TRUE.** The printed figure is `112.06` (the OFF build shows it). The OCR reads `11206` with the switch both OFF and ON; `two_readers.reconcile_perception`'s second reading (`_tesseract_page.spots`: each doubtful word's box cropped onto one stacked sheet, read by Tesseract) corrects it. With the switch ON, OTHER words' levelled boxes changed their crop heights, the sheet re-flowed, and Tesseract no longer read the point. A line-builder fix leaked into READING.
- **I2 circuit_city_1987 (receipt photo) Org C27 / AP C22 `9`: TRUE, same cause.** OCR reads `9` (box 3.9 pt tall) OFF and ON; reconcile re-reads the tiny ink box as `6` (`read_as=9`) OFF; ON, the box is levelled to 11 pt, and the re-read crop is different (local_docs/t22_parity/who9.py).
- isu I2 `0.68` (D37): the run-4 note was wrong. That breach is in the BASELINE too (not new; the per-file diff shows isu I2 1->2 = only `11206`).
- I18 isu AP / ou_check_stub.scan AP / photo_irs_1099nec_ellis AP, and I19 photo_carson AP row 222: NOT classified this run.

What changed (engine, reading only, no effect with the switch OFF):
- `backend/engine/perception.py`: `level_odd_boxes` keeps the reader's own box on a levelled word (`ink_box`); new context manager `ink_boxes(words)`: inside it every levelled word stands on its ink box, on leaving the levelled box comes back.
- `backend/engine/two_readers.py` `reconcile_perception`: every reading step (`_noughts` .. `_by_the_vote`, incl. the second look, spot sheets, third reading) runs inside `ink_boxes`; the levelled boxes return before `_cut_line` / `_take_off` / `_relined`, so the lines are still built on them. Rule: a second reading crops the ink the reader drew, never a box levelled for the line builder.
- `tests/test_t22_s3_level_boxes.py`: +2 tests (11 total): `ink_boxes` gives the drawn box and restores the levelled one (fails on the old code: no `ink_box`); reconcile reads inside it and re-lines after.
- Local tools (git-ignored): `lp.py` (live build of one DEV file, ON/OFF, spies `_lost_points` / `settle`), `words.py`, `who9.py` (which stage changed a word's text).

Gates:
1. Unit: level boxes 11 + lint 3 passed; twin parity 29 passed (78 s); readers family `test_t16_readers` + `test_t18_third_reader` 49 passed.
2. Digital unchanged: with the switch OFF no word carries `box_levelled`, so `ink_boxes` holds nothing and every download is identical by construction. Live check with the switch ON: isu_paycheck.scan Org row 34 `E34=112.06 | F34=112.06` (= OFF), circuit_city Org `C27=6` (= OFF's value). No DEV rebuild this run.
3. Parity: switch OFF, counts = ratchet (test_ratchet_is_current passes). The frozen harness captures reconcile, so the ON numbers of run 4 (Organized 2,503 / As Printed 2,483) are unchanged by this fix.
4. Checker: not re-run (switch OFF). Expected with ON: I2 back to the baseline on both documents.

NEXT RUN: (a) with `LEVEL_ODD_BOXES = True` locally, rebuild ONLY the 25 OCR-read DEV documents of run 4 (`tools/t20_dev_build.py --out docs/t22_check/s5_dev --match ...`) and re-run the checker on them vs p8_dev_chk; (b) classify I18 isu/ou/ellis AP (columns over ceiling: is it a line now ONE line that widens the As Printed grid = true join, or a stray column?) and I19 carson AP row 222; (c) if zero TRUE breaches remain, flip ON, `python -m tests.test_twin_parity --write`, record the ratchet drop; otherwise leave OFF and go to step 4 (bold/label pairs family first). Cap the remainder at 30 minutes.

EYEBALL:
- `backend\.venv\Scripts\python.exe local_docs/t22_parity/lp.py local_docs/t17_real/isu_paycheck.scan.pdf 1 regular "^TOTAL:$"`: row 34 shows `F34=112.06` (run 4's ON build showed `11206`).
- Same tool on `docs/t19_input/Tests3/receipt_photo/circuit_city_1987.jpg 1 regular 6S6`: `C27=6`, as the OFF build shows (run 4's ON build showed `9`).
- `tests/test_t22_s3_level_boxes.py::test_a_second_reading_crops_the_ink_the_reader_drew`: passes; delete the `w["ink_box"] = ...` line in perception.py and it fails.
- Any download today: identical to run 4 (switch OFF).

## Run 6 - Step 3 remainder (breach classification, capped at 30 min) - CAPPED for good; step 4 NOT started

No model call, nothing pushed. Held-out not opened. `LEVEL_ODD_BOXES` stays **OFF**: one of the remaining breaches is TRUE. Engine change: a comment on the switch only (the reason). Step 3 is closed as CAPPED; the levelling rule needs a LOCAL size reference (see NEXT RUN) and goes into step 4's "one-height records" family.

Classification (run-4 ON build, docs/t22_check/s3_dev, vs docs/t21_check/p8_dev; tools local_docs/t22_parity/blkcols.py, rows.py, peeklev.py):
- **I18 ou_check_stub.scan As Printed: TRUE.** Row 26 of the ON build holds the heading line AND the first record on one row (`A26=Health Insurance B | B26=Description | C26=Current | D26=246.51 | ... | H26=Huston Huffiman | ... | P26=9868 | R26=YID`, 18 columns); the baseline has them on rows 26 and 27 (`A26=Description | B26=Current | C26=XTD ...`, `A27=Health Insurance B | B27=246.51 ...`). Cause (peeklev): `9868` (box t326.9-331.4, 4.6 pt, a correct digit box) is levelled onto `269.26` (t324.2-331.4, 7.2 pt, itself swollen); the page median is about 6.4 pt because larger fine print lower on the page (8.4 pt) raises it, so 7.2 pt counts as "normal" and 4.6 pt as the odder box. Lines here are only 9 pt apart and the copied box bridges the heading line.
- I18 photo_irs_1099nec_ellis As Printed (1 -> 3): **CHECKER count artefact, an improvement.** Baseline: one block rows 1-22 with 10 columns (ceiling 6). ON: three blocks 7 / 9 / 9 columns. Same fault, fewer columns, counted per block.
- I18 isu_paycheck As Printed (1 -> 3, `ground_truth: false`): rows 1-17 and 19-28 now reach 12 columns too; not classified further (the TRUE ou breach already holds the switch OFF).
- I19 photo_carson As Printed row 222: not classified (same reason).
- I2 (run 5): both TRUE breaches fixed by `ink_boxes`, live-checked in run 5.

Tried and REVERTED (moved nothing): "the copied neighbour strays from the page median by at most half as much (log ratio) as the word". It still levels `9868` (with a 6.4 pt median the 7.2 pt box passes), and the frozen twin counts with it ON were exactly run 4's (Organized 2,503 / As Printed 2,483). A rule that does not fix its own case was not kept. A DEV rebuild of the 25 OCR-read documents (docs/t22_check/s6_list.json) was started twice and stopped once the ou breach was found TRUE; the partial folders docs/t22_check/s6_dev, s6b_dev can be deleted (listed, not deleted).

Gates:
1. Unit: `test_t22_s3_level_boxes.py` + `test_layout_ocr_lint.py` 14 passed (final code = HEAD + a comment).
2. Digital unchanged: only a comment changed in an engine file; every download is identical by construction.
3. Parity: switch OFF, counts = ratchet (Organized 2,515 / As Printed 2,539; unchanged). ON for reference (docs/t22_check/s6_level_on.json): 2,503 / 2,483.
4. Checker: not re-run (no behaviour change).

PROMPT FAULT: none new.

NEXT RUN: step 4 (DELETE THE LAYOUT OCR BRANCHES), bold/label pairs family first. When the one-height-records family comes up, revisit `level_odd_boxes` with a LOCAL size reference instead of the page median (e.g. the median height of the words within a few line pitches in the same column band), then re-check ou row 26 with `peeklev.py ou_check_stub_scan_48143d7b ou_check_stub.scan.pdf as_printed`. `9868` must not be levelled, and carson's `Main` / `balance` / `W` still must be.

EYEBALL:
- `docs/t22_check/s3_dev/ou_check_stub_scan_48143d7b.as_printed.xlsx` (switch ON build), row 26: heading words and `Health Insurance B` / `246.51` on ONE row: the TRUE fault. The same file in `docs/t21_check/p8_dev`: headings on row 26, `Health Insurance B` on row 27.
- `docs/t22_check/s3_dev/photo_irs_1099nec_ellis_d3eb5256.as_printed.xlsx`: the widest block is 9 columns; in p8_dev it is 10 (one block rows 1-22).
- `backend/engine/perception.py`, comment above `LEVEL_ODD_BOXES = False`: names the ou fault as the reason it is OFF.
- Any download today: identical to run 5 (switch OFF).

## Run 7 - Step 3 LAST RUN (owner addition: fix the ou_check_stub fault) - CAPPED, switch OFF; step 4 NOT started

No model call, nothing pushed. Held-out not opened. The owner addition (prompt written after run 6) gave step 3 one more run: fix the ou fault by a general rule and turn the switch ON if all gates pass. The fault is FIXED and the twin totals fall, but gates 2 and 4 (DEV rebuild of the 25 OCR-read documents + checker, golden) did not fit in the run, so `LEVEL_ODD_BOXES` stays **OFF** and step 3 is CAPPED as the prompt says.

What changed (`backend/engine/perception.py`, reading only; nothing runs with the switch OFF):
1. **Page AND band must agree** (`_local_size`, switch `LOCAL_SIZE_REFERENCE` ON inside the OFF rule). "Normal height" and "the odder box" are judged against the page median AND the median height of the words whose centre is within one page-median height of the word (its band, across the page). When the two disagree the box stays as read. Evidence: ou `9868` (4.6 pt, right) was levelled onto `269.26` (7.2 pt, swollen into the heading line) because larger fine print raised the page median to 6.4 pt; the band median is ~5.5 pt. Tried first and REJECTED: the band alone. It pulled the right `5` / `tips` (6 pt) of photo_irs_w2 onto a line whose boxes ALL swelled to 16-17 pt, dropped the blank row the digital twin has, and worsened AP 56 -> 60.
2. **Passes to a fixed point** (`_level_pass`). A word levelled in one pass is an ordinary neighbour in the next, so a run of swollen boxes on one line is levelled together. Evidence: photo ellis `5 State tax withheld`. `State` and `withheld` were levelled, but the middle `tax` had no ordinary neighbour within three heights, so the label split across two rows (ellis +2 in both downloads with rule 1 alone).
- Thresholds: none new. The band is one page-median height (the existing line unit), and 0.7 / 1.4 / 3 / 0.35 are unchanged. Sensitivity check NOT run (owed with the DEV rebuild).
- `tests/test_t22_s3_level_boxes.py` +3 (14 total; synthetic, neutral text): `test_a_right_box_is_not_pulled_onto_a_box_swollen_by_the_page_median` (FAILS on the old page-median rule, asserted inside the test), `test_right_boxes_are_not_pulled_onto_a_line_that_swelled_as_a_whole` (guards against the rejected band-only rule), `test_a_run_of_swollen_boxes_is_levelled_as_a_whole` (FAILS on the single-pass rule: 2 of 3 levelled).

Gates:
1. Unit: level boxes 14 + lint 3 = 17 passed; twin parity 29 passed (switch OFF, ratchet unchanged). Perception family not re-run.
2. Digital unchanged: switch OFF, so every download is identical by construction. With it ON, only words with `origin == "ocr"` can move (run 4: no text-layer page changed). DEV rebuild with ON: **NOT RUN**, owed.
3. Parity, frozen twins, switch ON (docs/t22_check/s7_level_on.json/.md) vs OFF (= ratchet):

| output | same columns | same rows | same merges | 0-structure pairs | reading | structure | moved (other col) |
|---|---|---|---|---|---|---|---|
| Organized OFF | 14 | 7 | 24 | 3 | 231 | 2,515 | 1,920 (388) |
| Organized ON run 4/6 | 15 | 7 | 25 | 3 | 228 | 2,503 | 1,917 (385) |
| **Organized ON run 7** | 14 | 7 | 25 | 3 | 232 | **2,501** | 1,918 (388) |
| As Printed OFF | 14 | 7 | 7 | 1 | 271 | 2,539 | 1,795 (972) |
| As Printed ON run 4/6 | 14 | 7 | 7 | 1 | 268 | 2,483 | 1,732 (943) |
| **As Printed ON run 7** | 14 | 7 | 7 | 1 | 271 | **2,490** | 1,741 (959) |

   Per pair ON vs OFF. Better: photo_carson Org 529->521, scan_carson Org 450->448, photo_ellis Org 51->50, fiserv 116->106 / 108->105, garcia AP 129->73. Worse: photo_carson AP 596->599 (run 4: +8; the extra cells are fine-print paragraph fragments, S4, step 7), scan_utep Org 104->111 (run 4: a true join, `MON-UTEP Monthly` as the digital prints it, exposing a row offset), isu AP 124->130 (`ground_truth: false`, unclassified), ou AP 213->214 (+1, unclassified; the TRUE row-26 fault is gone, see EYEBALL). Run 6's ON numbers were lower on AP (2,483) because it also levelled the ou and photo W-2 boxes the wrong way. Those levellings are gone now, so this is a correctness trade.
4. Checker: NOT re-run. Owed with the DEV rebuild before ON.

Generality proof: (a) yes, see the tests; (b) test_engine_generality / no_probe_names NOT run (no names or labels added to engine code); (c) detector over all DEV documents: NOT run; (d) no new constant; sensitivity check owed.

PROMPT FAULT: none new. The prompt's "step 3 gets ONE more run" came after run 6 closed step 3 as CAPPED, so this run used that one extra run.

NEXT RUN: step 4 (DELETE THE LAYOUT OCR BRANCHES), bold/label pairs family first. Before it, or as the start of the one-height-records family, close the switch (at most 30 minutes):
- with `LEVEL_ODD_BOXES = True`, rebuild the 25 OCR-read DEV documents (docs/t22_check/s6_list.json) with `tools/t20_dev_build.py --out docs/t22_check/s8_dev`;
- run the checker vs p8_dev_chk (expect the run-4 I2s and the ou I18 gone);
- classify ou AP +1 and isu AP +6;
- run test_engine_generality, no_probe_names and the 20% sensitivity check (band 0.8 / 1.2 median heights);
- if there are zero TRUE breaches, flip ON and run `python -m tests.test_twin_parity --write`.

EYEBALL:
- `local_docs/t22_parity/cells.py ou_check_stub_scan_48143d7b ou.pdf as_printed 1 "Health Insurance" "^Description$"` (switch ON in the tool): row 26 headings only (`Description | Current | XTD ...`), row 27 `Health Insurance B | 246.51 | ... | Defined Contribution Plan 401a | 9868 | 269.26`. Run 4's ON build had both on row 26.
- Same tool, `photo_carson_bank_6pg_39c8b8cc carson.pdf as_printed 1 Main ^Previous ^Credits$`: `I5=122 W Main`, `A25=Previous balance`, `Credits` alone on row 26 (S5.1-S5.3 still fixed with ON).
- `onoff.py photo_irs_1099nec_ellis_d3eb5256 e.pdf regular`: `5 State tax withheld` stays together on one row with ON (rule 1 alone split `tas` onto row 24).
- `onoff.py photo_irs_w2_2021_646d30b9 w2.pdf as_printed`: no change OFF vs ON (the band-only rule moved every box row up by one).
- `backend\.venv\Scripts\python.exe -m pytest tests/test_t22_s3_level_boxes.py -q`: 14 passed.
- Any download today: identical to run 6 (switch OFF).

## Run 8 - Step 4 DELETE THE LAYOUT OCR BRANCHES - PARTIAL (run 1 of 2); step 3 switch still OFF

No model call, nothing pushed. Held-out not opened. Over the 60-minute budget, mostly spent waiting on a DEV rebuild that turned out invalid (see below).

What changed:
- `backend/engine/structure_engine.py` `_bold_label_pair` (family 1, bold/label pairs): the `origin == ocr` test is **deleted**. The rule now asks where the WEIGHT came from, not where the PAGE came from: any `bold_measured` word (ink-measured weight, from `ink_weight.mark`, used by scans and by text pages whose fonts say nothing) refuses the split, as the digital branch already did. A reader's bold always carries `bold_measured`, so this is behaviour-neutral today. It also means the bold the reader provides reaches the same rule once the reader can name it reliably.
- `tests/test_t22_s4_bold_pair.py` (3, synthetic, neutral text): font-named bold splits label/value on a page of either origin (**FAILS on the old code**: `origin ocr` refused, checked by loading HEAD's structure_engine); ink-measured bold is refused on either origin; a word-space gap is no pair.
- `tests/fixtures/layout_ocr_ratchet.json`: **34 -> 33 sites** (`_bold_label_pair` gone).
- `backend/engine/perception.py`: comment only. The LEVEL_ODD_BOXES note named a DEV document, and `tools/no_probe_names.py` flagged it (from run 6). It is reworded and the check is clean now.

Tried and NOT shipped (measured on the frozen twins with a monkeypatch, no engine file edited; `local_docs/t22_parity/frozen_patch.py OUT.json gapbands|onehigh|boxstarts|overset`):
- **gap bands on scans** (`_gap_bands` without its page-OCR exit): Organized 2,515 -> **2,563** (photo_carson +48 extra cells, 529 -> 577), As Printed unchanged. REJECTED. The side-by-side panel test pairs level lines, and on the photo the reader's line levels are not good enough yet. This family needs step 3's levelled/em boxes first.
- one-height records, box starts, overset: the patch variants are written but not run (out of time).

Step 3 remainder (switch close), NOT closed: **TOOL FAULT**. The DEV rebuild of the 25 OCR-read documents (`docs/t22_check/s8_dev`, 50 built, 0 failed, 598 s) was run with `--set engine.perception.LEVEL_ODD_BOXES=True`. The engine imports the module as `perception` (backend/engine on sys.path), so the switch was set on a second module object and the build ran OFF. Proof: carson As Printed still shows `K5=Main`, `A25=Previous | B25=balance`, while run 4's ON build (s3_dev) shows `I5=122 W Main`. The checker on that build (`docs/t22_check/s8_dev_chk.json/.out`) therefore equals the baseline exactly, and that result is **INVALID for the ON question**. `docs/t22_check/s8_dev`, `s8_dev_chk.*` and `local_docs/t22_parity/s8_full` can be deleted (listed, not deleted).

Gates (for the engine change shipped):
1. Unit: `test_t22_s4_bold_pair` 3 + `test_layout_ocr_lint` 3 + `test_engine_generality` + `test_t21_p1_choices` = 23 passed. `tools/no_probe_names.py`: clean.
2. Digital unchanged: by construction. The deleted clause only ever fired on words of origin ocr; digital words take exactly the branch they took. No rebuild.
3. Parity: frozen twins with the change (docs/t22_check/s8_base.json) equal the ratchet pair for pair: Organized 26 / 14 / 7 / 24 / 3 / 231 / **2,515**; As Printed 14 / 7 / 7 / 1 / 271 / **2,539** (same columns / rows / merges / 0-structure / reading / structure). No movement, as expected for a neutral deletion; the lint ratchet fell 34 -> 33.
4. Checker: no behaviour change, so no new breach is possible.
Generality: (a) yes; (b) test_engine_generality and no_probe_names pass; (c) detector: not applicable (no behaviour change); (d) no constant added.

PROMPT FAULT: none new.

NEXT RUN (step 4, run 2 of 2):
1. Close the step-3 switch first (it is cheap now that the tool fault is known): `tools/t20_dev_build.py --list docs/t22_check/s6_list.json --out docs/t22_check/s9_dev --set perception.LEVEL_ODD_BOXES=True`. Check that `photo_carson...as_printed` shows `I5=122 W Main` BEFORE running the checker. Then overlay it onto a p8_dev copy, run `fidelity_check.py --set dev --org-dir/--ap-dir`, diff it vs p8_dev_chk, classify ou AP +1 and isu AP +6, run the sensitivity check (band 0.8 / 1.2), flip it ON if it is clean, and run `python -m tests.test_twin_parity --write`. Do not run the frozen twins at the same time as the build: both were 5-10x slower together.
2. Then run `frozen_patch.py` for onehigh / boxstarts / overset (each about 2 min alone), and ship each one that does not raise any pair (or raises one for a stated true reason). Families that depend on size (one-height records, small-beside-big, title lines, as_printed `_type_size` / `_style`) need size_em from the reader: list them OPEN for the reader, not as scan branches.
3. Then step 4 is CAPPED. Go on to step 5.

EYEBALL:
- `backend/engine/structure_engine.py`, `_bold_label_pair`: the first test reads `any(w.get("bold_measured") for w in seg)` with no origin test.
- `backend\.venv\Scripts\python.exe -m pytest tests/test_t22_s4_bold_pair.py -q`: 3 passed. Put `w.get("origin") == "ocr" or` back into the test and `test_font_named_bold_splits_on_any_page` fails on `ocr`.
- `tests/fixtures/layout_ocr_ratchet.json`: `"total": 33`, and no `_bold_label_pair` line.
- `docs/t22_check/s8_gap.json` vs `s8_base.json` (`tools/t22_classdiff.py`): the only change is `photo_carson_bank_6pg regular structure:529->577 extra:114->162`. That is why gap bands stay text-layer only for now.
- Any download today: identical to run 7, cell for cell (the deletion is neutral; the switch is still OFF).

## Run 9 - Step 4 DELETE THE LAYOUT OCR BRANCHES - CAPPED (run 2 of 2); step-3 switch measured properly, stays OFF

No model call, nothing pushed. Held-out not opened. Over the 60-minute budget (the DEV rebuild plus the checker took most of it).

What changed:
- `backend/engine/perception.py`: `_local_size`'s band half-height is now the named constant `LOCAL_BAND = 1.0` (the page-median height, as before). This is behaviour-neutral and makes the sensitivity check possible. The rest is unchanged; `LEVEL_ODD_BOXES` stays **OFF**.
- Local tools (git-ignored, local_docs/t22_parity/): `overlay.py`, `chkrise.py` (per-file checker changes), `i17full.py` (full I17 word/number difference), `x4.py`, `xgrep.py`, `waitfor.py`, `frozen_band.py` (frozen twins with `LOCAL_BAND` set; not run).

Step-3 switch, measured properly this time (the run-8 tool fault is gone: `--set perception.LEVEL_ODD_BOXES=True`):
- DEV rebuild of the 25 OCR-read documents with ON: `docs/t22_check/s9_dev`, 50 built, 0 failed, 557 s. Check before the checker: photo_carson As Printed shows `I5=122 W Main` and `A25=Previous balance`, so the switch was really ON. Golden vs p8_dev: `docs/t22_check/s9_golden_dev.txt`. Every changed workbook is OCR-read (the 25 documents).
- Checker on p8_dev with s9_dev overlaid (`docs/t22_check/s9_dev_chk.json/.out`) vs p8_dev_chk. Unchanged: I2 1/1, I19 107. The run-4 I2 breaches (isu `11206`, circuit_city `9`) are gone, and so is the run-6 ou_check_stub I18 (ou AP I18 = baseline). Falls: circle_k Org I18 2->0, utep scan Org I21 3->1. Rises:
  - **I17 photo_carson 33->59: an IMPROVEMENT, counted against an existing As Printed fault.** With ON, Organized drops the page-6 fine-print sentences as prose (`Multiply each outstanding daily balance by the applicable periodic rate.`, p8 Org D235/D236); As Printed still keeps them (H216/H217). All 26 extra breaches are words of those sentences (`i17full.py`). Paragraphs out of both downloads is S4, step 7.
  - **I4 Organized 12->13 (cross-file, scan > 1.25 x digital columns): scan_utep 11 -> 12 columns vs digital 9.** With ON, `Current | YTD` stands on its own row above `Hours | Earnings` (s9 row 17), as the digital twin prints it (digital row 20; in p8 they sat on the header row). The scan was already 2 columns over its twin; this crosses the threshold. A true row fix exposing an existing column excess, but the count is a real excess: counted as TRUE for the gate.
  - **I18 isu_paycheck As Printed 1->3 (`ground_truth: false`): TRUE.** The values of the header block move from D to E (`E4=S2-Scmi-Mombly...`, `E5`, `E6`, `E8`, `E9`) while `D10=Ilinois Sute University` stays in D. One value column becomes two, and the ceiling breaks in rows 1-17 and 19-28.
  - So the gate (zero new TRUE breaches) is **NOT met** and the switch stays OFF. Sensitivity check (LOCAL_BAND 0.8 / 1.2) not run: it is moot while the switch is OFF.

Step-4 families measured on the frozen twins (`frozen_patch.py`; base `docs/t22_check/s8_base.json`; outputs `docs/t22_check/s9_onehigh.json`, `s9_boxstarts.json`, `s9_overset.json`):
- one-height records (`_kv_rows` without its page-OCR exit): **0 pairs changed**.
- overset (`set_over` without its ocr exit): **0 pairs changed**.
- box starts (`starts` without its ocr exit): irs6744_w2_mcguire.scan Organized 63 -> **65** (moved 40->44, other column 30->34, joined 2->0). REJECTED: on a scan a box edge can be a shadow, and step 5 (`scan_lines` emitting rules in the digital schema) must come first.
- one-height records and overset were NOT shipped. Neutral on the 26 twins is not neutral on the other OCR-read DEV documents (receipt photos, saltlake, stanford p3), and the DEV rebuild + checker for them did not fit. Both are cheap next candidates (gate: rebuild s6_list, checker vs p8_dev_chk). overset compares `size` across words, and an OCR `size` is ink height, not type size, so it may still need size_em from the reader even though the twins do not show it.
- Families that depend on size (small-beside-big, title lines, as_printed `_type_size` / `_style` / `_own_baseline`) and on drawn rules (`_drawn_across`, `_rules_clear_of_words`, box starts, boxed_form): **OPEN for the reader** (size_em at the reader boundary; rules from `scan_lines`, step 5), not scan branches.

Gates (for what shipped: one named constant):
1. Unit: `test_t22_s3_level_boxes` + `test_layout_ocr_lint` 17 passed; `tools/no_probe_names.py` clean.
2. Digital unchanged: by construction (same value, and the rule is OFF).
3. Parity: `tests/test_twin_parity.py` 29 passed. Counts = ratchet: Organized 26 / 14 / 7 / 24 / 3 / 231 / **2,515**; As Printed 14 / 7 / 7 / 1 / 271 / **2,539** (same columns / rows / merges / 0-structure / reading / structure). The lint ratchet stays 33.
4. Checker: no behaviour change shipped.

Step 4 result (CAPPED): one OCR branch deleted (bold/label pairs, run 8; lint 34 -> 33). Two more measured neutral and ready to ship after a DEV check (one-height records, overset). Two rejected for now (gap bands, box starts). The rest are OPEN for the reader. Targets not moved: same-column pairs 14 of 26, other-column moves 388 / 972.

PROMPT FAULT: none new.

Deletable (listed, not deleted): docs/t22_check/s6_dev, s6b_dev, s8_dev, s8_dev_chk.*, local_docs/t22_parity/s8_full, local_docs/t22_parity/s9_full.

NEXT RUN: step 5 (`scan_lines` EMITS rules, strokes and fills in the digital schema; As Printed merges and borders, S5.6). If time allows first (at most 20 minutes), ship the one-height-records and overset deletions: patch both, rebuild `docs/t22_check/s6_list.json` into s10_dev, and run the checker overlay vs p8_dev_chk. With zero new breaches, delete the two branches and lower the lint ratchet 33 -> 30. For `LEVEL_ODD_BOXES`, the open fault is the isu header split D/E: find which levelled box moved the D values (`peeklev.py`) before any further attempt.

EYEBALL:
- `docs/t22_check/s9_dev/photo_carson_bank_6pg_39c8b8cc.as_printed.xlsx` (switch ON build): `I5=122 W Main`, `A25=Previous balance`, each in ONE cell.
- `docs/t22_check/s9_dev/photo_carson_bank_6pg_39c8b8cc.regular.xlsx`: page 6's `Multiply each of these results ...` sentence is NOT on the data sheet (it is in p8_dev's Organized D236). The As Printed still has it at H217.
- `docs/t22_check/s9_dev/isu_paycheck_2ad26438.as_printed.xlsx` rows 4-10: values in E (`E4`, `E5`, `E8`, `E9`) but `D10=Ilinois Sute University` in D. This TRUE split keeps the switch OFF. In p8_dev all are in D.
- `docs/t22_check/s9_dev/scan_utep_paystub_10d9f84f.regular.xlsx` row 17: `F17=Current | J17=YTD` on their own row, as the digital `utep_paystub` prints them (row 20).
- `docs/t22_check/s9_boxstarts.json` vs `s8_base.json` (`tools/t22_classdiff.py`): the only change is mcguire scan Organized 63 -> 65, which is why box starts stays text-layer only.
- Any download today: identical to run 8 (the change is a named constant).

## Run 10 - Step 4 remainder SHIPPED; Step 5 SCAN RULES/STROKES - PARTIAL (run 1 of 2)

No model call, nothing pushed. Held-out not opened. Two commits: the step-4 deletions (one family each, separate commit) and step 5.

Step 4 remainder (commit d0b0333): **one-height records** (`structure_engine._kv_rows`) and **overset** (`overset.set_over`) lose their page-OCR / word-OCR exits; every page takes the digital branch. Gate: DEV rebuild of the 25 OCR-read documents (`docs/t22_check/s6_list.json` -> `docs/t22_check/s10_dev`, 50 built, 0 failed, 551 s) overlaid on p8_dev: golden_diff **0 differences in 306 workbooks** (`docs/t22_check/s10_golden_dev.txt`), so the checker cannot move (identical workbooks; not re-run). Digital pages took these branches already. Twins: run 9 measured both neutral (0 pairs changed). Lint ratchet **33 -> 30**. Unit: lint 3 + bold pair 3 passed.

Step 5 (this commit), reading only:
- `backend/engine/scan_lines.py` `find`: each line's measured thickness in points, `hw` / `vw` lists parallel to `h` / `v` (edges keep their 3-number form; page_model and side_zone unchanged).
- `backend/engine/perception.py`: `scan_strokes(edges)` + switch `SCAN_STROKES`, **shipped OFF** (measured ON on the twins; the DEV rebuild + checker gates are owed, and the prompt allows ON only after its gates pass; flipped OFF after the first commit, follow-up commit). `_read_by_ocr` hands a scan page `rules` [[x0, x1, top, thickness]] and `strokes` {"h": [[x0, x1, y, width, None]], "v": [...], "outlines": []}: the keys a text page carries, so As Printed `_stroke_borders` / fold separators and Organized `_rules_to_cells` read them on both. Colour not measured: None (a plain line). New constant `SCAN_RULE_PT = 0.5`: width of a line read before thickness was measured (frozen readings); reason: the thinnest printed rule, "thin" for every consumer (`_weight` < 1, rule style < 1.2), so 0.4 / 0.6 (20%) change no border style.
- `tests/test_t22_s5_scan_strokes.py` (5, synthetic image / edges): thickness measured per line (FAILS on old code: no `hw`); a scan page carries `rules` and `strokes` in the digital schema (FAILS on old code: no `rules`); unmeasured width = SCAN_RULE_PT; no lines = empty; As Printed `_drawn` sees the scan page.
- **HARNESS FAULT fixed** (`tests/harness/twin_frozen.py`): the reconcile replay replaced each page's keys with the capture's (the text layer's empty `rules` / `strokes: None`) and deleted keys the capture lacked, so ANY new reader-boundary key was invisible in replay (first measurement: carson scan 0 borders with strokes ON). Now `rules` / `strokes` of an OCR page stay live (`_READER_LIVE`). With the fix: scan_carson As Printed 0 -> **302 bordered cells** (digital twin 643), 0 cell values changed (`local_docs/t22_parity/strokes_probe.py`).

Gates (step 5):
1. Unit: s5 5 + level boxes 14 + lint 3 + twin parity 29 + t7_page_model + engine_generality = 64 passed. `no_probe_names`: clean.
2. Digital unchanged: by construction - only `_read_by_ocr` (pages read by OCR) sets the keys; text pages and picture pages of digital documents untouched. **DEV rebuild with step 5 NOT run** (owed next run: s6_list -> s11_dev, golden vs s10 overlay; only OCR-read documents may change, and only borders/rule formats, not values).
3. Parity, frozen twins (`docs/t22_check/s10_strokes.json/.md`) = ratchet, pair for pair:

| output | same columns | same rows | same merges | 0-structure pairs | reading | structure | moved (other col) |
|---|---|---|---|---|---|---|---|
| Organized before / after | 14 / 14 | 7 / 7 | 24 / 24 | 3 / 3 | 231 / 231 | 2,515 / 2,515 | 1,920 (388) / same |
| As Printed before / after | 14 / 14 | 7 / 7 | 7 / 7 | 1 / 1 | 271 / 271 | 2,539 / 2,539 | 1,795 (972) / same |

   Borders are not a class I29 counts, so the step-5 target (As Printed borders as on the digital) is not visible in the ratchet: PROMPT FAULT below.
4. Checker: owed with the DEV rebuild.
Generality: (a) yes; (b) pass; (c) detector over DEV: owed with the rebuild (pages with scan_lines lines); (d) one constant, reason and 20% check stated above.

PROMPT FAULT: step 5's target (merges and borders) is not measured by I29 (cells only; "same merges" counts merges, not borders). Corrected gate proposed: a border-parity count per pair (bordered cells, scan vs digital) added to `frozen_counts` next run. Also: the frozen readings carry no thickness (captured before `hw`/`vw`); a re-freeze (`t22_scan_parity.py freeze --force`, live OCR) is owed so the replay uses measured widths.

NEXT RUN (step 5, run 2 of 2): (1) with `--set perception.SCAN_STROKES=True`, DEV rebuild of s6_list with step 5, golden vs `local_docs/t22_parity/s10_full`, checker overlay vs p8_dev_chk; (2) add border counts to the twin table; (3) re-freeze the scan members (reader changed); (4) scan fills from `scan_lines` `filled` bands (fills in the digital schema), S5.6 (checks table columns per page) - measure; (5) then the twin table regeneration the owner asked for after step 5.

Deletable (listed, not deleted): docs/t22_check/s10_dev (kept for the next golden), local_docs/t22_parity/s10_full after next run.

EYEBALL:
- With `SCAN_STROKES = True` (run 11), any As Printed of `scan_carson_bank_6pg`: ruled lines on the page now show as cell borders (about 300 bordered cells; before: none). The digital `carson_bank_6pg` has them already.
- `backend\.venv\Scripts\python.exe local_docs/t22_parity/strokes_probe.py scan_carson_bank_6pg_b642cd2f as_printed`: `borders off/on 0 302`, `cells changed 0`.
- `backend/engine/overset.py` `set_over`: no `origin == "ocr"` test; `structure_engine._kv_rows`: `if ONE_HEIGHT_RECORDS:` with no `page.get("ocr")`. `tests/fixtures/layout_ocr_ratchet.json`: total 30.
- `pytest tests/test_t22_s5_scan_strokes.py -q`: 5 passed (the tests turn the switch on). Shipped OFF: every download is identical to before step 5 until run 11 turns it on.
- Other scans to check by eye for borders (owed, DEV rebuild next run): ou_check_stub.scan, scan_utep_paystub, irs6744_w2_mcguire.scan As Printed.

## Run 11 - Step 5 SCAN RULES/STROKES - CAPPED (run 2 of 2); `SCAN_STROKES` stays OFF

No model call, nothing pushed. Held-out not opened. About 70 minutes. `SCAN_STROKES` stays **OFF**: the DEV rebuild found two TRUE faults. One is fixed. The other (line WEIGHT on scans) is measured but not fixed (see below). By the prompt's rule a switch shipped OFF counts as not done, so step 5 is CAPPED.

What changed:
- `backend/engine/perception.py`:
  1. `_file_draws_lines(entry)`: the reader's pixel lines stand in ONLY on a page whose FILE draws no lines. Evidence (first DEV rebuild, docs/t22_check/s11_dev + s11_golden_dev.txt): a PDF page with a text layer the engine reads by OCR lost its own coloured vector rules (red `FC2424` borders) to plain pixel ones. Same evidence on the 4 rejected-text-layer DEV PDFs. After the fix, those documents' As Printed workbooks change only where the file draws nothing (isu_paycheck, saltlake).
  2. `scan_strokes`: widths are RELATIVE. The page's median measured line = `SCAN_RULE_PT`, and the others scale by their measured ratio. Reason: ink spread widens every line of a page alike, so an absolute pixel width says little. This is NOT enough (gate 2 below).
- `tests/test_t22_s5_scan_strokes.py` +2 (7 total, synthetic): `test_the_files_own_drawn_lines_are_kept` (FAILS on run-10 code: the file's strokes were replaced) and `test_ink_spread_does_not_make_hairlines_heavy` (FAILS on run-10 code: absolute widths). The run-10 width test was updated for relative widths.
- `tools/t22_scan_parity.py`: `borders_of` + border columns in the frozen twin table (`borders D/S` per pair; totals `bordered cells D/S`, `border gap` = sum of |D-S|, `pairs bordered alike` = both or neither bordered). This addresses run 10's PROMPT FAULT: I29 counts cells, not borders. The ratchet test is unchanged (it reads `structure` only).
- Local tools (git-ignored): `frozen_switch.py` (frozen twins with any module switch), `xrows.py`, `bstyles.py` (border styles per sheet), `widths.py` (measured line widths per OCR page), `pdfrules.py` (what a text PDF draws), `s11_borders_patch.py`.

Gates (switch ON for the measurement, then shipped OFF):
1. Unit: s5 7 + lint 3 + twin parity 29 + engine_generality = 43 passed (83 s). `no_probe_names`: clean.
2. DEV rebuild of the 25 OCR-read documents with ON, after fix 1 and fix 2 (`docs/t22_check/s11b_dev`, 50 built, 0 failed, 536 s), overlaid on run 10's set (`local_docs/t22_parity/s11b_full`). golden_diff (`docs/t22_check/s11b_golden_dev.txt`): 306 workbooks, 32 differ, classes **border 2,530 / align 1,437 / font 1,445, value 0**. The align/font entries are blank default styles that openpyxl writes on newly bordered empty cells, so nothing visible changes there. **No text-layer page changed.** Only OCR-read documents differ (the first build also hit utah_paystub_1/2 and stanford through fix-1's fault; they are gone after fix 1).
   **TRUE fault, keeps the switch OFF: line weight.** The digital carson page 1 draws grey hairlines at 0.216 pt and black rules at 0.72 pt (pdfplumber; both `thin` in As Printed and NOT ruled in Organized). The scan measures them as 1 px (0.34 pt) and 3-4 px (1.03-1.37 pt). Relative to the median (fix 2), the black rules become 1.5-2.0 pt, so As Printed shows `medium`/`thick` (scan_carson AP: thick 56, medium 94 vs digital all thin), and Organized gets 16 `thick` bottom rules (rows 58, 96, 146, 148) where the digital Organized has none. The ratio is close (digital 3.3x, scan 4x), but rasterising smears a line by about 2 px, so the median anchor alone is wrong. Not fixed by a tuned constant (rule d).
   Checker overlay vs p8_dev_chk: NOT run (moot with the switch OFF; owed with the weight fix).
3. Parity, frozen twins (`docs/t22_check/s11_strokes_off.md` / `s11_strokes_on.md`). Frozen readings carry no thickness, so every scan line is SCAN_RULE_PT there and the weight fault does not show:

| output | same columns | same rows | same merges | 0-structure pairs | reading | structure | moved (other col) | bordered cells D/S | border gap | pairs bordered alike |
|---|---|---|---|---|---|---|---|---|---|---|
| Organized OFF (shipped) | 14 | 7 | 24 | 3 | 231 | 2,515 | 1,920 (388) | 17/5 | 12 | 23 |
| Organized ON | 14 | 7 | 24 | 3 | 231 | 2,515 | 1,920 (388) | 18/16 | 16 | 22 |
| As Printed OFF (shipped) | 14 | 7 | 7 | 1 | 271 | 2,539 | 1,795 (972) | 3,833/566 | 3,267 | 9 |
| As Printed ON | 14 | 7 | 7 | 1 | 271 | 2,539 | 1,795 (972) | 3,975/2,333 | **2,012** | **24** |

   Cells: no movement, as expected (strokes do not move text). As Printed borders: gap -1,255, pairs bordered alike 9 -> 24. Organized: gap +4 (scan Organized gains rules the digital does not draw as cell rules: the same weight/rule-to-cell question). The digital totals move too (3,833 -> 3,975) because some "digital" members are OCR-read (isu, cut pages).
4. Checker: not run (switch OFF; no behaviour change shipped).
Generality: (a) both new tests are synthetic and fail on the old code; (b) pass; (c) detector: the 25 OCR-read DEV documents are the population; 21 of them gain borders (golden list). Three non-evidence ones: ou_check_stub.scan, unm_paystub_scan, fiserv_merchant_5pg.scan; (d) no new constant; the median anchor is relative.

S5.6 (checks table columns per page), measured, NOT moved by strokes: photo_carson As Printed page 2 `Amount` columns D/H/L (values D/H/M), page 3 D/I/L (values D/I/M); the digital twin has 9 columns A-I on both pages. The table draws no rules, so this is a column-placement fault (D3 / position), not a stroke fault: OPEN, belongs with D3.
Not done: re-freeze of the scan members (`freeze --force`, live OCR, ~30+ min). It is owed once the weight rule exists, so that the frozen twins see measured widths. Scan fills from `scan_lines` `filled`: not started.

PROMPT FAULT: none new (run 10's border-measure fault is addressed by the new columns).

NEXT RUN: step 5 is CAPPED, so per the order go to D1 (INDENT). Owner's twin-table regeneration after step 5: the table above is the step-5 state (step-3 baseline = the OFF rows; no step 3-5 switch is ON yet, so the cell totals equal the ratchet). Open for the reader before `SCAN_STROKES` can go ON (a later run, about 30 minutes): a weight rule stated as a property, e.g. subtract the page's spread (the thinnest line's measured width, the floor every line carries) before scaling, then check that scan_carson AP shows no medium/thick where the digital is thin, and that Organized adds no rule the digital lacks. Then rebuild s6_list, run the checker overlay vs p8_dev_chk, flip ON, re-freeze.

Deletable (listed, not deleted): docs/t22_check/s11_dev (first, faulty build), local_docs/t22_parity/s11_full, s10_full after the weight fix is measured, and earlier: s6_dev, s6b_dev, s8_dev, s8_dev_chk.*, s8_full, s9_full.

EYEBALL:
- `docs/t22_check/s11b_dev/scan_carson_bank_6pg_b642cd2f.as_printed.xlsx` (switch ON build): ruled lines now show as borders (the run-10 build has none), but some are MEDIUM/THICK (e.g. row 17 bottom, row 19 top) where the digital `carson_bank_6pg` As Printed draws thin lines. This is the fault that keeps the switch OFF.
- Same folder, `scan_carson_bank_6pg_b642cd2f.regular.xlsx` rows 58, 96, 146, 148: a thick bottom rule that the digital Organized does not have.
- `docs/t22_check/s11_dev/utah_paystub_2_252a3dc2.as_printed.xlsx` row 12 (first, faulty build): red borders replaced by plain ones. In `s11b_dev` (after fix 1) utah_paystub_2 is identical to before.
- `docs/t22_check/s11b_dev/ou_check_stub_scan_48143d7b.as_printed.xlsx` and `unm_paystub_scan_1e953f21.as_printed.xlsx`: the printed box lines now appear as cell borders (none in run 10's build).
- `docs/t22_check/s11_strokes_on.md`, last table: As Printed border gap 2,012 and 24 pairs bordered alike (OFF: 3,267 and 9).
- Any download today: identical to run 10 (switch OFF).

## Run 12 - D1 INDENT - PARTIAL (run 1 of 2); As Printed rule built, shipped OFF; Organized half not started

No model call, nothing pushed. Held-out not opened. About 60 minutes.

Trace (evidence only): bancofcal_xyz page 1 prints the section lines at x=104 and the items at x=138. In As Printed, `_indent_columns` (as_printed.py) gave the headings indent 6 and the items 0. Cause: the indent base of a FOLDED column was the shallowest left-aligned text of that column over the WHOLE DOCUMENT. That was x=73, from a label on page 3. So the x=104 lines got (104-73)/ch = 6, and the x=138 lines got 13 characters, which is over `INDENT_MAX_CHARS` (12), so they got no indent at all. The levels came out inverted. The prompt's hypothesis (an absolute difference from the most frequent edge) was close: it is the distance from another page's edge, and the cap then drops the deeper level.

What changed:
- `backend/engine/as_printed.py` `_indent_columns`: the base is keyed by (page, column, block), where a block is a run of occupied rows and an empty row ends it (new helper `_row_blocks`, the same blocks the later passes use). Property: a cell's indent is how far its text starts right of its OWN block's left edge; text at the edge gets 0. Switch `INDENT_OWN_BLOCK`, **shipped OFF**. Reason: the D-step gate asks for every digital cell change to be listed by class, and the DEV As Printed rebuild was stopped at 24 of 153 workbooks (too slow alongside the tests). No new threshold: ch and INDENT_MAX_CHARS are unchanged, so no sensitivity check is needed.
- `tests/test_t22_d1_indent_block.py` (4, synthetic, neutral text): the block edge is 0 and the items keep 7; with the switch OFF (= old code) the levels are inverted (heading 6, item 0), so the fixed behaviour FAILS on the old code; the indent does not depend on where the block sits (shift 0 / 200).
- Local tools (git-ignored): `indtrace.py` (indent before/after `_indent_columns` + final), `inddiff.py` (indent changes per As Printed workbook, value changes), `rowsind.py`, `pdflines.py`.

Gates (switch ON for the measurement, shipped OFF):
1. Unit: d1 4 + t15_l2_indent + t20_p3_align + t15_l1_columns = 48; t20_p1_columns + t20_p9_layout + t14_n1 + t21_7b_colon_prefix = 46; lint + twin parity + d1 + l2 = 40 passed (final code). `test_engine_generality` passed; `no_probe_names` clean.
2. Digital cell changes (D-step gate), partial: 24 DEV As Printed workbooks built with ON (`docs/t22_check/d1_dev`) vs p8_dev, `docs/t22_check/d1_inddiff.txt`: **13 indent changes in 4 workbooks, 0 value changes.** Judged against the page:
   - fidelity_brokerage B11 `JOHN SMITH` / B14 `DALLAS TX ...` 7->0: TRUE fix. They are printed at x=52, the left edge of the address block. O22 `Additions` / O28 `Subtractions` 1->0: one-step jitter removed.
   - pitt_sample_w2 X129 `Local Wages, Tips, Etc` / X146 `Please note:` 0->6: follows the property. Page 3 prints them at x=575/576, 22 pt right of the column block's edge (`Total state income tax...` at x=553). On a form the box edge would be the better reference; boxes are not used here (OPEN, see NEXT RUN).
   - flowparse_bank_us_scan A6/A8 1->0 (a SCAN: the shared code reaches scans), utah_paystub_2 A24 1->2: small; not yet checked against the page.
   bancofcal_xyz live (`indtrace.py`): A6 `Operations` 0, A8 `Customers` 7, A13 `Wage expenses` 7, A16 `Net Cash Flow from Operations` 0, A10/A22/A31 `Cash paid for` 0 (was 6/0/0/6/6/6/6).
   Template download / Download Excel: `_indent_columns` runs only in the As Printed builder. Rule A is not touched.
3. Parity: switch OFF, so the counts equal the ratchet (test_twin_parity passes). Not measured with ON; indent is not a class I29 counts.
4. Checker: not run (switch OFF). The I13 indent-base invariant is the one to watch when it goes ON.
Generality: (a) yes; (b) pass; (c) detector = the indent diff over DEV: 3 documents besides the evidence so far (fidelity_brokerage, pitt_sample_w2, flowparse_bank_us_scan); the full list is owed; (d) no new constant.

Organized half of D1 (tcnj_financials: indented expense lines in column B, not A with an indent): NOT started. Organized has no indent concept; its columns come from the grid solver (structure_engine). It needs a fold of left-aligned label columns that never share a row into one label column with indent, the As Printed T15 L2 rule in shared form.

PROMPT FAULT: none new.

NEXT RUN (D1, run 2 of 2): (1) with `--set as_printed.INDENT_OWN_BLOCK=True`, finish the DEV As Printed build (`tools/t20_dev_build.py --kind as_printed --out docs/t22_check/d1_dev --set as_printed.INDENT_OWN_BLOCK=True`; it skips the 24 already built unless --force; do not run tests during it), run `inddiff.py docs/t21_check/p8_dev docs/t22_check/d1_dev`, and judge each change against the page. Flip ON if no value changed and no change is wrong. Run the checker for I13. (2) The Organized fold of indented label columns (tcnj evidence), in shared structure code; then step on to D2.

Deletable (listed, not deleted): docs/t22_check/d1_dev after the next run; earlier lists stand.

EYEBALL:
- Today every download is identical to run 11 (switch OFF).
- With `INDENT_OWN_BLOCK = True`, bancofcal_xyz As Printed: A6 `Operations` indent 0 and A8 `Customers` indent 7 (today 6 and 0, inverted against the page: `Operations` x=104, `Customers` x=138).
- `docs/t22_check/d1_dev/fidelity_brokerage_75511bcf.as_printed.xlsx` B11 `JOHN SMITH` and B14 `DALLAS TX 76262-8888`: no indent (p8_dev: indent 7, though the page prints them at the block's left edge).
- `docs/t22_check/d1_dev/pitt_sample_w2_a346fa66.as_printed.xlsx` X129 `Local Wages, Tips, Etc`: indent 6 (page 3 prints it 22 pt right of `Total state income tax` above it).
- `docs/t22_check/d1_dev/flowparse_bank_us_scan_037d7563.as_printed.xlsx` A6 `Business Checking Statement`: indent 0 (was 1): a scan reached by the same code.
- `pytest tests/test_t22_d1_indent_block.py -q`: 4 passed; `test_the_old_document_wide_base_inverted_the_levels` shows the fault.

## Run 13 - D1 INDENT - CAPPED (run 2 of 2); `INDENT_OWN_BLOCK` stays OFF; Organized half not built

No model call, nothing pushed. Held-out not opened. About 60 minutes, most of it two full DEV As Printed builds (130 + 153 workbooks).

What changed:
- `backend/engine/as_printed.py` `_indent_columns`: with `INDENT_OWN_BLOCK`, a line less than one character right of its block's edge gets indent 0. This is the jitter rule the next pass of the same function already states ("an edge less than one character deeper is the same edge"), applied to the block pass. Evidence: on the image page of saltlake_paycheck (a 5 pt body, so 2.5 pt characters), labels at x=64-67 rounded to indent 1. No new unit: the threshold is that pass's own unit (one character). Sensitivity (0.8 / 1.2 characters) NOT run.
- Switch comment: the reason it is still OFF.
- `tests/test_t22_d1_indent_block.py` +1 (5 total, synthetic, neutral text): `test_an_edge_less_than_one_character_deeper_is_the_same_edge`. It FAILS on run 12's rule (checked by exec'ing as_printed with the clause disabled: 1 failed), and a 1.3-character step is kept.
- Local tool `local_docs/t22_parity/indtrace.py`: `--on` sets the switch.

Gates (switch ON for the measurement, shipped OFF):
1. Unit: d1 5 + lint + engine_generality + t15_l2_indent + twin parity = 45 passed. `no_probe_names`: clean.
2. Digital cell changes (D-step gate). Full DEV As Printed build with ON (`docs/t22_check/d1b_dev`, 153 built, 0 failed, 475 s) vs `docs/t21_check/p8_dev`: golden_diff `docs/t22_check/d1b_golden.txt` = **191 differences in 26 workbooks: align (indent) 190, layout 1** (acu_how_to_read column C width 8.61 -> 7.75, which follows its indent 5 -> 0). **0 value changes** (`docs/t22_check/d1b_inddiff.txt`). By class:
   - **Shallow level loses a false indent (most changes): TRUE fixes.** bancofcal_xyz A6 `Operations` 6->0 and A8 `Customers` 0->7 (the evidence); fidelity_brokerage B11/B14 7->0; idaho_travel_summary D25/D27 6->0; ou_check_stub.scan A24-A28 5->0; feb2225 A3/A4 2->0; cfpb H25B/H25E section heads 1->0; fiserv A161 4->0; tcnj_financials.scan A22-A25 1->0.
   - **Deeper level gains its printed step: TRUE.** fdic_checks D10-D25 `b.`..`f.` 0->3 under `A.`/`B.` at the column edge. (On rows 6-9 the same letters are in column E: that is a column-placement fault, D3, not indent.)
   - **NOT judged, which is why the switch stays OFF:** (i) rises made after `_indent_columns`: pitt_sample_w2 H89-H95 0->1. `_indent_columns` gives them 0 (indtrace), and a later block pass sets 1. utah_paystub_2 E5/E7/E8 4->5 (and the scan twin). (ii) OCR x jitter wider than one character: saltlake_paycheck A33/A37/A48 0->1 (3 pt on a 2.5 pt character). Not judged against the page: flowparse_card_us_scan A8/A10 1->2, irs6744_w2_mcguire A14-A26 0->1, isu_paycheck D24 0->1.
   Rule A: `_indent_columns` runs only in the As Printed builder; the template download and Download Excel are not touched.
3. Parity: switch OFF, so the counts equal the ratchet (test_twin_parity passes). Indent is not a class I29 counts. Of the 26 changed workbooks, 10 are scans or photos, so the shared code reaches them.
4. Checker (I13): not run. It is moot with the switch OFF.
Generality: (a) yes; (b) pass; (c) detector = the indent diff over all 153 DEV documents. Besides the evidence document: fidelity_brokerage, idaho_travel_summary, fdic_checks, ou_check_stub.scan (listed in EYEBALL); (d) no new constant; sensitivity owed.

Organized half of D1 (tcnj_financials: `Depreciation expense` etc. in column B, not A with an indent): NOT built. Traced only: the Organized writer (`app/services/excel_organized.py:289`) writes `Alignment(horizontal=al)` and no indent, and columns come from `column_fold.fold_columns` (shared with As Printed) through `structure_engine._fold_columns`. A fold of a text-only column whose cells never share a row with the label column, done per block (tcnj's balance sheet shares row 66 between A and B, so a whole-column fold fails), plus an `indent` key carried by the writer. This is the next D1 work if the owner reopens the step. Under the cap rule it is now OPEN.

PROMPT FAULT: none new.

NEXT RUN: D2 (SECTION GAPS AND CENTERED TITLES). D1 is CAPPED. To flip `INDENT_OWN_BLOCK` later (about 30 minutes): find the writer pass that sets pitt H89 to 1 after `_indent_columns` gives 0 (search the As Printed writer for an indent re-base by block), make it follow the same block, then rebuild with `--set as_printed.INDENT_OWN_BLOCK=True` and re-judge the unjudged list above.

Deletable (listed, not deleted): docs/t22_check/d1_dev (superseded by d1b_dev); earlier lists stand.

EYEBALL:
- Every download today is identical to run 12 (switch OFF).
- `docs/t22_check/d1b_dev/bancofcal_xyz_f2f197ef.as_printed.xlsx` (switch ON build): A6 `Operations` has no indent, and A8 `Customers` has indent 7, as the page prints them (x=104 / x=138). In p8_dev they are inverted (6 / 0).
- Same folder, `idaho_travel_summary_05913d3b.as_printed.xlsx` D25 `Baggage`, D27 `Meals`: no indent (p8_dev: 6).
- Same folder, `ou_check_stub_scan_48143d7b.as_printed.xlsx` A26 `Description`, A27 `Health Insurance B`: no indent (p8_dev: 5). This is a scan reached by the shared code.
- Same folder, `fdic_checks_505e2fb0.as_printed.xlsx` D10 `b.`: indent 3 under D8 `B.` (p8_dev: 0).
- Same folder, `pitt_sample_w2_a346fa66.as_printed.xlsx` H89 `Benefit Credit`: indent 1 (p8_dev 0). This is the unjudged rise that keeps the switch OFF.

## Run 14 - D2 SECTION GAPS AND CENTERED TITLES - PARTIAL (run 1 of 2); both rules built, shipped OFF

No model call, nothing pushed. Held-out not opened. About 60 minutes.

Trace (evidence only): bancofcal_xyz page 1 (cash flow) sets its lines 3 pt apart (0.3 type sizes) and its sections 17 pt apart at 12 pt type (1.42 sizes). AP4 (`BLANK_ROW_GAP` = 1.5 sizes, absolute) asks for more, so no blank row separated the sections. Page 3 (P&L) has centred titles only because a drawn box centres them (`_align_in_box`). Unboxed centred titles were left-aligned in A. `_centred_head_lines` (the T21 rule) is OFF because it joins the pieces of a cut line.
Carson digital "Page 3 of 6" and the repeated name/account row: NOT reproduced on this branch. Neither occurs in `docs/t21_check/p8_dev/carson_bank_6pg_f1aa9c97` (As Printed or Organized; checked with `repeats.py`). The owner's screenshot is from an older staging build.

What changed:
- `backend/engine/as_printed.py`:
  1. Row pass split into measure then assign. New `_ordinary_gap` (median positive gap between a page's printed rows, None under 3 gaps) and `_blank_row_before`. Switch `SECTION_GAP` (OFF) with `SECTION_GAP_EM` = 1.0. Property: a gap that holds at least one more line of the type below it, beyond the page's ordinary leading, is one blank row. The old absolute rule still holds. With the switch OFF the code is the old condition exactly.
  2. `_centred_title_lines` (switch `CENTRED_TITLE`, OFF), called in `_head_foot_lines`. Property: on each page, above its first figure, a row holding ONE single-line text cell (not boxed, not filled, not a paragraph) whose middle is the page text's middle (`CENTRED_TOL`) and which clears both edges by 2 sizes is centred across the columns that page uses. It never joins pieces.
- `tests/test_t22_d2_gaps_titles.py` (7, synthetic, neutral text). They show the old behaviour (no blank row at 1.4 sizes; title left) and the new behaviour, and cover a double-spaced page (no blank row per line), the old rule, and a two-piece row (never centred).
- `tools/t20_dev_build.py`: `--set` also takes a number (for the 20% sensitivity build).
- Local (git-ignored): `gaps.py` (line gaps from pdfplumber), `dumpap.py`, `gapdiff.py` (blank rows / centred / other per workbook), `repeats.py`.

Gates (both switches ON for the measurement, shipped OFF):
1. Unit: d2 7 + d1 5 + t15_l2_indent + t20_p3_align + layout lint + twin parity + engine_generality = 67 passed. `no_probe_names`: clean.
2. Digital cell changes (D-step gate). Full DEV As Printed build ON (`docs/t22_check/d2_dev`, 153 built, 0 failed, 485 s) vs `docs/t21_check/p8_dev`, listing `docs/t22_check/d2_gapdiff.txt`: 37 workbooks change. **57 blank rows added, 0 removed. 15 cells newly centred in place. 28 centred titles move to the first column of their centre-across span (value unchanged). 0 values changed.** By class:
   - Section gaps: bancofcal_xyz +5 (the evidence: blank rows before `Operations`, `Investing Activities`, `Financing Activities`, `Net Increase in Cash`). Also tcnj_financials +11, bank-statement-sample +5, wsu_invoice_2pg +3, fdic_checks +3. Not judged one by one.
   - Centred titles: bancofcal_xyz A1/A2 (evidence), tcnj_financials `Sample Company`/`Balance Sheet`, BS-2023-YE / BS-2024-* titles, portland_po letterhead lines, oregon_invoice `INVOICE`. Not judged one by one; SampleBill r121/r123 (mid-document page) is to be checked against the page.
   - **TRUE faults, which keep SECTION_GAP OFF:** (i) pitt_sample_w2 r86-88: a blank row now splits a form box's caption `Box 1` from its label `Wages, Tips & Other Compensation`, and `Box 1`/`Box 3`/`Box 5` move D/P/Y -> G/Q/Z. A dense form has a small ordinary gap, so a caption-to-label gap inside ONE drawn box qualifies. (ii) Blank rows cut the blocks that later passes use (`_row_blocks`: an empty row ends a block), so cells move column: all_sales_final (photo receipt) `TAX` A -> B and indent C3/C13 1 -> 0. pitt r130 `Football Tickets` col 18 -> 5 is not traced yet.
   - CENTRED_TITLE also stays OFF until its 43 changes are judged against the pages (next run, before anything else).
   Template download / Download Excel: both rules run only in the As Printed builder (Rule A untouched).
3. Parity: switches OFF, so the counts equal the ratchet (test_twin_parity passes). Frozen twins with ON: NOT run (owed). The bancofcal scan twin gets 2 of the digital's 5 section blank rows and its `XYZ Company` centred (`Cash Flow | Statement` is split on the scan: a reading/line fault, S5.1 class).
4. Checker: not run (switches OFF).
Generality: (a) yes; (b) pass; (c) detector = the DEV diff above. Besides the evidence document: tcnj_financials, fdic_checks, BS-2023-YE, portland_po (in EYEBALL); (d) SECTION_GAP_EM = 1 type size = "room for one more line", relative to the page's own ordinary gap. Sensitivity 0.8/1.2: NOT run (owed; `--set as_printed.SECTION_GAP_EM=0.8` now works). On the evidence page, `Operations` sits at 1.03 (it flips at 1.2), and the P&L `Income` at 0.82 (it flips at 0.8).

PROMPT FAULT: none new.

NEXT RUN (D2, run 2 of 2): (1) SECTION_GAP: a gap between two rows inside ONE drawn box (same `box` on both sides) is never a section gap, and blank rows from this rule must not cut blocks (pass the inserted blank rows to `_row_blocks` as non-breaking, or insert them after the block passes). Rebuild (`--set as_printed.SECTION_GAP=True`), re-run `gapdiff.py`, and judge pitt, all_sales_final, tcnj, bank-statement-sample against the pages. (2) CENTRED_TITLE: judge the 43 changes (SampleBill first), then rebuild it alone. (3) Sensitivity builds at 0.8/1.2, frozen twins with ON (`local_docs/t22_parity/frozen_switch.py`), checker overlay vs p8_dev_chk, flip what passes.

Deletable (listed, not deleted): docs/t22_check/d2_dev after the next run; earlier lists stand.

EYEBALL:
- Every download today is identical to run 13 (both switches OFF).
- `docs/t22_check/d2_dev/bancofcal_xyz_f2f197ef.as_printed.xlsx` (switches ON): blank rows 6, 18, 29, 39 between the cash-flow sections, and A1 `XYZ Company`/A2 `Cash Flow Statement` centred across A:C (p8_dev: no blank rows, titles left).
- Same folder, `tcnj_financials_3c424fe0.as_printed.xlsx` rows 65-66 `Sample Company` / `Balance Sheet`: centred across the sheet (p8_dev: left in B).
- Same folder, `BS-2023-YE_5532a8cc.as_printed.xlsx` row 2 title: centred, starting in A.
- Same folder, `pitt_sample_w2_a346fa66.as_printed.xlsx` rows 86-88: blank row between `Box 1` and `Wages, Tips & Other Compensation`, with Box 1 moved to G. This is the fault that keeps SECTION_GAP OFF.
- `pytest tests/test_t22_d2_gaps_titles.py -q`: 7 passed.

## Run 15 - D2 SECTION GAPS AND CENTERED TITLES - CAPPED (run 2 of 2); `SECTION_GAP` and `CENTRED_TITLE` stay OFF

No model call, nothing pushed. Held-out not opened. About 60 minutes. Both run-14 faults of SECTION_GAP are fixed in shared code, and a third (a twin fault) was found and fixed. The twin ratchet still rises with the switch ON, so it stays OFF and D2 is CAPPED.

What changed (`backend/engine/as_printed.py`, all inert with `SECTION_GAP` OFF; the old condition is unchanged):
1. **A gap inside ONE drawn box is never a section gap** (`_same_box`): when cells of the rows on both sides of the gap sit in the same drawn box, no blank row. Run-14 evidence: pitt_sample_w2 `Box 1` caption / `Wages, Tips & Other Compensation` label.
2. **Section blank rows cut no block** (`_open_section_gaps`): the row pass now only MARKS the row after a section gap (`_gap_before`). The blank rows are opened after `_indent_columns`, so every pass that reads runs of occupied rows as blocks (column folds, the column ladder, indents) sees exactly the rows of the old code. No row is opened where the row above is already empty or a cell spans the gap. The rule can now only add blank rows and cannot move a cell sideways. Run-14 evidence: all_sales_final `TAX` A -> B, pitt `Football Tickets` col 18 -> 5.
3. **The ordinary gap counts every gap, negative ones too** (`_ordinary_gap`). Found on the frozen twins: an OCR line is put in type terms by padding its box, padded boxes overlap, and run 14 dropped those non-positive gaps. That made the scan's ordinary gap 12.9 pt where the digital twin's is 1.6 pt (tcnj_financials page 1), so the scan got 0 of the digital's 5 section rows. With every gap counted, both members get the same 5 rows (`Service revenue`, `Operating Expenses:`, `Operating Income`, `Other Item:`, `Income tax expense`). This is a shared-code property (the gap less the ordinary gap is the extra white between rows, whatever height the boxes are drawn), not a scan branch.
- `tests/test_t22_d2_gaps_titles.py` +4 (11 total, synthetic, neutral text): `test_a_gap_inside_one_drawn_box_is_not_a_section_gap`, `test_a_section_gap_row_is_opened_after_the_block_passes`, `test_no_section_gap_row_where_the_row_above_is_empty_or_a_cell_spans_it`, `test_the_ordinary_gap_counts_overlapping_line_boxes`. The helper tests fail on run 14's code because the helpers did not exist. The overlap test fails on run 14's `_ordinary_gap`, which gives 11.5 instead of -1 and so adds no blank row.
- Local (git-ignored): `gaprows.py` (the section blank rows each twin member gets, frozen), `gapmeas.py` (each page's ordinary gap and the gaps it judges).

Gates:
1. Unit: d2 11 + d1 5 + twin parity + layout lint + engine_generality + t15_l2_indent = 56 passed. `no_probe_names`: clean.
2. Digital cell changes: switch OFF, so no download changes. The DEV rebuild with ON was started and then STOPPED after fix 3 changed the rule (13 of 153 built; the partial output was deleted). Owed.
3. Parity (frozen twins, `local_docs/t22_parity/frozen_switch.py`, `docs/t22_check/d2b_frozen_on.md`), As Printed structure total vs the ratchet: OFF **2,539**; ON with run 14's ordinary gap 2,576 (+37); ON with this run's rule **2,570 (+31)**. Organized: 2,515, unchanged. Per pair (ON, final): bancofcal_xyz.scan 50 -> **1** (the evidence pair is now almost equal), tcnj_financials.scan 2 -> 2 (was 34 with run 14's gap), scan_utep 124 -> 120; rises: isu_paycheck.scan 124 -> 169, unm_paystub.scan 113 -> 139, photo_carson 596 -> 602, scan_carson 548 -> 551, photo_utep 124 -> 128. Cause of the rises (`gaprows.py`): the twins still put section rows in DIFFERENT places. unm: the digital opens one before the `Employee | UNM ID | ...` heading row, the scan opens one before `Taxes`. photo_carson: the digital opens 1, the photo opens 7 (`TRUE CHECKING`, `ACCOUNT ACTIVITY SUMMARY`, three table headings). bancofcal scan: 2 of the digital's 4 (`Operations` and `Investing Activities` missing). One blank row out of place shifts every row below it, so each mismatch costs dozens of "moved" cells. The scan's line tops and bottoms (ink, padded) are not yet the digital's type boxes. This is a READER input (size_em / line box in em at the reader boundary, step 3's open remainder), not a layout branch: **OPEN for the reader**.
4. Checker: not run (switch OFF).
Generality: (a) yes; (b) pass; (c) detector = `gaprows.py` over the 26 frozen pairs above (other than the evidence: tcnj_financials, unm_paystub, isu_paycheck, carson); the DEV listing is owed with the rebuild; (d) no new constant; the 0.8/1.2 sensitivity is still owed.

CENTRED_TITLE: partly judged, still OFF. SampleBill page 4 `BILL ACCOUNT NUMBER` (x 224-348) and `Summary of Usage by Meter` (x 217-354) share a centre axis of about 286. The page text spans 40-575 (centre 307), so they are centred on a block, not the page. Centring them across the sheet moves their centre about 21 pt. That is small but it is not what the page prints. Their old place (left in the column at x=224) was already faithful. Class: harmless, not an improvement. Judged as true improvements (looked at in the listing, not against each page): calif_restaurant letterhead lines 1-5, flowparse_cafe 1-2, feb2225 1-2, BS-2024 titles. The rest of the 43 are not judged. Under the cap it stays OFF.

PROMPT FAULT: none new.

NEXT RUN: per the OWNER DECISION, **D1 reopened** (one run): find the writer pass that sets pitt H89 to 1 after `_indent_columns` gives 0, make it follow the same block, rebuild with `--set as_printed.INDENT_OWN_BLOCK=True`, judge the EYEBALL list against the pages, and flip it ON if no TRUE fault remains. Then the Organized half (a per-block indent carry, tcnj). After that, D3. SECTION_GAP can be flipped later once the twins' line boxes agree (reader work). Then rebuild the DEV list with ON, run `gapdiff.py docs/t21_check/p8_dev <out>`, check that the frozen As Printed total does not rise, and flip it.

Deletable (listed, not deleted): docs/t22_check/d2_dev (run 14's ON build; superseded once the rebuild is done); earlier lists stand.

EYEBALL:
- Every download today is identical to run 14 (both switches OFF).
- With `SECTION_GAP = True` (frozen twins, `python local_docs/t22_parity/gaprows.py tcnj_financials.scan`): the digital and the scan of tcnj_financials both get a blank row before `Service revenue`, `Operating Expenses:`, `Operating Income`, `Other Item:` and `Income tax expense`. In run 14 the scan got none.
- Same tool, `bancofcal_xyz.scan`: the digital gets blank rows before `Operations`, `Investing Activities`, `Financing Activities` and `Net Increase in Cash`. The scan gets the last two only (the open reader fault).
- pitt_sample_w2 As Printed with ON (NOT yet rebuilt; the expected result, to be checked in the owed DEV build): no blank row between `Box 1` and `Wages, Tips & Other Compensation`, and `Box 1` stays in its run-13 column (the two are in one drawn box).
- `pytest tests/test_t22_d2_gaps_titles.py -q`: 11 passed.

## Run 16 - D1 INDENT REOPENED (owner decision) - As Printed half DONE, `INDENT_OWN_BLOCK` ON; Organized half NOT built (OPEN, NEEDS OWNER)

No model call, nothing pushed. Held-out not opened. About 75 minutes (one full DEV As Printed build, 587 s, plus the gate tests).

Trace (evidence only): pitt_sample_w2 H89 `Benefit Credit` got indent 0 from `_indent_columns` and 1 in the workbook. The cause is the writer's gutter (`excel_as_printed._gutters`, RUN T12 A7). A right-aligned figure with a left-aligned cell beside it gives BOTH cells one character of indent. `excel_align.normalise` then reads the left cell's gap as an indent LEVEL. In that column, some labels have a figure beside them (`Benefit Credit`) and some do not (`Parking`, `Dependent Care`). So the block's base stayed 0, three or more labels shared the gap of 1, and the gap was kept as a false level. With the switch OFF the fault was hidden: the document-wide base gave every label a false 1, and the base pass took it off again.

What changed:
- `backend/app/services/excel_as_printed.py` `_gutters`: with `INDENT_OWN_BLOCK` the one-character gap goes to the RIGHT-aligned (figure) cell only. This is the Organized rule of T20 Phase 3 (`_separate_touching`). Property: a gap that keeps a figure off its neighbour is a separation, not a printed level. No new constant.
- `backend/engine/as_printed.py`: **`INDENT_OWN_BLOCK = True`** (the comment says why).
- `tests/test_t22_d1_indent_block.py` +3 (8 total, synthetic, neutral text): `test_the_gap_beside_a_figure_is_not_an_indent_level` (labels at one edge, one without a figure: all indent 0, figures get the gap; FAILS on the old writer, see `test_the_old_gutter_made_a_false_level`, where `first label` = 1 and `third label` = 0), and `test_the_own_block_indent_ships_on`.
- Local (git-ignored): `normspy.py` (indents of a column before/after excel_align), `indrise.py` (indent rises only), `orgcells.py` (Organized writer cell dicts); `indtrace.py` prints each cell's box.

Gates:
1. Unit: d1 8 + t15_l2_indent + t20_p3_align + t12_as_printed + d2 + twin parity + layout lint + engine_generality = **122 passed**. `no_probe_names`: clean.
2. Digital cell changes (D-step gate). Full DEV As Printed build ON (`docs/t22_check/d1c_dev`, 153 built, 0 failed) vs `docs/t21_check/p8_dev`. golden_diff (`docs/t22_check/d1c_golden.txt`): **625 differences in 56 workbooks: align 613, layout 12** (column widths that follow a removed indent, about 1 character narrower). **0 value changes** (`docs/t22_check/d1c_inddiff.txt`). By class:
   - **Gap on the left cell removed (most of the 613, all 1->0):** dates and labels beside a right-aligned figure (mobile_vendor_list H dates, carson `Number`, cfpb fees, saltlake/utah/ou `Description` columns). The figure's cell keeps its one-character gap, so the two never touch. This also serves the D4 property (an inset exists only where the page prints a gap).
   - **Rises (76, `docs/t22_check/d1c_rises.txt`), judged:** bancofcal_xyz A8-A34 0->7 and fdic_checks D10-D25 0->3 are the TRUE inversion fixes (evidence and run 13). pitt Z88-Z108 4->5, utah_paystub_2 E5/E7/E8 4->5, fiserv A176-A184 1->2, flowparse_card scan A8/A10 1->2, photo_carson A146 1->2 and utah scan A22-A28 are the printed step from `_indent_columns`; the old writer subtracted the gap (base 1) from it, so these are TRUE. Small printed offsets of 1-1.2 characters: irs6744_w2_mcguire A14/A16/A26 0->1 (captions at x=60, column edge `15 State` at x=56; the cells carry no drawn box, so the box edge is not available: OPEN) and saltlake_paycheck A33-A59 0->1 (image page, 3 pt on 2.5 pt characters). Both follow the property; not faults. ou_check_stub.scan C34/C37 0->1: same class, not checked against the page. pitt X129/X146 0->6: a 22 pt step on page 3, judged in run 12.
   - **pitt H89-H99: now 0** (the unjudged rise of run 13 is gone).
   Rule A: `_indent_columns` and `_gutters` run only in the As Printed writer. The template download and Download Excel are not touched.
3. Parity: `tests/test_twin_parity.py` with the switch ON passes, including `test_ratchet_is_current`, so no pair's structure count moved (indent is not an I29 class). Totals unchanged: Organized 2,515, As Printed 2,539.
4. Checker: I13 overlay on d1c_dev vs p8_dev_chk NOT run (owed; run `tools/fidelity_check.py --set dev --index-dir docs/t22_check/d1c_dev` and compare I13/I12).
Generality: (a) yes; (b) pass; (c) detector = the DEV indent diff over all 153 documents. Besides the evidence, the fix acts on fdic_checks, fidelity_brokerage, idaho_travel_summary, mobile_vendor_list and ou_check_stub.scan; (d) no new constant (gap of one character as before; the jitter rule's one character from run 13; its 0.8/1.2 sensitivity is still owed).

Organized half (tcnj_financials `Depreciation expense` in B, not A with an indent): NOT built, so it is **OPEN, listed NEEDS OWNER** per the owner decision (a run that leaves work stops on it). Traced: the Organized writer's cells (`render_regular`) carry `row`, `col`, `word_ids`, `_rid` and no x position. A per-block fold needs word geometry carried to that writer (or done in `structure_engine` before it), and a rule for the column it empties (B then holds only titles such as `Sample Company`). The property to build: in one block (run of occupied rows, one `_rid`), a left-aligned text column whose cells sit only on rows where the column to its left is empty, between rows that column fills, moves into it with indent = its printed step from the block's edge.

PROMPT FAULT: none new.

NEXT RUN: D3 (COLUMNS BY POSITION), per the order. The Organized indent fold waits for the owner (above). The I13 checker overlay on d1c_dev is owed (about 10 minutes) and can go first.

Deletable (listed, not deleted): docs/t22_check/d1_dev, docs/t22_check/d1b_dev (superseded by d1c_dev), docs/t22_check/d2_dev.

EYEBALL:
- bancofcal_xyz As Printed (any build of this commit, or `docs/t22_check/d1c_dev/bancofcal_xyz_f2f197ef.as_printed.xlsx`): A6 `Operations` has no indent, and A8 `Customers` to A15 `Income taxes` have indent 7, as the page prints them (x=104 / x=138). Before: 6 / 0, inverted.
- pitt_sample_w2 As Printed H89 `Benefit Credit`, H91 `Imputed Income`: indent 0, like H101 `Parking`. The figure in G89 keeps its one-character gap from the right edge.
- fdic_checks As Printed D10 `b.` to D12 `d.`: indent 3 under D8 `B.`.
- idaho_travel_summary As Printed D25 `Baggage`, D27 `Meals`: no indent (before: 6).
- mobile_vendor_list_8pg As Printed H5 `2026-07-22` (a date beside a figure): touches the left edge of its cell (before: one indent).
- ou_check_stub.scan As Printed A26 `Description`, A27 `Health Insurance B`: no indent (before: 5). This is a scan reached by the same code.

## Run 17 - D3 COLUMNS BY POSITION - PARTIAL (run 1 of 2); trace only, no engine change. Run 16's owed checker gate closed

No model call, nothing pushed. Held-out not opened. About 60 minutes. Findings file re-read: unchanged since 12 Dec.

**Run 16's owed gate 4 (closed):** `tools/fidelity_check.py --set dev --ap-dir docs/t22_check/d1c_dev --org-dir docs/t21_check/p8_dev` (`docs/t22_check/d1c_dev_chk.json`) vs `docs/t21_check/p8_dev_chk.json`: **0 of 459 file entries differ on any invariant**, totals identical (AP I4 40, I5 14, I13 0, I12 0, I18 100, I19 107, I21 59; Org unchanged). `INDENT_OWN_BLOCK` ON adds no breach.

D3 trace (evidence only, tcnj_financials As Printed, `local_docs/t22_parity/solvespy.py`, which prints the solved document grid and every cell's span):
- **The evidence geometry is not "the same x".** The income-statement inner figures (`100`, `1,200`, `60`, `40`, `405`) END at x=318 on pages 1-2. The balance sheet's first amount column ends at x=298 on page 3. They are 20 pt apart (1.7 type sizes at body 12). The retained-earnings figures end at x=357-363. The solver gives three separate fine columns (lines ... 247, 298, 318, 342, 361 ...). So far that is correct: the strict property ("start or end at the same x") does NOT ask for these to share a column. See PROMPT FAULT below.
- **Why B holds only titles on pages 1-2.** The document has ONE grid (12 lines), and `_fold_unsupported_columns` (`column_fold.fold_columns`) folds it to 4 columns. Supported neighbours that share no row fold in order of FEWEST rows first. So the 318-figure column first takes in the retained-earnings column (357) and the 328-348 liabilities label column. From then on it shares balance-sheet rows 59-73 with the 298 column (B) and can never fold into it. B keeps the balance-sheet figures plus the left edges of the centred titles. The order of the folds decides the result, not the positions.
- Rejected hypothesis (tested, `local_docs/t22_parity/trimspy.py`): the right-hand `$13,060` (printed at x=495) is widened by the solver to start in the 298-318 column (span (5,6)). Trimming it to its printed start (9,2) changes nothing in the workbook, so it is not the blocker.

Design for run 2 (stated as properties, nothing taken from the evidence):
1. **Fold by distance before fold by row count.** Two neighbouring supported columns that share no row are one printed column only when their printed edges are close. The left edges for text and the right edges for figures must lie within the page's edge tolerance (`column_fold.edge_tolerance`, 0.6 of a character). When several pairs may fold, the CLOSEST pair (smallest edge distance in characters) folds first, not the pair with the fewest rows. This makes the result follow position, and it is the D3 property as written.
2. **A centred title's left edge is no column position.** A cell whose middle is the middle of the block below it (the `CENTRED_TOL` test) does not count as a cell that "uses" the column it starts in, for the fold's row test and for the widths. It is placed afterwards, across the columns it covers. This is the "no column is created for a position that no content on that page uses" half.
3. Measure both rules on all 153 DEV workbooks with `gapdiff`/`golden_diff` style listings (column of each value before/after) before any switch. Ship each rule behind a switch that is ON only if no value changes and the twin ratchet does not rise.
Not traced yet: bancofcal_xyz (two labels at column B's x placed in A, A 66.7 wide) and the wrapped label `Total liabilities and / owners' equity` (C74 holds both lines; the amount `13,060` sits on row 75 under `Total assets`, so the second line is not on its amount's row). Both belong to run 2.

Gates: no engine change in this run. Unit, digital, parity and checker gates are not needed. The test suite is unchanged.

PROMPT FAULT: the D3 evidence says the tcnj income-statement figures "end at the same x as the balance sheet's first amount column (column B)". Measured with pdfplumber, they end at x=318 and x=298, which is 20 pt or 1.7 type sizes apart, on different pages. A rule that merged them because they are at "the same x" would need a tolerance of about 2 type sizes. That would also merge true neighbouring amount levels elsewhere. The corrected target: B must not hold only titles on the income-statement pages (rule 2 above). Each figure column follows its nearest printed edge (rule 1). Whether the inner figures then land in B is a result to be checked, not a requirement.

NEXT RUN (D3, run 2 of 2): build rules 1 and 2 above in `column_fold.py` / `as_printed._fold_unsupported_columns`, using synthetic unit tests. The rule-1 test: three columns A/B/C, where B-C share no row and are far apart, and A-B share no row and are close. The old code folds B-C (fewer rows), the new code folds A-B. Note that `column_fold` is SHARED with Organized (structure_engine), so the golden diff and Organized cell-identity gates apply. Then do the full DEV AP build, list the column changes, and run the frozen twins (`python -m tests.test_twin_parity`). Then trace bancofcal and the wrapped-label row. If the twin ratchet rises or a value moves, the step is CAPPED with the switch OFF.

Deletable (listed, not deleted): docs/t22_check/d1_dev, d1b_dev, d2_dev (unchanged list).

EYEBALL:
- No download changes in this run. Every workbook is identical to run 16.
- `docs/t22_check/d1c_dev/tcnj_financials_3c424fe0.as_printed.xlsx`: B1-B3 / B17-B19 / B27-B29 hold only the centred titles, and the inner figures are in C6-C14 / C35-C43. On the PDF (page 1) those figures end at x=318, and on page 3 the balance sheet's `1,550` ends at x=298, so the two are not quite under each other. This is the D3 fault still open.
- Same workbook, C74 `Total liabilities and / owners' equity` (two lines in one cell) and D73 `4,165`, D75 `13,060`: the wrapped label is not on its amount's row. Still open.
- `docs/t22_check/d1c_dev_chk.json`: the same counts as `docs/t21_check/p8_dev_chk.json`, which means the D1 switch has no checker cost.

## Run 18 - D3 COLUMNS BY POSITION - CAPPED (run 2 of 2); rule 1 built, `FOLD_BY_DISTANCE` stays OFF

No model call, nothing pushed. Held-out not opened. About 60 minutes (one full DEV build of both downloads, 1,066 s, plus the gate tests). Findings file re-read: unchanged since 12 Dec.

What changed:
- `backend/engine/column_fold.py`: **`FOLD_BY_DISTANCE`** (OFF). This is rule 1 of run 17. When several neighbouring pairs of supported columns may fold (they share no row), the pair whose printed edges are CLOSEST folds first: right edges when both columns hold mostly right-aligned or figure cells, left edges when both hold mostly left-aligned cells, otherwise the nearer of the two. Pairs without measured edges come last, in the old order. `_printed_edges` ignores spanning and centred cells, because a title placed across columns is not a position of the column it starts in. That is rule 2's "no column position" half, applied to the ordering only. No new threshold: the rule only orders folds that the existing test already allows. With the switch OFF the code path is unchanged.
- `tests/test_t22_d3_fold_distance.py` (4 tests, synthetic geometry, neutral text). `test_the_closest_pair_folds_first` has three columns: A and B share a printed edge, C is far away, and A shares a row with C. With the rule ON, B folds into A. `test_the_old_order_followed_row_counts` shows that the old order folds B into C instead, so the first test FAILS on the old code.
- Local (git-ignored): `local_docs/t22_parity/coldiff.py` lists, per workbook, each cell whose address changed (matched by sheet, value and occurrence) and any change to the value multiset.

Gates:
1. Unit: d3 4 + t21_7b_refold + t15_l1_columns + engine_generality + layout lint + twin parity = **68 passed**. `tools/no_probe_names.py`: clean.
2. Digital/position changes with the switch ON (`docs/t22_check/d3_dev`: 306 built, 0 failed, `--set column_fold.FOLD_BY_DISTANCE=True`). As Printed vs `d1c_dev` (`docs/t22_check/d3_ap_diff.txt`): **954 moved cells in 11 workbooks**. Organized vs `p8_dev` (`docs/t22_check/d3_org_diff.txt`): **11 moved cells in 3 workbooks**.
   - **tcnj_financials (evidence) moved as targeted:** the inner figures go C -> B (`100`, `1,200`, `60`, `40`, `405` on both income statements), the outer figures D -> C, and the centred titles B -> A, so B no longer holds only titles. The wrapped label's merge becomes C74:C75 (vertical), which puts `owners' equity` on the row of `13,060`. Column widths are A 45 / B 24 / C 52 / D 10 (before: 31 / 27 / 29 / 46). One open point: the income-statement totals (x1=361) now sit in C, the balance sheet's liabilities label column. That follows position (C spans 328 onwards) but puts a figure into a text column.
   - **Not judged, and they block the switch:** fiserv_merchant_5pg (digital) has **770 moves and 15 -> 16 columns**. The date column moves B -> C, so the new order leaves a column unfolded that the old order folded. irs6744_1099R_ssa1099 has 75 moves and 9 -> 8 columns. photo_carson has 41 moves and **one cell type change**: K151 `2019-08-26` was a date, and L143 `08/26/2019` (text) becomes a date. The text is the same, but the type differs, so this counts as a structure change. carson_bank_6pg (digital) moves its `Date` column D -> E on rows 112-115 (12 moves). pitt, boa, cfpb H25B, portland_po, photo_utep and scan_carson have 1-8 moves each. Organized: garcia scan (6), utep_paystub (3) and scan_utep (2), all moving one column left.
   - 0 text changes anywhere.
3. Parity with ON: not run (the frozen twins with ON were not reached). Totals unchanged because the switch is OFF: Organized 2,515, As Printed 2,539.
4. Checker on d3_dev: not run.
Generality: (a) yes; (b) pass; (c) detector = the DEV position diff above. Besides the evidence, the rule acts on fiserv, irs6744_1099R, carson, pitt, boa, cfpb, portland and utep. (d) no new constant, so the sensitivity check does not apply.

Result (CAPPED, by the cap rule): the evidence target moved (tcnj inner figures in B, B no longer titles only), but a digital document gained a column and a cell changed type, so by the run-17 rule (a value or structure regression -> switch OFF) the switch ships OFF and D3 counts as not done. Not reached: bancofcal (labels at column B's x placed in A) and rule 2 as a placement pass (centred titles across the columns they cover).

PROMPT FAULT: none new.

NEXT RUN: per the order, **step 6** (FURNITURE AND REPEAT TOLERANCE). D3 remainder for a later run (about 30 minutes, d3_dev already built): trace fiserv's 16th column (`coldiff.py docs/t22_check/d1c_dev docs/t22_check/d3_dev .as_printed.xlsx --show 50`, then `solvespy.py` on page 1). The likely property is that a closest-first fold can strand a column that only the row-count order could fold; a fix would be "fold by distance only among pairs whose result still lets every column fold that folded before" or "distance order only within one page group". Also trace photo_carson's L143 type change. Flip only if 0 columns rise, 0 types change, and the frozen twins (`local_docs/t22_parity/frozen_switch.py`) do not rise.

Deletable (listed, not deleted): docs/t22_check/d1_dev, d1b_dev, d2_dev (unchanged list). `docs/t22_check/d3_dev` stays as the input for the D3 remainder.

EYEBALL:
- No download changes in this commit (the switch is OFF). Every workbook equals run 16/17.
- `docs/t22_check/d3_dev/tcnj_financials_3c424fe0.as_printed.xlsx` (switch ON): B6 `100`, B7 `1200`, B8 `60`, B12 `40`, B14 `405` (inner figures under the balance sheet's B61 `1550`); A1-A3 titles; C4 `2750`, C15 `945`. Compare with `docs/t22_check/d1c_dev/` (C/D and titles in B).
- `docs/t22_check/d3_dev/fiserv_merchant_5pg_9c3bf4ca.as_printed.xlsx` vs d1c_dev: 16 columns instead of 15; dates in C, not B. This is the fault that keeps the switch OFF.
- `docs/t22_check/d3_dev/photo_carson_bank_6pg_39c8b8cc.as_printed.xlsx` L143: a date cell, where d1c_dev has the text `08/26/2019`.
- `docs/t22_check/d3_dev/carson_bank_6pg_f1aa9c97.as_printed.xlsx` E112-E115: the `Date` column one column right of d1c_dev (D).

## Run 19 - D4 CELL ALIGNMENT AND INSET - PARTIAL (run 1 of 2); cause found, checker refined (I30), `FIGURE_EDGE_INSET` built and shipped OFF

No model call, nothing pushed. Held-out not opened. About 70 minutes (one full DEV As Printed build, 637 s). Findings file re-read: unchanged since 12 Dec. Order note: run 18's NEXT RUN said step 6. The prompt's order is step 5, then D1-D6, then step 6, so D4 is the first step not DONE or CAPPED. Run 18's pointer was wrong, and this run follows the prompt.

Trace (evidence only, carson_bank_6pg digital, `local_docs/t22_parity/alignspy.py` / `rowspy.py`):
- **The setting that makes the inset** is `alignment.indent = 1` on right-aligned cells. Number formats carry no `_)` padding (`"$"#,##0.00`, `0.00`). It is written by `excel_as_printed._gutters` (RUN T9 3.5 / T12 A7; since D1 the gap goes to the figure only). In Organized the same thing comes from `excel_organized._separate_touching` (T14 N1 / T20 Phase 3).
- **Why only some amounts are flush.** The gutter decides per CELL: a figure is inset only when a left-aligned cell stands right beside it. In the checks and daily-balance tables (As Printed rows 100-119) the amounts in C and F are inset (a `Number`/`Date` column follows), and the amounts in I (the last column) are flush. In the summary, E127/E129/E130 are inset and E128 `0` is flush (F128 is empty). So the printed column loses its one right edge.
- **Why the earlier alignment fix did not reach them.** `excel_align.normalise` (T20 Phase 3) only rebases the indents of TEXT cells (`_indents`). Figures are only checked for `horizontal`. The T20 checker I12 also judged each figure alone ("right-aligned is right"), so a ragged column had 0 breaches.

What changed:
1. **Checker refinement: new invariant I30 FIGURE EDGE** (`fidelity_invariants.ragged_figures`). Property: the figures of one block-column (a run of occupied rows) share one right edge. Some inset while the least inset one is flush is a breach. A column printed wholly inset is not judged. It is kept apart from I12 so the T20 I12 = 0 gate stands. Counts on the fidelity-ratchet subset (switch OFF = today, recorded in `tests/fixtures/fidelity_ratchet.json`): Organized 0/4/0/2, As Printed 1/1/4/3 (bank-statement-sample / SampleBill / feb2225 / cfpb H25B), so **I30 total 15 today, where I12 showed 0**. The full DEV I30 listing is owed (fidelity_check over d1c_dev/p8_dev).
2. `backend/engine/as_printed.py` **`FIGURE_EDGE_INSET = False`** and `excel_as_printed._edge_insets`. With the switch ON, the gutter does nothing. Instead a right-aligned cell's inset = the gap between its printed right end and the furthest right end of the right-aligned cells of its block-column on its page, in whole characters (half the printed size). Under 1 character the inset is 0; over INDENT_MAX_CHARS it is a different position, not an inset.
3. `tests/test_t22_d4_figure_inset.py` (5 tests, synthetic geometry, neutral text): figures on one printed edge are all flush. The old rule gives `[1, 0, 1, 0]` (a ragged column), which is the fault, so the first test FAILS on the old writer. The other tests: a printed gap of 3 characters is kept and one of 0.6 is not; each block has its own edge; the checker I30 sees a ragged column.

Gates:
1. Unit: d4 5 + d1 8 + fidelity_invariants (ratchet incl. I30) + twin parity + layout lint + engine_generality = **105 passed**. `no_probe_names`: clean.
2. D-step digital changes, switch ON (`docs/t22_check/d4_dev`, 153 built, 0 failed; diff `docs/t22_check/d4_insetdiff.txt`, tool `local_docs/t22_parity/insetdiff.py`): **0 value changes**, 73 workbooks changed. Removed insets: 400 figures 1->0 plus 122 other right-aligned cells 1->0 (the target: the Carson C/F/E amounts go flush). **Added insets: about 350 (0->1 ... 0->11), judged a TRUE fault of the rule.** One grid column can hold right-aligned items from different printed positions, and the furthest right end in the block-column is then not the figure's own edge. Examples: cfpb H25E J59-J88 (fees) 0->7, CHQ-001847..50 D3 (a date) 0->5..10, bancofcal B44/C44 `-` dashes 0->2 (excel_align right-aligns a dash among figures; the page centres it), acu_how_to_read O31/O37 0->3. The fidelity subset agrees: feb2225 As Printed I30 4 -> 8 with ON. **So the switch stays OFF.**
3. Parity: the switch is OFF, so totals are unchanged (Organized 2,515, As Printed 2,539). `test_twin_parity` passes.
4. Checker: I30 is new (above). No other invariant changes with the switch OFF.
Generality: (a) yes; (b) pass; (c) detector = I30 plus the DEV inset diff. Besides carson, the gutter's ragged columns sit in feb2225, SampleBill, cfpb H25B and bank-statement-sample (ratchet subset) and in the 73 workbooks of d4_insetdiff; (d) no new constant (INDENT_MAX_CHARS and the half-size character are existing ones).

Design for run 2 (stated as properties):
- **As Printed:** the writer adds NO inset to a right-aligned cell (the figure touches its cell's right edge). An inset comes only from the layout's own `indent` (printed steps). The predicted change is exactly the 1->0 lines of d4_insetdiff and none of its additions. The risk to check is T12 A7 (`75.00 07/22/2026` touching). With D1 the date is already flush left, so the two cells meet at the gridline (shown in both downloads) with only Excel's own padding. Judge 5 such rows by eye before flipping. If they read as one, the alternative is the same rule per block-column (the whole column inset by 1 when any figure of it meets a left-aligned neighbour, so it is consistent, never ragged).
- **Organized:** `_separate_touching` decides per cell in the same way (Carson Organized B126/B127 `926.18` inset 1, others flush). Apply the same block-column decision there. I30 on the ratchet subset (Organized 6 today) is the gate.
- Then flip, re-measure I30 on DEV (target 0 on both downloads), and record the lower ratchet.

PROMPT FAULT: none new.

NEXT RUN: D4 run 2 of 2 (above). Then D5.

Deletable (listed, not deleted): docs/t22_check/d4_dev (the rejected ON build, kept as evidence for run 2's diff; delete after run 2); earlier lists stand (d1_dev, d1b_dev, d2_dev).

EYEBALL:
- Every download today is identical to run 18 (the switch is OFF).
- carson_bank_6pg As Printed (any build of this commit, or `docs/t22_check/d1c_dev/carson_bank_6pg_f1aa9c97.as_printed.xlsx`) rows 113-119: the amounts in C and F stand one character in from the right edge, and the amounts in I touch it. Same table, three treatments: this is the fault D4 fixes in run 2.
- Same workbook, E127 `926.18` / E129 `13.17` / E130 `913.01` are inset, and E128 `0` is flush (nothing in F128).
- `docs/t22_check/d4_dev/201403_cfpb_closing-disclosure_cover-H25E_6c05ffba.as_printed.xlsx` J59-J62 (switch ON): figures pushed 7 characters in. This is why the measured rule was rejected.
- `docs/t22_check/d4_dev/carson_bank_6pg_f1aa9c97.as_printed.xlsx` C113-C119 and F113-F119 (switch ON): flush right like I113, which is the target look for run 2.
- `pytest tests/test_t22_d4_figure_inset.py -q`: 5 passed.

## Run 20 - D4 CELL ALIGNMENT AND INSET - DONE (run 2 of 2); `FIGURE_GAP_PER_COLUMN` ON

No model call, nothing pushed. Held-out not opened. About 110 minutes, over the 60-minute budget: one full DEV build of both downloads (1,067 s), one As Printed rebuild after a TRUE fault was found (483 s), and the full DEV checker. Findings file re-read: unchanged since 12 Dec.

Design choice (see PROMPT FAULT): run 19's first design ("the writer adds no inset; the figure touches its cell's edge") was built and then dropped before any build. It breaks the T14 N1 rule (`tests/test_t14_n1_touching.py::test_number_then_text`): a figure followed by a left-aligned item reads as one (`180$5,760`). Run 19's alternative was shipped instead: **the separation gap is one decision per BLOCK-COLUMN**. Property: when any right-aligned cell of a block-column (a run of occupied rows, one grid column; As Printed: one page as well) has a left-aligned neighbour, EVERY right-aligned cell of that block-column gets the one-character gap. Otherwise none does. So a printed column of figures keeps one right edge, and no figure touches the item after it. No new constant (the one-character gap of T12 A7 / T14 N1).

What changed:
- `backend/engine/as_printed.py`: **`FIGURE_GAP_PER_COLUMN = True`** (the comment says why). `FIGURE_EDGE_INSET` (rejected in run 19) still wins when set.
- `backend/app/services/excel_as_printed.py`: with the switch ON, `_gutters` does nothing. The new `column_gaps(ws, sh)` runs AFTER `excel_align.normalise` and judges the alignment the sheet finally SHOWS (`_column_gaps(starts, shown)`). Reason: the first build ran the rule before normalise. Then 55 cells that the layout lays out right but the sheet writes LEFT (text: `15 State`, `PA`, numbered lines `04`, identifiers) got indent 1, which is a false indent level. That was a TRUE fault, the D1 lesson again. After the fix: 0 such cells.
- `backend/app/services/excel_organized.py` `_separate_touching`: the same block-column decision. It already ran after normalise.
- Tests: `tests/test_t22_d4_figure_inset.py` +7 (12 total, synthetic, neutral text). `test_the_gap_is_one_decision_per_block_column` gives [1,1,1,1]; the old rule gave [1,0,1,0], so this test FAILS on the old code. Also: `test_a_column_with_no_neighbour_stays_flush`, `test_each_block_and_page_decides_alone`, `test_text_the_sheet_writes_left_gets_no_gap`, `test_organized_gap_is_one_decision_per_block_column` (with `test_organized_old_rule_was_ragged` as the old-code proof) and `test_the_per_column_gap_ships_on`. `tests/test_t22_d1_indent_block.py`: the old-writer helper pins the switch OFF and calls the new pass in the writer's order. `tests/fixtures/fidelity_ratchet.json`: I30 lowered (below).

Gates:
1. Unit: d4 12 + d1 + t14_n1 + t20_p3_align + t12_as_printed + fidelity_invariants (ratchet) + twin parity + layout lint + engine_generality = **133 passed**. `no_probe_names`: clean.
2. D-step digital changes (`docs/t22_check/d4b_dev`, 306 built, 0 failed).
   - As Printed vs `d1c_dev` (`docs/t22_check/d4b_ap_insetdiff.txt`): **0 value changes**, 62 workbooks changed. Figures 0->1: 415 (the gap now reaches every figure of a block-column that has one). Left cells 1->0: 116. These are cells shown left that the old per-cell gutter had given a false 1, for example cfpb H25B/H25E A101-A103 `01`-`03` (while `04`-`07` beside them had 0), bank-statement-sample A26-A33, mobile_vendor_list B101-B141 ids, carson A185 `1.`. Now they are flush, which is what the property asks. One figure 1->0: flowparse_po.scan B8 `871.36`, not judged against the page. 0 cells shown left gain an indent. Width changes on 10 sheets (one character for the gap).
   - Organized vs `p8_dev` (`docs/t22_check/d4b_org_insetdiff.txt`): **0 value changes**, 33 workbooks, 260 figures 0->1, 4 other right-aligned cells 0->1, 0 cells shown left changed.
   - Rule A: only `structure_result` / `_image_as_pdf` are imported from excel_organized outside the two downloads, and neither reaches the changed passes. The template download and Download Excel are not touched, so golden_diff is not needed.
3. Parity: `test_twin_parity` passes, including `test_ratchet_is_current`. Indent is not an I29 class. Totals unchanged: Organized 2,515, As Printed 2,539.
4. Checker (`docs/t22_check/d4b_dev_chk.json/.out` vs `d1c_dev_chk.json`): every invariant is identical except two.
   - **I30 (new in run 19):** on the ratchet subset it falls **15 -> 1** (Org 6->0, AP 9->1: bank-statement-sample AP 1->0, SampleBill Org 4->0, feb2225 AP 4->0, cfpb H25B 2/3->0/0; SampleBill AP 1 remains). On the full DEV: **AP 1, Org 0**. The one left is mammoth_2pg AP col 4 rows 3-43 `[0, 1]` (not traced).
   - **Organized I13 0 -> 1** (fidelity_brokerage col H rows 142-144, `base indent 1`), judged a **CHECKER error**. The cells are right-aligned dashes `-`. Before: 1/0/1, a ragged column. Now: 1/1/1. I13 measures LEFT indent levels, but it reads a right-aligned cell's gap (an indent from the RIGHT edge) as a base level. Refinement owed: I13 should skip right-aligned cells.
Generality: (a) yes; (b) pass; (c) detector = I30 plus the DEV inset diffs. Besides carson, the fix acts on feb2225, cfpb H25B/H25E, bank-statement-sample, pitt, isu_paycheck, ou_check_stub (+ scan), mobile_vendor_list and fidelity_brokerage (62 + 33 workbooks); (d) no new constant, so the sensitivity check does not apply.

OPEN (owner to judge): in one Organized row the figures of neighbouring columns can now differ (fidelity_brokerage row 140: C/E/G flush, D/F/H inset), because each column decides alone. Each column now has one edge, which is what D4 asks for, but a row reads less even. If the owner wants one decision per table, that is a further rule.

PROMPT FAULT: D4 says "a right-aligned figure touches the right edge of its cell as printed". T14 N1 (owner-accepted) says a figure must not touch the left-aligned item after it. Both cannot hold where the two cells meet with only the gridline between them. Resolved as above: the gap stays, decided per block-column, so a column has one edge. NEEDS OWNER only if fully flush figures are wanted despite N1.

NEXT RUN: D5 (COLOUR OF A FIGURE). Owed small items: the I13 refinement above (skip right-aligned cells; unit test), trace mammoth AP col 4 (I30 1), judge flowparse_po.scan B8.

Deletable (listed, not deleted): docs/t22_check/d4_dev (run 19's rejected ON build), d1_dev, d1b_dev, d2_dev.

EYEBALL:
- carson_bank_6pg As Printed (`docs/t22_check/d4b_dev/carson_bank_6pg_f1aa9c97.as_printed.xlsx`): E127 `926.18`, E128 `0`, E129 `13.17`, E130 `913.01` all stand one character in from the right edge (before: E128 flush, the rest inset). C and F of the checks/balance table are all inset alike, and column I (no item after it) is all flush.
- cfpb H25B As Printed A101-A108 (`01`-`08`): all touch the left edge (before: `01`-`03` indented by 1, `04`-`07` not).
- feb2225 and bank-statement-sample As Printed: every figure column has one right edge (I30 0, was 4 / 1).
- SampleBill Organized: the figure columns that I30 flagged 4 times now have one right edge.
- fidelity_brokerage Organized H142-H144 (`-`): all three inset alike (the I13 checker breach, judged a checker error).
- pitt_sample_w2 As Printed A36 `15 State`, A37 `PA`: no indent (the TRUE fault of the first build is gone).

## Run 21 - D5 COLOUR OF A FIGURE - DONE (run 1 of 2); no switch (both rules are plain fixes, ON)

No model call, nothing pushed. Held-out not opened. Findings file re-read: unchanged. D4 was DONE in run 20, so D5 is the first step not DONE or CAPPED.

Detector first (`local_docs/t22_parity/d5_detect.py`, a property, no names): a printed figure whose every printing has ONE non-black colour, matched to a workbook cell holding that figure, whose font is not that colour. On the run-20 DEV build (`d4b_dev`): As Printed **31 cells in 18 documents**, Organized **14 cells in 2 documents**.

Two causes, both traced:
1. **As Printed, figures on a filled row (28 of 31).** The layout writes the glyphs' colour (`text_colour`), then `excel_fit.fix_contrast` (WCAG 4.5) recolours any font under 4.5:1 on its fill to black or white. A red figure on a light grey band is about 3.6:1, a green one on beige about 3.1:1, so the page's own colour pair was "repaired" to black. That rule exists for colours the WRITER chose; the page shows this pair. Evidence: bancofcal_xyz C35 `-296438` (printed red, grey band), and the same pattern in STMT-2024-01..05 (green totals on beige bands), RCP-2024-0031/0047A/0058/0062/0081 (20 pt green total), PAYSLIP-EMP-0007/0012/0021/0034/0045 (green net pay), SampleBill N14/N88 (orange on blue).
2. **Organized, a form figure (14 of 14).** The cell joins the form's printed `$` (black) with the figure entered in navy; `text_colour` saw two colours and returned none (black). Evidence: irs6744_1099NEC_1099K_garcia, irs6744_1099R_ssa1099.

What changed (shared code; both downloads, digital and scan alike; no OCR condition):
- `backend/engine/as_printed.py`: `text_colour` decides by the words that carry a letter or digit; a word of marks only (`$`, `*`, a bullet) does not split the colour (a cell of marks only is judged by its marks). The layout marks a cell `colour_on_fill_printed` when its glyph colour is kept on the page's own fill (a dark fill still turns the font white, unchanged).
- `backend/app/services/excel_fit.py`: `fix_contrast(ws, printed=())` / `finish(ws, printed_colours=())` skip the given coordinates. Default unchanged for every other caller.
- `backend/app/services/excel_as_printed.py`: collects those coordinates and passes them to `finish`.
- Checker: new invariant **I31 FIGURE COLOUR** (`fidelity_invariants.printed_figure_colours` / `figure_colour_breach`): a figure every printing of which is in one colour carries that colour on its font, filled rows included (I6 judged only text cells, and only bold/size, so it never saw this). Text-layer words only (OCR has no colour).
- `tests/test_t22_d5_figure_colour.py` (7 tests, synthetic, neutral text). `test_a_printed_colour_on_a_printed_fill_is_kept` and `test_fix_contrast_keeps_the_given_coordinates` FAIL on the old code (black / no `printed` argument); `test_a_mark_in_another_colour_does_not_split_a_figures_colour` FAILS on the old `text_colour` (None). Also: a writer-chosen colour on a fill is still repaired; two real colours stay mixed; I31 sees a lost colour and judges nothing printed in black or in two colours.
- First build note: the first build (`d5b_dev`) changed no As Printed cell. The download runs `fix_contrast` a SECOND time over every sheet after the review marks (`excel_organized.py` end of `structure_result`). Fixed: the As Printed writer stores the printed pairs on the sheet (`ws._printed_colours`, {cell: page fill}), and `fix_contrast` uses them when it is given nothing. A pair is kept only while the cell still has the page's fill; a review fill is the writer's, so it is still repaired (test `test_the_workbook_wide_contrast_pass_keeps_it_too`). The Organized half of `d5b_dev` is valid; its As Printed half is stale.

Gates:
1. Unit: d5 8 + t7b_excel_fit + d4 + t12_as_printed + fidelity_invariants (ratchet incl. I31) + twin parity + layout lint + engine_generality = **124 passed** (an earlier run with d1/t14_n1/t20_p3_align: 131 passed). `no_probe_names`: clean.
2. D-step digital changes. Organized `d5b_dev` vs `d4b_dev`: **0 value changes**, 17 cells in 2 workbooks, all font colour 000000 -> 000080 (navy form figures). As Printed `d5c_dev` vs `d4b_dev` (`docs/t22_check/d5_ap_colourdiff.txt`): **0 value changes**, 166 cells in 41 workbooks, all font colour, nothing else (no fill, alignment, format, merge or width change). Classes: 133 grey captions `878780` on beige/green bands (cheque `Non-Negotiable Copy`, EXP/FNBNY/FORM-1099-NEC/1120/941/CT3 labels, payslip/receipt/statement captions: printed grey, were black); 29 green `1C9E75` (statement/receipt/payslip totals, BS `SHAREHOLDERS' EQUITY` band); 2 orange `FF6900` (SampleBill); 1 red `FF0000` (bancofcal C35, the evidence); 1 red `E31A36` (boa_how_to_read C30 message zone). Each is the glyphs' own colour on the page's own fill.
   - Rule A: Download Excel and the template download use only `excel_fit.width_every_column` (unchanged) and never reach `text_colour`, `fix_contrast` or the As Printed writer. Golden diff not needed.
3. Parity: colour is not an I29 class; `test_twin_parity` passes including `test_ratchet_is_current`. Totals unchanged: Organized 2,515, As Printed 2,539.
4. Checker: only font colours changed, and no invariant except the new I31 reads a font colour, so I1-I30 are unchanged by construction (the full DEV checker was not re-run). I31 via the detector (same property): **As Printed 31 -> 3, Organized 14 -> 0**. Ratchet subset: I31 0 on all four documents.
Generality: (a) yes, 3 tests fail on old code; (b) pass; (c) detector = `d5_detect.py` / I31. Besides bancofcal the fix acts on 40 other As Printed workbooks and 2 Organized ones (lists above); (d) no new threshold. `ink_hex` reuses `text_colour`'s existing black/white/grey cut-offs, so no sensitivity check applies.

OPEN (not judged): fidelity_brokerage As Printed N12/T15/N62. The glyphs are slate CMYK (0.556,0.443,0.429,0.339), flagged `on_dark_fill`, and the writer turns them white on the dark band (the `dark()` rule, unchanged). Whether the page shows them white (a knockout) or slate needs a look at the page. These are the 3 remaining I31 breaches.
OPEN (owner): grey captions on light bands keep their printed grey (contrast about 3.3:1, under WCAG 4.5). This follows "every printed glyph colour is kept". If the owner prefers readability over fidelity there, that is a different rule.

PROMPT FAULT: none.

NEXT RUN: D6 (REVIEW MARKS AND LEGEND HONESTY). Owed small items carried: the I13 refinement (skip right-aligned cells), trace mammoth AP col 4 (I30 1), judge flowparse_po.scan B8, judge the fidelity dark-band figures above.

Deletable (listed, not deleted): docs/t22_check/d5_dev (the stopped build), d5b_dev's *.as_printed.xlsx (stale), d4_dev, d1_dev, d1b_dev, d2_dev.

EYEBALL:
- bancofcal_xyz As Printed (`docs/t22_check/d5c_dev/bancofcal_xyz_f2f197ef.as_printed.xlsx`) C35 `-296438`: red on the grey band, as printed (was black).
- STMT-2024-03 As Printed C12 `67,890.32` and F34/F38: green on the beige band, like the page.
- RCP-2024-0058 As Printed C17 `22,934.50` (the large total): green on its pale green band.
- PAYSLIP-EMP-0021-APR2024 As Printed C17 net pay `5,107.37`: green.
- irs6744_1099NEC_1099K_garcia Organized (`docs/t22_check/d5b_dev/...regular.xlsx`) F6 `$1,000`, D21 `$8,525.00`: navy, as entered on the form (was black).
- CHQ-001849 As Printed C11 `Non-Negotiable Copy`: grey, as printed.

## Run 22 - D6 REVIEW MARKS AND LEGEND HONESTY - PARTIAL (run 1 of 2); three properties fixed, no switch (plain fixes, ON)

No model call, nothing pushed. Held-out not opened. About 60 minutes. Findings file re-read: unchanged since 12 Dec. D5 was DONE in run 21, so D6 is the first step not DONE or CAPPED.

Trace (where each mark and Legend claim of a layout download is made):
- Per-cell marks: `excel_organized.mark_review_cells` projects the EXTRACTION's review state (`review.export_values` -> `review.export_mark`) onto the layout cells, for both Organized and As Printed (`_write_as_printed_doc` calls it too). Low = red fill `FFFFC7CE`, set when `status == "low"` (a failed check, e.g. `row_sum_mismatch` from the slot extractor's validators).
- "May contain more than one document" on many cells: `possible_multiple_documents` is in `review.DOCUMENT_REASONS`; `export_mark` returns `("Needs review", None, "NOTE — ...")` for a document-only value, and `mark_review_cells` put that note as a COMMENT on every value cell (62 cells on job 285).
- "N more values ... no cell of this sheet shows them": a value whose only matching cell was a heading cell (`role == "header"` was excluded) or was already used by an equal value was put in `unplaced` without looking again.
- DRAFT banner and `Extracted by: <model>`: `excel_cells._add_review_legend`, written for every download, layout or not.

What changed (shared export code; no OCR condition; digital and scan alike):
- `backend/app/services/excel_organized.py` `mark_review_cells`: (1) a value whose only doubt is about the whole document is said ONCE per sheet in the Layout check (`The whole document: <reason>`), not as a note on each cell; it is counted in `agreed`, so the Legend's count check still holds. (2) Before a value is called "in no cell", the sheet's own cells are searched again, heading cells and cells already used by an equal value included; a cell found is marked.
- `backend/app/services/excel_cells.py` `_add_review_legend`: when the workbook is a layout download (`wb._organized_marks` set), no DRAFT banner and no `Extracted by:` line. The open completeness reasons are still counted in the headline. Download Excel and the template download (no `_organized_marks`) are unchanged: Rule A holds by construction.
- `tests/test_t22_d6_review_marks.py` (6 tests, synthetic values, neutral text). Old-code proof (`local_docs/t22_parity/d6_oldcode.py` loads HEAD's two functions): **4 fail on the old code** (one-line document note, heading-cell value, equal value twice, no DRAFT/model in a layout download); the 2 guards (a value truly in no cell is still named; Download Excel keeps DRAFT and the model) pass on both.

Gates:
1. Unit: d6 6 + t6_stage_c + t18_third_reader + overnight_m2 + run_d/run_n adversarial review + every_export_marks + safety_properties + engine_generality + layout lint = **204 passed**. Second batch: multi_cheque + multidoc_split + ocr_page_origin + acceptance completeness_review_edits + twin_parity = **137 passed**. `no_probe_names`: clean.
2. Digital unchanged: the DEV builds (`tools/t20_dev_build.py`) are geometry only (`structure_result` with no extraction, `ed=None`), and `mark_review_cells` returns before any changed line when there is no extraction; the Legend changes only lines that depend on stored extraction (`attention_open`, `model_used`). So every DEV Organized/As Printed sheet is cell-identical by construction; no rebuild was run. Golden diff not needed (Download Excel and the template download do not reach the changed lines).
3. Parity: marks and the Legend are not I29 classes; the frozen twin readings carry no extraction. Totals unchanged: Organized 2,515, As Printed 2,539.
4. Checker: no invariant reads review fills, comments or the Legend, so I1-I31 are unchanged by construction.
Generality: (a) yes, 4 tests fail on old code; (b) pass; (c) the detector needs extraction results (marks exist only with `ed`), which the DEV geometry builds do not carry: OWED for run 2 (below); (d) no new constant or threshold.

PROMPT FAULT: D6 asks to "count, on the DEV documents, marks on cells that are right", but the DEV build tool lays out with no extraction, so a DEV build has no review marks at all. Corrected gate for run 2: build the DEV documents WITH their replayed extraction (the replay cache's stored results, no live call) and count marks on cells whose text is on the page and whose table sums hold.

NOT DONE (run 2 of 2): (a) the sum check that judges figures of two tables (`row_sum_mismatch` between one table's rows and another statement's total): property "a sum check judges only figures of one table on one page", in the validator, so the Low mark is not raised; (b) a cell whose text is on the page and whose table sums hold gets no Low mark (the extraction's `low` from a check the layout disproves: extend the existing `FI.adds_up` exception from arithmetic reasons to grounding reasons when the cell's own words are on the page); (c) the extraction-backed DEV detector above, with the before/after count of marks on right cells (target 0).

NEXT RUN: D6 run 2 of 2: items (a)-(c). Owed small items carried: the I13 refinement (skip right-aligned cells), trace mammoth AP col 4 (I30 1), judge flowparse_po.scan B8, judge the fidelity dark-band figures.

EYEBALL (on a job with extraction, e.g. re-download job 285's As Printed and Organized after deploy; the DEV geometry files do not change):
- Legend sheet of the As Printed download: no `DRAFT — ...` first line and no `Extracted by:` line; the headline still says how many completeness reasons are open.
- Download Excel of the same job: the DRAFT line and `Extracted by:` are still there (unchanged).
- As Printed value cells of job 285: no `NOTE — May contain more than one document` comment on each cell; the Layout check has ONE line `The whole document: May contain more than one document ...`.
- Legend line "N more values of Download Excel need review there; no cell of this sheet shows them": the figures that ARE on the sheet are now marked on their cell instead and no longer counted in N.

## Run 23 - D6 REVIEW MARKS AND LEGEND HONESTY - CAPPED (run 2 of 2); items (a) and (b) fixed (plain fixes, ON), detector target not at 0

No model call, nothing pushed. Held-out not opened. About 60 minutes. Findings file re-read: unchanged since 12 Dec.

What changed (shared code; no OCR condition; digital and scan alike):
- (a) `backend/engine/source_inventory.py` `row_sum_checks`: a sum check judges only the figures of ONE table on ONE page. When every row of a column was read from one known page, total lines on OTHER pages are not candidates (they belong to another table or statement); a page that prints no total of its own has nothing to disagree with. Rows over several pages keep the page-by-page check (Run D/E); rows with no known page keep the old check. Cost, stated: a one-page table whose only total is printed on another page (a summary page) is no longer checked. That is a lost check, not a wrong flag.
- (b) `backend/app/services/excel_organized.py` `mark_review_cells` + `_page_settles`: a Low/Needs-review mark is not put on a cell when every doubt about the value is "not found on the page as quoted" (`grounding_failed`), optionally with an arithmetic reason, and the layout cell is made of the page's own TEXT-LAYER words and holds the value. An arithmetic reason also needs `FI.adds_up`, the existing T20 P7 exception. OCR words never settle it, because a reading is not the page. The value is counted in `agreed`, so the Legend's count check holds, and the Layout check says it ONCE per sheet ("N value(s) the extraction could not find as quoted are printed in their own cells ..."), so nothing is silent. Download Excel and the template download do not call `mark_review_cells`, so Rule A holds by construction.
- Tests: `tests/test_t22_d6_sum_one_page.py` (3) and 3 new tests in `tests/test_t22_d6_review_marks.py` (9 total), all on synthetic pages with neutral text. Old-code proof: `local_docs/t22_parity/d6_oldsum.py` shows **`test_a_total_on_another_page_is_not_this_tables_total` FAILS on HEAD** (the 2 guards pass on both). `local_docs/t22_parity/d6_oldcode.py` shows **`test_a_value_printed_in_its_own_cell_is_not_marked_low` FAILS on HEAD** (8 others pass on both).

Gates:
1. Unit: row-sum family (run_b/run_d row sums, t14_f5, t9_stage5, t8_layout_rules, batch2, run_b/run_d adversarial review, t17_unseen, t18_no_template, acceptance input_lanes) = **265 passed**. Export family (engine_generality, every_export_marks, layout lint, overnight_m2, run_n adversarial, safety_properties, t18_third_reader, t6_stage_c, twin_parity, both d6 files) = **221 passed**. `no_probe_names`: clean.
2. Digital unchanged: the DEV geometry builds carry no extraction (`ed=None`). `mark_review_cells` returns before the changed lines, and `row_sum_checks` is not run. So every DEV Organized/As Printed sheet is cell-identical by construction. Golden diff: the template download and Download Excel do not import the changed lines of `excel_organized`. `source_inventory` changes only completeness reasons and flags, not cell values.
3. Parity: marks and reasons are not I29 classes; the frozen twin readings carry no extraction; `test_twin_parity` passes (incl. `test_ratchet_is_current`). Totals unchanged: Organized 2,515, As Printed 2,539.
4. Checker: no invariant reads review fills or reasons, so I1-I31 are unchanged by construction.
Generality: (a) yes, 2 tests fail on old code; (b) pass; (c) detector below; (d) no new constant or threshold.

Detector (c), the corrected gate from run 22's PROMPT FAULT: `local_docs/t22_parity/d6_detect.py`. It takes the 10 gold documents, runs their REPLAYED extraction (no live call), builds Organized and As Printed with that extraction, and counts Low-marked cells whose text is printed on the page. Results (`d6_detect_new.json` / `d6_detect_old.json`): **old = new**, Organized 3 Low marks, 2 of them on page text; As Printed the same.
- The 2 are INV-2024-0031 A8 and INV-2024-0047 A8 (`<name> — <email>`), reason `content_check_failed` ("more than one piece of information"). That doubt is about the TEMPLATE slot (a contact slot got name and email). In a geometry-only download the cell is the printed line, so the mark is on a cell that is right as printed. Not fixed here. A possible property: "in a layout download, a doubt about what a template slot should hold is not a doubt about the printed line". This is OPEN; it needs a look at which other reasons are slot-only.
- BS-2024-Q1 has 1 Low mark not on page text, a TRUE doubt candidate (not judged).
- The evidence patterns (several statements in one file; a grounding failure on a value printed in its cell) do not occur in the 10 gold documents, so the detector cannot show (a)/(b) acting on real documents. Those need job 285 (the owner's data) or a multi-statement DEV document with replayed extraction, and no such replay exists in this worktree. NEEDS OWNER: re-download job 285 after deploy.
Target "marks on right cells = 0": 2 on the gold set (content_check), so not met. D6 is CAPPED at run 2 of 2.

Owed: the harness replay runs (`tests.harness.runner --mode replay` and `--no-template`) were not run this run. `source_inventory` changes completeness reasons, so both must run before this reaches main. The detector's replay of the 10 gold documents completed with no miss.

PROMPT FAULT: none new.

NEXT RUN: step 6 (FURNITURE AND REPEAT TOLERANCE + `picture_areas` on scans). First 10 minutes: the two harness replay runs owed above. Owed small items still carried: the I13 refinement (skip right-aligned cells), trace mammoth AP col 4 (I30 1), judge flowparse_po.scan B8, judge the fidelity dark-band figures, and the `content_check_failed` layout-download property above.

EYEBALL (needs a job with extraction; the DEV geometry files do not change):
- Job 285 (bancofcal_xyz), As Printed, after deploy: the rows of one statement no longer carry a Low mark from another statement's total. The Legend/attention list has no `row_sum_mismatch` that compares one statement's rows with a total printed on another page.
- Job 285 / Carson, As Printed and Organized: a deposit, check or charge cell whose figure is printed on the page (text layer) has no red Low fill. The Layout check has one line "N value(s) the extraction could not find as quoted are printed in their own cells ...".
- Download Excel of the same jobs: the marks are unchanged there (the extraction's own review state).
- INV-2024-0031 Organized A8 (`Mr. Robert Chen — ...`): still red (`content_check_failed`). This is the open item, and the owner may judge whether a layout download should mark it.

## Run 24 - Step 6 FURNITURE AND REPEAT TOLERANCE - PARTIAL (run 1 of 2); one tolerance per page stated by the reader, furniture text read past gaps and stops (plain fixes, ON)

No model call, nothing pushed. Held-out not opened. About 75 minutes. Findings file re-read: unchanged. D6 was CAPPED in run 23, so step 6 is the first step not DONE or CAPPED.

Owed from run 23, done first: harness replay (`docs/t22_check/r24_harness_replay.log`, `r24_harness_notemplate.log`; 0 cache misses). Templated **98.7%**, structure 100%, defect 0.0%: unchanged. No-template **97.5%** (CLAUDE.md's headline says 98.2%, measured 26 Nov). Run 23 is NOT the cause: the same run with HEAD~1's `source_inventory.py` also gives 97.5% (`r24_harness_notemplate_pre23.log`). The drop is older than run 23 and not traced here: OPEN (owner: which T-run moved it; `tests/reports/latest-notemplate.md` holds the per-document list).

Trace (S3, carson twins, `local_docs/t22_parity/s6_furn.py` on the frozen readings): the digital twin leaves out all six `Page n of 6` and keeps the `<name> Account Number` header once. Both scan members kept them all. Cause: `_repeated_furniture` walks the repeated lines down from the top of the page and STOPS at the first line that does not repeat on 3 pages. On a scan the first lines are the logo and badge words. One of them is read `EST. 1886` on some pages and `EST.1886` on others. That is a reading difference, but it broke the run, so nothing below it (the page counter, the running header) was checked. Second: the 1.5% drift was an `if p.get("ocr")` branch in layout (a lint site).

What changed (shared code; no OCR condition in layout):
- `backend/engine/perception.py`: the READER states each image page's placement freedom, `entry["jitter"] = page_jitter(entry)` = {pos: `PLACEMENT_JITTER` (0.015, moved unchanged from `SCAN_DRIFT`) x page height, size: `SIZE_JITTER` 0.25}. A text-layer page states nothing (exact).
- `backend/engine/structure_engine.py`: `_repeated_furniture` and `_counter_repeats` read `_jitter(page)` for every page (none = the strict 2 pt / 0.5 pt rule as before). The `p.get("ocr")` branch is gone, and `SCAN_DRIFT` is removed. `_same_furniture_text`: two lines with the same letters and digits are the same print, however the gaps and stops between them were read (`_squash`); the page-counter rule (one digit token differs) is unchanged.
- `tests/harness/twin_frozen.py`: `jitter` is a reader-boundary key built live (like `rules`/`strokes`), so the replay keeps it.
- Tests: `tests/test_t22_s6_furniture_jitter.py` (5, synthetic pages, neutral text). Old-code proof (`local_docs/t22_parity/s6_oldtest.py`, HEAD's structure_engine): **3 FAIL on old code** (header read with other stops; letters read apart; the reader-stated jitter); the 2 guards (other letters are other print; no jitter = exact) pass on both. `test_t21_p4_scan_furniture.py`: its synthetic scan pages now carry the reader's jitter (they modelled reader output with `ocr` only).

Gates:
1. Unit: s6 + t21_p4 + t5 + t15_l5 furniture + layout lint + engine_generality + twin_parity + s5 strokes + s3 level boxes = **96 passed**. `no_probe_names`: clean.
2. Digital unchanged: by construction for the jitter (a text-layer page has none; the tolerance is the old 2 pt / 0.5 pt). NOT by construction for `_squash`: two digital lines at the same place on 3+ pages that differ only in spaces or punctuation now match. The DEV digital Organized/As Printed rebuild + `t21_dir_cmp` vs dev132/dev121m did NOT fit in this run: **OWED, first thing in run 25**. If any digital cell moves, `_squash` is limited or removed (the jitter half stays). Golden diff: the template download and Download Excel do not import `page_furniture`; not run.
3. Parity (frozen twins, `docs/t22_check/s6_frozen.md`). Organized structure **2,515 -> 2,435**; As Printed **2,539 -> 2,434**. Only four rows moved, all down: photo_carson Org 529 -> 482, AP 596 -> 532; scan_carson Org 450 -> 417, AP 548 -> 507. No pair rose. Same columns 14/14, same rows 7/7, 0-structure pairs 3/1 (unchanged). Twin ratchet re-written. Lint ratchet: 30 -> **29** (`_repeated_furniture` site gone).
4. Checker: OWED with gate 2 (the same rebuild).
Generality: (a) yes, 3 fail on old code; (b) pass; (c) detector over all DEV documents (lines repeated on 3+ pages whose texts differ only in gaps/stops) OWED with gate 2; on the 26 twin pairs it fires on the two carson scans only; (d) no new number (0.015 and 0.25 moved unchanged); the 20% sensitivity check (0.012 / 0.018) is OWED.

S3 status: S3b (`Page n of 6`) is FIXED on every carson scan page (frozen twins; as on the digital). The `<name> Account Number` running header is now kept once, as on the digital. NOT fixed, S3a: the logo/badge words (`CARSON BANK`, `EST. 1886`, `(316)... FDIC`) on page 1, and on page 2 as the first print of the repeated header. The digital path never reads them because the logo is a picture. This needs `picture_areas` from the reader (run 25).

PROMPT FAULT: none new.

NEXT RUN (step 6, run 2 of 2): (1) gate 2 + 4 + detector (c): DEV digital rebuild of the multi-page documents vs dev132/dev121m, checker; the 0.012/0.018 sensitivity on the frozen twins. (2) `picture_areas` on scans: dense non-text ink (logo, badge) from the reader; words inside get the same treatment as text in a picture on a digital page. (3) long_scan style page-header rows: not measurable without the held-out set, so check on any DEV multi-page scan only. Carried: the no-template 97.5% trace, the I13 refinement, mammoth AP col 4, flowparse_po.scan B8, the fidelity dark-band figures, the `content_check_failed` layout-download property.

EYEBALL (on a carson scan or photo after deploy; the digital twin is the reference):
- Carson photo, Organized and As Printed, pages 2-6: no `Page 2 of 6` ... `Page 6 of 6` cell. The Layout check lists them as page numbers.
- Carson photo, pages 3-5: no `JOHN TEST Account Number: 6547` row in the middle of the checks or transactions table. It is shown once, on page 2, as on the digital.
- Carson scan (flatbed), the same two checks.
- Still open (expected): `CARSON BANK` / `EST. 1886` / `FDIC` on page 1 and once on page 2.

## Run 25 - Step 6 FURNITURE AND REPEAT TOLERANCE - CAPPED (run 2 of 2); run 24's gates closed (all pass), `picture_areas` on scans NOT built (S3a OPEN for the reader)

No model call, nothing pushed. Held-out not opened. About 80 minutes (most of it the multi-page OCR builds). Findings file re-read: unchanged. No engine code changed this run: it closes run 24's owed gates and judges S3a.

Gates owed from run 24 (closed):
2. Digital unchanged. `_squash` can only act on a line repeated on 3+ pages, so the rebuild is every DEV document with 3 or more pages (`docs/t22_check/r25_multipage.json`, 19 documents, made by `local_docs/t22_parity/r25/multipage.py`): `tools/t20_dev_build.py --list ... --out docs/t22_check/s6f_dev`, 38 builds, 0 failed. Golden diff vs the run-21 baseline (Organized `d5b_dev` + As Printed `d5c_dev`; runs 22-23 change no geometry build) in `docs/t22_check/r25_golden_multipage.txt`: **34 of 38 workbooks cell-identical, including every digital one** (carson digital, boa_how_to_read, fidelity_brokerage, fiserv_merchant_5pg, fdic_checks, smartsheet_simple, bancofcal_xyz, tcnj_financials, mobile_vendor_list_8pg, gallatin_po_4pg, portland_po, stanford_receipts_5pg, pitt_sample_w2, the three cfpb forms, SampleBill). Only the 4 carson scan/photo workbooks differ: the target. (A full 153-document build was started first and stopped: about 3 hours at this machine's rate. The 135 documents of 1-2 pages cannot reach the changed lines: `_repeated_furniture`/`_counter_repeats` need 3 pages.)
4. Checker: the 34 unchanged workbooks cannot move an invariant. The 4 carson scan workbooks: fidelity_check NOT run (it re-reads the scans live, about 20 minutes): OWED, small.
Detector (c), the same build as a property detector (lines repeated on 3+ pages whose texts differ only in gaps or stops): on DEV it acts on the two carson scan members only. No third DEV document has the pattern, so the EYEBALL list cannot name 3 others (stated, not padded).
Live-build check (`local_docs/t22_parity/r25/pagecells.py`, data sheets only): `Page n of 6` cells photo Org 5 -> 0, AP 5 -> 0; scan Org 5 -> 0, AP 4 -> 0. Account-number header rows photo Org 6 -> 3, AP 7 -> 4; scan Org 6 -> 3, AP 7 -> 4 (the digital twin: Org 3, AP 5). Logo `EST`/`1886` cells 5 -> 2 on all four (pages 1 and 2, S3a below).
Sensitivity (d): frozen twins with `perception.PLACEMENT_JITTER` 0.012 and 0.018 (`local_docs/t22_parity/r25/frozen_num.py`, `docs/t22_check/r25_jit012.md` / `r25_jit018.md`): **both tables byte-identical to run 24's 0.015 table** (`s6_frozen.md`). Totals: Organized 2,435, As Printed 2,434.

Twin totals: unchanged this run (no code change). Before step 6: Organized 2,515 / As Printed 2,539. Now: 2,435 / 2,434.

S3a judged (logo and badge words on carson scan pages 1 and 2), `picture_areas` NOT built:
- On the digital member the logotype `CARSON BANK` / `EST. 1886` is drawn as glyph OUTLINES (vector curves, `pg.curves`, 0 text-layer words above y=100 except the contact block), and `MEMBER FDIC` / the equal-housing badge are two small images (30x18 and 28x29 pt, under `picture_text.WIDE/HIGH`, so never read). The digital path leaves them out because of how the file stores them, not because of anything printed.
- On the scan the reader sees letters: the logotype comes out as one OCR word per letter (`C`,`A`,`R`,`S`,`O`,`N`, 35 px boxes, conf 100), `EST.`/`1886`, and `MEMBER`/`FDIC`/`LENDER` beside a filled house icon. A rule "words inside a picture area are not read" needs the reader to find the area. Candidate properties, none yet measured: (1) a run of single-letter words with even letter gaps is ONE word (a reading fix; it gives `CARSON BANK` as one title cell, the S2/S5.1 class), (2) a picture area is ink the reader could not read as text (a filled shape such as the house icon), and words that touch it and print no content (`picture_text.content`) are left out as on a digital page. (2) catches the badge, not the logotype. For the logotype, no pixel property tells drawn-as-outlines from printed text, and a letter-spaced title on another document IS content.
- NEEDS OWNER: should a company's printed name in its letterhead be left out on BOTH members (as the digital does today, by accident of the file format), or kept on both (a reading fix plus a digital outline reader)? The prompt forbids a scan-only branch, so it is not decided here.

PROMPT FAULT: none new. (Gate 2 as written asks for a full DEV rebuild; for a rule that needs 3 pages the 3+-page DEV documents are the complete affected set, used instead and stated above.)

NEXT RUN: step 7 (PARAGRAPH FILTER BY GEOMETRY; ink-line glyphs on drawn rules and blank fill-in lines dropped in reading; S4 on carson pages 5-6). Owed small: fidelity_check on the 4 carson scan workbooks of `s6f_dev`. Carried: the no-template 97.5% trace, the I13 refinement (skip right-aligned cells), mammoth AP col 4, flowparse_po.scan B8, the fidelity dark-band figures, the `content_check_failed` layout-download property, the S3a owner question above.

Deletable (listed, not deleted): local_docs/t22_parity/r25/base (a copy of d5b/d5c), the stopped full-build files in docs/t22_check/s6f_dev not in r25_multipage.json.

EYEBALL (`docs/t22_check/s6f_dev`, built from this branch; the digital twin `carson_bank_6pg_f1aa9c97.*` is the reference):
- photo_carson_bank_6pg Organized and As Printed: no cell reading `Page 2 of 6` ... `Page 6 of 6` on any page.
- photo_carson_bank_6pg As Printed: the `JOHN TEST ... Account Number: 6547` row appears once (page 2), not in the middle of the pages 3-5 tables.
- scan_carson_bank_6pg Organized and As Printed: the same two checks.
- Still open (expected): `CARSON BANK` letters and `EST. 1886` / `FDIC` on page 1 and once on page 2 of both scan members (S3a, owner question above).
- carson_bank_6pg (digital) and bancofcal_xyz, tcnj_financials, fidelity_brokerage Organized/As Printed: unchanged from the run-21 build (cell-identical).

## Run 26 - Step 7 PARAGRAPH FILTER BY GEOMETRY; INK-LINE GLYPHS - PARTIAL (run 1 of 2); trace only, no engine change

No model call, nothing pushed. Held-out not opened. About 60 minutes. Findings file re-read: unchanged. Step 6 was CAPPED in run 25, so step 7 is the first step not DONE or CAPPED. The engine is unchanged: one candidate rule was built, measured with no effect on the target, and reverted (below).

Tools (local_docs/t22_parity/, git-ignored): `r26_plans.py` (the fallback plan's regions per page of a frozen member), `r26_words.py` / `r26_glyphs.py` (words, rules and edges in a y window), `r26_build.py` (frozen builds, `--off` for the old rule), `r26_dbg2.py` (the cells of one Organized page through `_prose_out`, kept/removed).

Trace (S4, carson pages 5-6; frozen readings of all three members):
- **The flatbed scan already matches the digital.** Organized: the worksheet + fine print page is left out whole ("a page of only paragraphs"), as on the digital. As Printed: the worksheet lines are left out as running text. Only the PHOTO member fails.
- **S4a is a READING fault, not ink lines.** On the digital, the worksheet prints a `$` before every blank (text layer: `$` at x=206 and x=487 on 9 lines, and at 4 x positions on the 5 check-list lines). The blanks are underscores, so `write_on_lines.drop` takes them out and the line says `blank`. `fill_in_lines` then makes the regions `note` with FILL_IN_REASON. On the photo, the same `$` marks are read as `5`, `3`, `d` and `$5`, at exactly the digital's x positions (scaled by about 1.34). The reader finds no rule or edge there (`rules` 0, `edges.h` none near them), so no line is `blank`, and the worksheet stays a kv region with "figures" in it.
- The misread glyph has a measurable shape. Its box is as wide as it is tall or wider: width/height 1.19-1.40 on all 14 page-6 junk digits, for example `5` 14 x 10.1 px. A real single digit on the same page is 0.71 (`6` of `Page 6 of 6`, 6 x 8.4). The box holds the mark plus the start of the drawn line.
- Why Organized keeps the page: `_prose_out` (structure_engine ~6418). (1) The page-level text-only rule counts every numeric cell as data (`_has_data`: `not isinstance(value, str)`), so one `5` keeps the page. (2) `figured(c)` protects every text cell on a row that holds a number. The junk `2`/`3` (list numbers read without their stop) and `5` protect `Multiply each ...` and the other sentences on those rows, so only 2 of the 52 cells of the page leave.
- Candidate built and REJECTED this run: "a one-glyph figure is not data for the text-only page rule" (`_has_data`). Frozen photo build: **0 cells changed**. Point (2) still holds the rows, and `$5` (two glyphs, value 5.0) still counts as data. It was reverted, not shipped OFF.

What run 27 builds (the property, in READING, where the prompt puts it):
1. Reader rule (scan_noise / the OCR word boundary, not layout): a word read as ONE digit whose box is wider than about 1.1 x its own height is not one digit. Digits are narrower than they are tall. A box that wide holds a mark fused with a drawn line. It is taken off as "a mark on the scan that is not readable text", the existing `removed` reason, so it is listed, never silent. Before shipping: measure width/height of every one-digit OCR word over all DEV scans (true digits vs fused marks), set the threshold from the gap, and check that 0.88 and 1.32 (+-20%) change nothing else. Then re-freeze (`t22_scan_parity.py freeze`, a reading change) and run the twin ratchet. `$5`-type fusions: a currency mark followed by one over-wide digit, the same rule on the digit's part (to measure).
2. Then re-measure `_prose_out` on the photo. If list numbers read without their stop (`2`, `3` before a sentence on the same row) still protect sentences, state the property: a figure protects its row only if it is not the row's list number, meaning a one-digit integer directly left of a sentence cell. Use synthetic test; check the digital members do not move.
3. Paragraph filter by geometry (the step's title): `_prose_between` (structure_geometry ~1103) is OCR-only (`origin != "ocr"` -> skip) and judges words by `isalpha`, so it fails on garbled words. Make it one rule for both: line length in em and the share of the line's width filled by letters, no spelling. Lint ratchet 29 -> 28.
Not this step (stated): the digital As Printed ALSO writes the page-6 fine print (`E179`...`A213`). The owner rule says no paragraphs in either download, but gate 2 forbids moving digital cells in a parity step: NEEDS OWNER (a D-type step), as the audit says (S4b).

Gates: no engine change, so gates 1-4 do not apply. Twin totals unchanged: Organized 2,435, As Printed 2,434.

PROMPT FAULT: none new. (Step 7's wording says "ink-line glyphs on drawn rules". On the evidence page the glyphs are misread `$` marks fused with blank lines, not glyphs made from rules. The fix is still in reading, as the prompt asks.)

NEXT RUN (step 7, run 2 of 2): items 1-3 above, in that order. Item 1 is the one that moves S4a. Owed small, carried: fidelity_check on the 4 carson scan workbooks of `s6f_dev`; the no-template 97.5% trace; the I13 refinement; mammoth AP col 4; flowparse_po.scan B8; the fidelity dark-band figures; the `content_check_failed` layout-download property; the S3a owner question.

EYEBALL (no engine change this run; these show the state run 27 must change, `docs/t22_check/s6f_dev`):
- photo_carson_bank_6pg Organized, rows 190-211 (page 6): the cells `5`, `3`, `d`, `$5` beside `statement`, `register`, `C. Total of jines B` are the printed `$` signs before the blank lines, misread. The digital twin shows none of this page.
- photo_carson_bank_6pg As Printed, rows 176-201: the same junk, and the fine print `The infonmnation pelow ...` written as rows.
- scan_carson_bank_6pg (flatbed) Organized and As Printed: page 6 is left out (Layout check "a page of only paragraphs"), as on the digital. This is the target state for the photo.
- carson_bank_6pg (digital) As Printed rows 179-213: the fine-print paragraphs ARE written (NEEDS OWNER above).

## Run 27 - Step 7 PARAGRAPH FILTER BY GEOMETRY; INK-LINE GLYPHS - CAPPED (run 2 of 2); two reader candidates measured and REJECTED, no engine change

No model call, nothing pushed. Held-out not opened. About 55 minutes. Step 7 had one run (26), so this is its second and last. The engine is unchanged at the end of the run: both candidates were built, measured and reverted (not shipped OFF).

Tools (local_docs/t22_parity/r27/, git-ignored): `digits.py` (width/height of every OCR word read as one digit, all frozen twin captures), `lines6.py` (what `scan_lines.find` returns on a live render of a scan page, near each one-glyph word), `grey6.py` (grey profile beside a mark), `p6crop.png` (the photo's worksheet, for the eye).

Candidate 1 (run 26 item 1: "a one-digit word whose box is wider than about 1.1 x its height is not a digit") - REFUTED by measurement, not built:
- 356 one-digit OCR words over all frozen scan members. The ratios run continuously from 0.4 to 2.2 with no gap. The photo's misread `$` marks are at 1.19-1.40, but REAL digits on other scans are as wide or wider, read at conf 99-100: flowparse_invoice_tax_scan quantities `1`, `2`, `3`, `4`, `5` at 1.50-1.96, scan_irs_w2_2021 `9` at 1.54, irs6744 1099/W-2 scans `3`, `7`, `8`, `9` at 1.59-2.00, ou_check_stub (both members) `0`, `1`, `3` at 1.33-1.78, and the photo's own list numbers `2`, `3` at 1.84-2.16. The box width carries the reader's padding, not the glyph. Any threshold that drops the junk drops real figures (owner rule: correct values are never lost). No shape property of the word alone separates them.

Candidate 2 (the property under it: the mark sits at the start of a drawn fill-in line; on the digital the blank line makes the row `blank`, on the photo the reader finds no line there):
- Cause measured: the photo's fill-in lines ARE printed and visible (`p6crop.png`), but TILTED by the camera (about 1 pixel row per 30-35 px) and faint (grey about 115-150 on a 237 paper; binarise threshold 160). No pixel row holds a dark run longer than 38 px beside any of the 14 marks; `scan_lines` needs 114 px (4 % of the page width). So `rules`/`edges` near the marks are empty, and `write_on_lines`/`fill_in_lines` never see a blank.
- Built: `scan_lines._tilted` (a staircase of dark runs, one row apart, each starting where the last ended, at least the minimum line length, at most 3 degrees), switch OFF, with 5 synthetic unit tests (the "found when ON" test fails on the old code).
- Measured live on the photo page 6: lines 15 -> 42, but **0 of the 27 new lines are at the fill-in lines** (all near y 357-380 and 650-842, inside the paragraph text: the rule chains letter bottoms of a tilted text line), and the worksheet lines are still not found (broken into pieces shorter than a step by the faint ink). It adds false lines and does not move the target. REVERTED, test file removed.

What would move S4a (for the owner; not buildable as a property in this step): the fill-in lines need a reader that sees faint tilted ink, i.e. a local (adaptive) threshold, or deskewing the photo before lines are found (perspective, not one angle, on this member). Both are READING changes with a re-freeze of every scan twin and a DEV scan rebuild (several hours here). Listed OPEN for the reader, step 8's reading ladder is the nearest place.

Items 2 and 3 of run 26 NOT reached: (2) the list-number row protection in `_prose_out` (depends on item 1: with the junk digits still there, the page keeps its rows); (3) `_prose_between` by geometry (lint 29 -> 28). OPEN.

S4 status: S4a (photo page 6 junk `5`, `3`, `d`, `$5` and its sentences) NOT fixed. The flatbed scan already matches the digital (run 26). S4b (digital As Printed writes the page-6 fine print) NEEDS OWNER, as run 26.

Gates: no engine change, so gates 1-4 do not apply. Twin totals unchanged: Organized 2,435, As Printed 2,434. Lint ratchet 29.

PROMPT FAULT: none new. (Run 26's item 1 was a hypothesis from one page; measured over all scans it fails the owner rule "correct values are never lost", so it was not shipped. That is the generality rule working, not a prompt fault.)

NEXT RUN: step 8 (READING LADDER FOR FIGURES AND LABELS; reading only). Re-read the findings file first. Carried, small: fidelity_check on the 4 carson scan workbooks of `s6f_dev`; the no-template 97.5% trace; the I13 refinement; mammoth AP col 4; flowparse_po.scan B8; the fidelity dark-band figures; the `content_check_failed` layout-download property; S3a owner question; S4a reader note above (faint tilted fill-in lines: adaptive threshold or deskew).

EYEBALL (no engine change this run; the state is run 26's, `docs/t22_check/s6f_dev`):
- photo_carson_bank_6pg Organized, rows 190-211 (page 6): the cells `5`, `3`, `d`, `$5` are still there (S4a open). Compare `local_docs/t22_parity/r27/p6crop.png`: each is the `$` printed before a faint, slanted blank line.
- flowparse_invoice_tax_scan Organized: the one-digit quantities (`1`, `2`, `3`, `4`, `5`) are still in their cells. These are the real digits the rejected width rule would have removed.
- irs6744 W-2 / 1099 scans and scan_irs_w2_2021: the one-digit box values (`9`, `3`, `7`, `8`) are unchanged, for the same reason.
- scan_carson_bank_6pg (flatbed) Organized and As Printed: page 6 left out as on the digital (unchanged).

## Run 28 - Step 8 READING LADDER FOR FIGURES AND LABELS - PARTIAL (run 1 of 2); S1.3 sign-as-digit rule shipped (plain fix, ON); S1.2 arithmetic traced, not built

No model call, nothing pushed. Held-out not opened. About 60 minutes. Findings file re-read: unchanged. Step 7 was CAPPED in run 27, so step 8 is the first step not DONE or CAPPED.

Tools (local_docs/t22_parity/r28/, git-ignored): `s1.py` (the frozen words and doubts that hold the S1 figures), `lines.py` (one page's words in a y window), `detect.py` / `sens.py` (the new rule over every frozen twin member, and with its thresholds moved 20 %), `patch_frozen.py` (the rule applied to the frozen reconciled pages, see gate 3).

Trace (photo_carson, frozen reading): the reading ladder already exists (`two_readers` + `spot_readings`: second reader, spot re-reads at 2x/3x, per-character vote, arithmetic in `_proved`). Every S1 figure reaches it and stays in doubt (marked), but the ladder cannot settle it:
- `$14,355.21` (Checks/withdrawals, conf 99.8; other reading `$14,385 21`) and `$14.305.21` (the same figure in the Debits box; other `$04.306.21`, vote `$14,200.21`). No reading says `14,365.21`, so no vote can pick it. The page's arithmetic does: previous balance 3,005.93 + credits 18,041.50 - x = ending balance 6,682.22 holds only for x = 14,365.21, which is ONE confusable digit away from both readings (5->6, 0->6). `self_check.by_arithmetic` checks only a reading against a running balance (one above plus the movement beside) or a sum of the figures above. It does not solve a balance-forward column (first + some - some = last) for the unknown figure.
- `87,187.52` (daily balance, conf 71; other `$7,187 52`) and `36,682.22` (first reading `$6.682.22`, changed by the ladder). In a column where every figure prints `$`, these two have no sign and an extra leading digit. The digit is the `$`. Built this run.
- `07/06/2019` (conf 99.9; other `oroe2019`) and `$2,68G.23`: not reached.

Engine change (`backend/engine/two_readers.py`, plain fix, ON): `_sign_as_digit` / `_signs_restored`, run after `_by_the_vote` in `reconcile_perception` (reading stage, OCR words only). Property: a figure read WITHOUT the currency sign that at least 80 % (and at least 3) of the other cents figures of its column (same right edge, 1.2 x height) print, whose first glyph is one a scanned sign is read as (`3`, `5`, `8`, `S`), and which is more than `OUTSIZE` (2) times every other figure of the column while the rest of it lies within that factor of the column's range. The digit is the sign. The figure is written with the column's sign and stays MARKED (`why: best`, first reading kept in `read_as`), because the column's shape points to the reading and no second reader confirmed it. Other candidates in the same column do not count against the share.

Gates:
1. Unit tests: new `tests/test_t22_s8_sign_as_digit.py` (6 tests, synthetic columns, neutral figures). The main test fails on the old code, which has no such rule (the misread figure stays). Reader family (`test_t21_p4_spots`, `test_t16_readers`, `test_t17_second_reading`, `test_t18_first_look`, `test_t18_third_reader`, `test_t17_ocr_safe`, `test_t21_p4_scan_furniture`) plus the new file: **165 passed**. Generality proof: (a) above; (b) `test_engine_generality` + `test_layout_ocr_lint` 7 passed, `tools/no_probe_names.py` clean; (c) detector over every frozen twin member (`detect.py`): **2 hits, both on the evidence page** (photo_carson p3 `87,187.52` -> `$7,187.52`, `36,682.22` -> `$6,682.22`; the digital twin prints `$7,187.52` and `$6,682.22`). No other DEV scan in the twin set shows the pattern, so there are no 3 other documents for EYEBALL. Listed honestly: the rule acts on the evidence only and changes nothing elsewhere. (d) constants: `SIGN_AS_DIGIT` is a character class (the glyphs a `$` stroke is read as), not a figure. `SIGNED_SHARE` 0.8 and `OUTSIZE` 2 are relative. Sensitivity (`sens.py`): share 0.64/0.8/0.96 x outsize 1.6/2.0/2.4 gives the same 2 hits and nothing else in all 9 settings.
2. Digital unchanged: by construction. `reconcile_perception` reads only words with `origin == "ocr"`, and a text-layer page has none (`continue`). Golden diff not needed: the template download and Download Excel of a digital document never reach this code.
3. Parity ratchet. This is a READING change, so the frozen capture must change. The rule runs after the vote on exactly the page words the capture holds, so `patch_frozen.py` applies it to every member's captured reconciled pages (only photo_carson changes; doubts 40 -> 40, two updated in place, page re-lined on replay). No OCR re-run, so no unrelated reading drift enters the measurement. Twin table (`python -m tests.test_twin_parity`), before -> after: Organized same columns 14 -> 14, same rows 7 -> 7, same merges 24 -> 24, pairs with 0 structure 3 -> 3, reading **245 -> 243**, structure **2,435 -> 2,435**. As Printed 14/7/7/1 unchanged, reading **267 -> 265**, structure **2,434 -> 2,434** (moved-to-other-column 967 -> 969: the two corrected figures now match the digital's text and are counted as cells in another column, the photo's known S5.6 column fault, instead of reading differences). photo_carson: reading Organized 20 -> 18, As Printed 22 -> 20; structure 482 / 532 unchanged. Ratchet not raised.
4. Checker: NOT run this run (time). OWED, first in run 29: `fidelity_check` on the photo_carson Organized/As Printed rebuilt from the patched capture. Only two cell values change, so a new breach is unlikely.

PROMPT FAULT: none new. (The rule hits one document in the twin set. Gate (c) asks for 3 other documents where the pattern occurs; none exist among the frozen scans. That is reported, not forced.)

NEXT RUN (step 8, run 2 of 2): (1) the owed checker. (2) S1.2 balance-forward arithmetic in `self_check` (reading stage, used by `_proved`): for a doubtful figure in a column of 3-6 figures with the same right edge, solve last = first +/- the others for it, and accept the solution only if it is ONE confusable digit (`0/6/8/9`, `5/6`, `3/8`, `1/7`) from one of its readings, the column's other figures are not in doubt, and exactly one sign pattern gives such a solution. Evidence: Checks/withdrawals 14,365.21. Then S1.4 (the same figure printed twice: a proved figure settles a doubtful one that is one confusable digit from it, same page, 5+ digits: the Debits box `$14.305.21`). Detector over all frozen members plus 20 % sensitivity, as this run. (3) Dates out of order (S1.3 second half, `07/06/2019` between 07/05 and 07/08) and labels (S2) are what is left. Re-freeze note: `patch_frozen.py` must be re-run (or a real `freeze`) after any further change to the post-vote rules.
Carried, small: fidelity_check on the 4 carson scan workbooks of `s6f_dev`; the no-template 97.5% trace; the I13 refinement; mammoth AP col 4; flowparse_po.scan B8; the fidelity dark-band figures; the `content_check_failed` layout-download property; S3a owner question; S4a reader note.

EYEBALL (needs a re-download of the photo after deploy, or the frozen build `local_docs/t22_parity` tools):
- photo_carson_bank_6pg Organized and As Printed, page 3 Daily Balance Summary, row 07/29/2019: now `$7,187.52` (was 87,187.52, ten times its neighbours), still marked for review.
- Same table, row 07/31/2019: now `$6,682.22` (was 36,682.22). It equals the Ending balance on page 1.
- Same table, other rows (`$7,285.72`, `$9,428.29`, `$6,687.52`): unchanged.
- photo_carson page 1 summary: `Checks/withdrawals` still reads 14,355.21 and the Debits box `$14.305.21` (S1.2/S1.4, next run). Printed: $14,365.21.
- flowparse_invoice_tax_scan and the irs6744 scans: no figure changed (the rule only acts in a column that prints a currency sign).

## Run 29 - Step 8 READING LADDER FOR FIGURES AND LABELS - CAPPED (run 2 of 2); S1.2 balance-forward solve + S1.4 same figure printed twice shipped (plain fixes, ON); run 28's owed checker closed

No model call, nothing pushed. Held-out not opened. About 60 minutes. Findings file re-read: unchanged since 12 Dec.

Tools (local_docs/t22_parity/r29/, git-ignored): `detect.py` (the new rule over every frozen twin member; `--set=NAME=v` moves a threshold; `--write` re-freezes what it changes), `build.py` (the photo's Organized/As Printed from the frozen capture before/after), `photo_carson_before.pkl.gz` (the run-28 capture), `isu_crop.png`.

Engine change (reading stage only, OCR words only; plain fixes, ON):
- `backend/engine/self_check.py`: `by_the_column(word, words, readings, firm)`. Property: a block is 3-6 figures with cents sharing a right edge, line after line (<= `LEDGER_PITCH` 3 word heights apart); last = first +/- every figure between. When the figure read breaks every such equation, the equation is solved for it, and the solution is taken only if (1) ONE value comes out over every block and sign pattern, (2) it is one confusable digit (`DIGIT_TWINS`: 0/6/8/9, 5/6, 3/8, 1/7, a character class) from the reading or another reading of it, (3) every other figure of the block is firm (no reader read other digits), (4) the figure has >= `LEDGER_DIGITS` 5 digits. `one_digit_apart`, `as_figure` helpers.
- `backend/engine/two_readers.py`: `_by_the_ledger(p, bad)`, run after `_signs_restored` in `reconcile_perception`. A doubtful figure the block solves is written as `proved` (quiet: the arithmetic is the proof, the owner's S1.2 rule). Then a doubtful figure of >= `SAME_FIGURE_DIGITS` 5 digits, one confusable digit from a figure so solved on the same page, is the same figure printed twice (S1.4): written the same way, in the figure's shape (so a malformed `$1.234.56` becomes a number, S1.1), and stays MARKED (`why: same`), because only the repeat says so.
- `backend/app/services/excel_organized.py` `_readings`: the review note for `same` ("the same figure is printed elsewhere on the page and adds up there").
- A first build without the digit floor hit isu_paycheck (scan read of the digital member): `4.66` -> `4.56` from 3.00 + 0.24 + 0.35 + 0.97, a chance sum in a deductions list. The picture prints 4.66 (`r29/isu_crop.png`). That is a TRUE fault and gave the `LEDGER_DIGITS` floor: with up to 16 sign patterns over several blocks, a short figure is hit one digit away by chance; a 5-digit one has about 10 one-digit neighbours among 100,000 values. Unit test added for it.

Gates:
1. Unit tests: new `tests/test_t22_s8_ledger.py` (9 tests, synthetic blocks, neutral figures: solved and proved; the repeat settled and marked; a figure that adds up stays; a solution two non-twin digits away is not taken; a block with another doubtful figure solves nothing; figures far apart are not one block; an undoubted figure is never changed; a short chance sum is no proof; the digit class). It fails on the old code (no rule). Reader family + generality + lint (`test_t22_s8_*`, `test_t21_p4_spots`, `test_t16_readers`, `test_t17_second_reading`, `test_t18_first_look`, `test_t18_third_reader`, `test_t17_ocr_safe`, `test_t21_p4_scan_furniture`, `test_engine_generality`, `test_layout_ocr_lint`): **181 passed**. Organized writer family (`test_organized_layout`, `test_s2_organized_v2`, `test_reader_seam`): 86 passed, 2 skipped (git-ignored fixture). `tools/no_probe_names.py` clean.
   Generality (c): detector over every frozen twin member: **2 hits, both the evidence** (photo_carson p1 `$14,355.21` -> `$14,365.21` proved; Debits box `$14.305.21` -> `$14,365.21` same). The digital twin prints $14,365.21 in both places. No other DEV scan in the twin set has a doubtful 5+ digit figure in a balance-forward block, so there are no 3 other documents for EYEBALL (reported, not forced). (d) constants are a character class and relative counts; sensitivity: `LEDGER_PITCH` 2.4/3.6, `LEDGER_MAX` 5/7, `LEDGER_MIN` 4, `LEDGER_DIGITS` 4/6, `SAME_FIGURE_DIGITS` 4/6: the same 2 hits and nothing else in all 9 settings.
2. Digital unchanged: by construction (`origin == "ocr"` words only; a text-layer page has none). The template download and Download Excel of a digital document never reach this code; golden diff not needed.
3. Parity ratchet: the frozen photo capture is re-frozen by `detect.py --write` (the rule runs after the vote on the captured page words; no OCR re-run). Twin table before -> after: Organized same columns 14 -> 14, same rows 7 -> 7, same merges 24 -> 24, pairs with 0 structure 3 -> 3, reading **243 -> 242**, structure **2,435 -> 2,435**. As Printed 14/7/7/1 unchanged, reading **265 -> 264**, structure **2,434 -> 2,434**. photo_carson reading 18 -> 17 / 20 -> 19, structure 482 / 532 unchanged. `tests/test_twin_parity.py` 29 passed. Ratchet not raised (not lowered either: the totals equal it).
   As Printed of the photo goes from 13 to 14 columns: the Debits box value is now a right-aligned number (it was left-aligned text) and gets its own right edge. The digital leaves that box out (it is a picture there: S3a, `picture_areas` on scans, open for the reader), so the box is extra on the photo before and after; the structure count is unchanged.
4. Checker (owed from run 28, closed): `fidelity_check` on the photo's Organized/As Printed built from the capture before (run 28 state) and after. Organized: I2 1 -> 3, I19 3 -> 4, all else equal. As Printed: I2 1 -> 3, I19 3 -> 4, I4/I5/I15 equal. All three new ones are CHECKER errors: the checker reads the photo with its own OCR (`14,355.21`, `14.305.21`) and calls the printed $14,365.21 "not on the page" (I2) and its own misreading "in no cell" (I19). Same class as run 28's `$7,187.52`, which is also an I2 now. 0 TRUE. (A checker fix would be: a cell value one confusable digit from the checker's reading of the same spot is a reading difference, not I2/I19. Not built: it would loosen a gate for every scan; listed for step 9.)

Step 8 result (CAPPED, run 2 of 2): S1 figures fixed over the two runs: `87,187.52` -> `$7,187.52`, `36,682.22` -> `$6,682.22` (run 28), `14,355.21` -> `14,365.21` and the text `$14.305.21` -> the figure 14,365.21 (this run). Not fixed: Daily balance `$2,886.23` -> 2686.23 (S1.2 needs the ledger's row equation balance = previous + credit - debit across a table's rows; the daily-balance table has no movements beside it); the date `07/08/2019` -> 07/06/2019 (S1.3 date order); S2 garbled labels (`Toeoe s`, `eest`, `Debite`). Twin reading differences 245/267 -> 242/264 over the two runs.

PROMPT FAULT: none new.

NEXT RUN: step 9 FINAL (at most 3 runs): the full DEV checker on the final code vs the T21 baseline; the held-out compare ONCE (docs/t20_check/p11_held.md); the full backend suite ONCE, detached, to docs/t22_check/suite.log; the twin table regenerated; docs/T22_REPORT.md; then docs/T22_ALL_DONE.txt. Report as NEEDS OWNER / open: S1 `$2,886.23` and `07/08/2019`, S2 labels, S3a picture areas, S4a fill-in lines, the switches left OFF (LEVEL_ODD_BOXES, SCAN_STROKES, SECTION_GAP, CENTRED_TITLE, FOLD_BY_DISTANCE), the checker's reading-vs-I2 class above. Carried small: the no-template 97.5% trace; the I13 refinement; mammoth AP col 4; flowparse_po.scan B8; the fidelity dark-band figures; the `content_check_failed` layout-download property.

EYEBALL (the photo after a re-download, or `local_docs/t22_parity/r29/after.*.xlsx`):
- photo_carson_bank_6pg Organized, page 1 summary, `Checks/withdrawals` (C32 in the frozen build): now 14365.21 with no review mark (was 14355.21, marked). Its note says it adds up.
- Same sheet, the Debits box value (D28 in the frozen build): now the NUMBER 14365.21 (was the text `$14.305.21`), still marked, note "the same figure is printed elsewhere on the page and adds up there".
- photo_carson As Printed row 25 `Checks/withdrawals`: 14365.21; row 23 the Debits box value 14365.21 (now a number).
- isu_paycheck (scan of the digital member) Organized/As Printed, After-Tax Deductions `Long Term Disability - Prud`: still 4.66 (the chance sum 4.56 is not taken).
- photo_carson page 3 Daily Balance: `$7,187.52` and `$6,682.22` unchanged from run 28; `$2,886.23` still reads 2686.23 (open).

## Run 30 - Step 9 FINAL - PARTIAL (run 1 of 3); final DEV build + checker done, twin table regenerated, report drafted; a live-read gap in step 8 found

No model call, nothing pushed. Held-out not opened yet. About 70 minutes. Findings file re-read: unchanged since 12 Dec. No engine change.

Done:
- Twin table regenerated on the final code (`python -m tests.test_twin_parity`, frozen readings; `local_docs/t22_parity/s9_twin_table.txt`). Equal to run 29: Organized same columns 14, same rows 7, same merges 24, 0-structure pairs 3, reading 242, structure 2,435, moved 1,921 (386); As Printed 14 / 7 / 7 / 1 / 264 / 2,434 / 1,731 (970); borders AP D/S 3,833 / 566, gap 3,267, 9 alike. Before T22 (= before step 3): Organized 231 / 2,515, As Printed 271 / 2,539. The all-steps table is in `docs/T22_REPORT.md`.
- FULL DEV build of both downloads on the final code: `docs/t22_check/f_dev` (`tools/t20_dev_build.py --out docs/t22_check/f_dev`), **306 built, 0 failed, 153 documents, 1,103 s** (log `f_dev_build.log/.out`).
- FULL DEV checker on f_dev, DONE (`fidelity_check.py --set dev --org-dir/--ap-dir docs/t22_check/f_dev --cache-dir docs/t21_check/cache26`, `docs/t22_check/f_dev_chk.json/.md/.out`). Vs the T21 final (`docs/t21_check/p8_dev_chk.out`, = T22 start), AP / Org: I2 1/1 -> **2/2**; I4 40/12 -> 38/12; I5 14/4 -> **15/5**; I13 0/0 -> 0/**1** (run 20's fidelity_brokerage right-aligned dashes, judged a CHECKER error then); I17 4,513 -> **4,529**; I19 107/79 -> **109/81**; every other old invariant equal. New in T22 (no baseline): I30 1/0 (mammoth AP col 4, run 20), **I31 278/272** (far above run 21's detector, AP 3 / Org 0: the checker's I31 and the detector disagree; to classify). NOT yet classified TRUE vs CHECKER: first job of the next run.
- FINDING (TRUE gap, not yet traced): the LIVE DEV build of photo_carson_bank_6pg does NOT show run 29's ledger fixes. Organized C32 `Checks/withdrawals` = 14355.21 (printed 14,365.21) and D28 = the text `$14.305.21`; As Printed F25 / F23 the same. Run 28's sign rule does show live (B130 7187.52, B132 6682.22). Run 29 measured on the frozen capture only. Hypothesis: the live OCR's other readings or doubts differ from the frozen capture (e.g. a block figure not "firm", or the figure not in doubt), so `self_check.by_the_column` finds no unique solution. Trace next run with the live reconciled page (no engine change until traced). Until then run 29's EYEBALL lines on the photo do NOT hold on a real download.
- `docs/T22_REPORT.md` written as a DRAFT: step table, twin table before/after, switches. DEV, held-out, suite and NEEDS OWNER sections to fill.

NEXT RUN (step 9, run 2 of 3), one heavy job at a time:
1. Classify the DEV checker rises above per document (`tools/t21_p8_inv_by_doc.py` style, f_dev_chk.json vs p8_dev_chk.json) TRUE vs CHECKER, and I31 278/272 vs the run-21 detector; trace why run 29's ledger rule does not fire on the live photo read (known checker classes: run 29's I2/I19 on photo_carson reading differences; run 20's I13 right-aligned dashes). Also `t21_dir_cmp` f_dev vs p8_dev for the count of changed workbooks by download.
2. Held-out ONCE: `tools/t20_dev_build.py --list docs/t20_check/heldout_list.json --out docs/t22_check/f_held` (about 30 min; the 25-page scan is most of it), then `fidelity_check.py --set dev --index-dir docs/t22_check/f_held ... --json docs/t22_check/f_held_chk.json` vs `docs/t21_check/p8_held_chk.json`. Measure there for the first time: the IS-* `Prepared by:` footer (Organized page 2, step 2) and the long_scan_25pg row offset (Org I5, 39 at T21).
3. Run 3 of 3: the full backend suite ONCE, detached (`pytest -q -p no:cacheprovider > docs/t22_check/suite.log`, about 70-120 min; T21's 4 KNOWN failures are fixed or listed per T21_REPORT), then the report's remaining sections, DRAFT off, `docs/T22_ALL_DONE.txt`.

EYEBALL:
- `docs/t22_check/f_dev/photo_carson_bank_6pg_39c8b8cc.regular.xlsx`: no `Page n of 6` cell on the data sheet (the six are listed on Layout check, step 6); B130 `7187.52`, B132 `6682.22` (step 8, run 28). C32 `Checks/withdrawals` still 14355.21: run 29's fix does not reach the live read (open, above).
- `docs/t22_check/f_dev/bancofcal_xyz_f2f197ef.as_printed.xlsx`: A6 `Operations` no indent, A8 `Customers` indent 7 (D1); C35 `-296438` red on the grey band (D5).
- `docs/t22_check/f_dev/carson_bank_6pg_f1aa9c97.as_printed.xlsx` E127-E130: all four figures one character in from the right edge (D4).
- `docs/T22_REPORT.md`: the twin table shows Organized structure 2,515 -> 2,435 and As Printed 2,539 -> 2,434.

## Run 31 - Step 9 FINAL - PARTIAL (run 2 of 3); DEV checker rises classified, I31 checker fault fixed (278/272 -> 4/1); held-out build started, not finished

No model call, nothing pushed. About 60 minutes. Findings file not changed since 12 Dec (not re-read in detail; no new step work). Engine (download) code unchanged: the one code change is in the CHECKER (`fidelity_invariants.figure_colour_breach`), which no download calls (`excel_completeness` / `excel_organized` import other functions of that module).

DEV checker rises vs T21 (f_dev_chk vs p8_dev_chk, per document, `local_docs/t22_parity/r31/rises.py`), classified:
- I2 1/1 -> 2/2, I19 107/79 -> 109/81, I5 14/4 -> 15/5: all photo_carson_bank_6pg, all the run-28 figures (`$7,187.52`, `$6,682.22`): the checker's own OCR reads 87,187.52 / 36,682.22 (I2 "not on the page", I19 "in no cell"); I5 B132 "its line is on row 33" matches the figure to the page-1 Ending balance, the same figure printed twice. **CHECKER**, the run-29 class. 0 TRUE.
- I13 Org 0 -> 1: fidelity_brokerage right-aligned dashes, judged CHECKER in run 20.
- I17 4,513 -> 4,529: scan_carson +8 and photo_carson +8, the same 8 words (`Date Number Description Debits Credits Balance`, `Date Amount`) now in As Printed only (`r31/i17diff.py`). Cause: Organized of both scans now lists the repeated page-2 table heading on Layout check, exactly as the digital twin's Organized already does (digital: 1 heading on the data sheet + 2 on Layout check; scan T21: 2 on the data sheet). A parity IMPROVEMENT (step 6); I17 counts data sheets only. **CHECKER**/true improvement, 0 TRUE.
- I31 278/272 (new in T22): every example was a colour one 8-bit step per channel from the printed one (`0D2440` vs `0C2340`, `0F756E` vs `0F766E`). The page states colour as a 0-1 fraction; the writer and the checker quantise it differently. **CHECKER fault, fixed**: `same_colour` (no channel more than one step apart = the same ink). Unit test `test_checker_i31_one_quantisation_step_is_the_same_colour` (synthetic figure; fails on the old exact compare: case A1; two steps and black still breach). `test_t22_d5_figure_colour.py` 9 passed; `test_engine_generality` + `test_layout_ocr_lint` 7 passed; `no_probe_names` clean. Re-check of the 38 documents that had an I31 breach (`local_docs/t22_parity/r31/i31set`, `i31_after.*`): **I31 278/272 -> 4/1**; all other invariants on that subset unchanged in kind.
- The 5 remaining I31, NOT yet judged TRUE/CHECKER:
  - fidelity_brokerage As Printed N12, T15, N62 (6067.89 / 6159.60, bold): cell font WHITE on a solid BLACK fill (`00000000`), while the page prints the figure grey-brown (CMYK 0.556/0.443/0.429/0.339 = 4B5E60). Under the word pdfplumber finds a black CMYK rect (0,0,0,1) AND a white rect (0,0,0,0) both covering it, so they look page-sized and painted in that order (white over black). Hypothesis: the As Printed fill picks the black rect under the white one and then sets white text for contrast. Likely TRUE (a black band the page does not show); confirm on a render first job next run. G12 `Change from Last Period:` has the same styling.
  - utep_paystub Org F11 / AP M9 (value 0): font 695970, printed 4A4D65: two different colours, not rounding. To trace.

Held-out compare: build STARTED (`tools/t20_dev_build.py --list docs/t20_check/heldout_list.json --out docs/t22_check/f_held --log docs/t22_check/f_held_build.log`), 37 of 122 workbooks after ~50 min (sharing the CPU with the checker). It FINISHED after the entry was written: **built 122, failed 0, index 61** (`docs/t22_check/f_held_build.out`). No held-out number read yet (nothing judged); next run starts at the checker on it.

Not done this run: the trace of why run 29's ledger rule does not fire on the LIVE photo read (it needs a live OCR of the photo; deferred so as not to compete with the two jobs).

PROMPT FAULT: step 9's cap of 3 runs cannot fit the held-out build (~1.5-2 h on this machine with the 25-page documents), the suite (~2 h) and the report in run 3 alone. Corrected plan: run 3 starts the held-out build continuation detached at once, runs the checker on it, and starts the suite detached; if the suite does not finish inside the run, the report says so and T22_ALL_DONE.txt is written only when suite.log has a result line (a later invocation finishes it).

NEXT RUN (step 9, run 3 of 3):
1. Held-out build is complete; run `fidelity_check.py --set dev --index-dir docs/t22_check/f_held --cache-dir docs/t21_check/cache26 --json docs/t22_check/f_held_chk.json --md docs/t22_check/f_held_chk.md` vs `docs/t21_check/p8_held_chk.json`; measure the IS-* `Prepared by:` footer and long_scan_25pg Org I5 (39 at T21).
2. Start the full suite detached: `pytest -q -p no:cacheprovider > docs/t22_check/suite.log`.
3. Judge the fidelity_brokerage black-band cells on a page render; if TRUE, list it in the report (NEEDS OWNER / next loop) rather than fix in the final step; trace utep F11 if time.
4. Live photo ledger trace if time; else listed open in the report.
5. Fill T22_REPORT.md (DEV section with the classification above, I31 -> 4/1, held-out, suite, NEEDS OWNER), DRAFT off; T22_ALL_DONE.txt only when the suite has a result.

EYEBALL:
- `docs/t22_check/f_dev/fidelity_brokerage_75511bcf.as_printed.xlsx` N12 (6067.89): white bold on a black cell; the PDF page 1 prints it grey on white. Is the black band on the page? (expected: no).
- `docs/t22_check/f_dev/scan_carson_bank_6pg_b642cd2f.regular.xlsx`, sheet Layout check row 11: the repeated `Date Number Description Debits Credits Balance` heading, now listed there as on the digital twin (carson_bank_6pg ... regular, Layout check rows 4-5).
- `docs/t22_check/f_dev/STMT-2024-05_f5afff30.regular.xlsx` B12: font 0D2440, the page's 0C2340: the same navy, no longer an I31 breach.
- `docs/t22_check/f_dev/photo_carson_bank_6pg_39c8b8cc.regular.xlsx` B130 `7187.52`: right (the photo prints $7,187.52); the checker's I2 on it is its own misreading.

## Run 32 - Step 9 FINAL - PARTIAL (run 3 of 3, cap reached; only the suite result remains); held-out measured once, black-band and I30 judged, report filled

No model call, nothing pushed. About 50 minutes. No engine or checker code change (scripts only in `local_docs/t22_parity/r32/`).

Done:
- Held-out checker ONCE: `fidelity_check.py --set dev --index-dir docs/t22_check/f_held --cache-dir docs/t21_check/cache26` -> `docs/t22_check/f_held_chk.json/.md/.out` (61 documents). Compared with T21 (`p8_held_chk.json`), As Printed / Organized: every invariant is equal except **I17 2,490 -> 2,467** and **I30 new, 1/0**; I31 0/0. Per document (`r32/held_cmp.py`):
  - IS-2023-ANNUAL, IS-2024-Q1..Q4: I17 11 -> 6 each. `prepared`, `meridian` and one `by` are no longer in one download only, so the step-2 `Prepared by:` footer is now in both downloads on held-out documents too.
  - long_scan_25pg: Org I5 39 unchanged (no T22 step targeted it); I17 631 -> 633 (+2; the checker keeps only 8 examples, so the two words are not identified).
  - long_digital_25pg AP I30 (col F rows 549-595, insets [0, 1]): judged **TRUE, minor**. Page 15 rows have inset 0 and page 16 rows inset 1, but every figure ends at x1 402.9 pt on both pages. The per-column gap is measured page by page instead of once for a column that runs across pages. Listed in the report; not fixed in the final step.
- fidelity_brokerage I31 (AP N12/T15/N62, G12) judged **TRUE**. Page 1 render (`r32/fb_p1.png`): each screenshot frame is a black rect (0,0,0,1) with a white rect (0,0,0,0) 7 pt smaller painted OVER it (a drop shadow). The page is white under the words, but As Printed fills the cell black and makes the font white. Property for the next loop: the rect painted last over a word decides its background. Listed in the report.
- `docs/T22_REPORT.md`: DEV classification, held-out table, NEEDS OWNER list and prompt faults filled. The step-9 row reads "suite pending". DRAFT is still in the title until the suite has a result.
- FULL SUITE: started in the background (Bash tool, `python -m pytest -q -p no:cacheprovider > docs/t22_check/suite.log`). Only about 210 tests had run after about 25 minutes, all passing, no F/E. It will not finish inside this run and may be killed when the session ends.

PROMPT FAULT (as in run 31): the 3-run cap of step 9 is reached with only the suite left. T22_ALL_DONE.txt is NOT written. A later invocation finishes it.

NEXT RUN (step 9 completion only, no new work):
1. If `docs/t22_check/suite.log` ends with a pytest summary line, use it. Otherwise run the suite again and WAIT for it inside the run (`backend/.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider > docs/t22_check/suite.log`, about 70-120 min; T21: 8,295 passed, 4 KNOWN failures test_s3a_party_fit x2 errors, test_t21_p1_sentences, test_t15_l2_indent).
2. Write the result in the report's "Full backend suite" section. Fix or list any failure beyond the known ones.
3. Remove DRAFT from the report title, set step 9 to DONE, create `docs/T22_ALL_DONE.txt`.

EYEBALL:
- `docs/t22_check/f_held/IS-2024-Q2_83bbc3ca.regular.xlsx` and `.as_printed.xlsx`: the `Prepared by: <name>` footer line appears in BOTH workbooks (T21: As Printed only).
- `docs/t22_check/f_dev/fidelity_brokerage_75511bcf.as_printed.xlsx` N12 `6067.89`: white bold text on a black cell, but page 1 prints it dark grey on white (TRUE, open).
- `docs/t22_check/f_held/long_digital_25pg_3e3eeb8f.as_printed.xlsx` column F: rows 549-567 (`150`, page 15) are flush right; rows 569-595 (page 16, the same printed right edge) sit one character in (TRUE, minor, open).
- `docs/T22_REPORT.md` section HELD OUT: I17 2,490 -> 2,467; every other invariant equal to T21.

### Run 32 addendum - Step 9 FINAL - DONE

The background suite finished inside the session: **8,452 passed, 2 failed, 64 skipped, 22 xfailed, 3,933 s** (`docs/t22_check/suite.log`). T21's 4 known failures now pass. The 2 failures were STALE TESTS. Each still asserted a scan-only exit that step 4 deleted on purpose (d0b0333): `test_t21_p1_stacked::test_no_cut_without_the_gap_or_the_weight_or_on_a_scan` (bold label/value cut) and `test_t21_p2_ladder::test_words_that_only_touch_or_are_read_from_a_scan_stay_together` (overset split). They were renamed, and the scan assertion is now "the scan gives what the same digital line gives". Both files: 33 passed. No engine change. Report filled, DRAFT removed, step 9 DONE, `docs/T22_ALL_DONE.txt` written.

EYEBALL:
- `docs/t22_check/suite.log` last line: `2 failed, 8452 passed ...`; the two names are the two tests above.
- `tests/test_t21_p1_stacked.py`: the last assertion of the renamed test compares the scan line with the digital line.
- `docs/T22_REPORT.md` section "Full backend suite".
