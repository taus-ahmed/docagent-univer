# RUN T12 progress

Gate: `python tools/t11_gate.py --ids A1,A2,A3,A4,A5,A6,A7,A8,A9,A10,F3,F4b,F6,L1`

## Step 0
- key present; local_docs present (DocAgent_testdocs, job_records, t11, t5, t7b, templates xlsx).
- Base commit 6b564d7. page_model.py "modified" in git status is a line-ending change only (no diff content).

## Work log
- Baseline (6b564d7): fidelity 140 = pair_relation 38, pair_align 48, column_split 541 (627); probes carson 0/2/2, 1098 2/0/0, W-2 3/1/0, vendor 0/0/13, unm 0/1/0, utah 0/1/0, others 0. Files: E:\docagent_t12\base (fid.json, render/).
- c9b76fb package 1: grid solver give-up bug (empty `extra` made `all()` true: conflict pass never ran; cells pushed past the grid), perception v24 (touching glyph join, widget size, drawn side zone, strokes), stroke borders, page fills, banding, range dates, wrapped headings, side paragraphs, mono font, fit merges. Tests for changed modules: 540 passed; failing: test_t1_structure_route plan test (fails on base too), test_t9_page_fidelity_sample H25B (column_split 94->95, open).
- 4776550 package 2: tools/border_check.py, stroke colours safe (perception v26/27), header logo OCR kept as Unverified header text, box number + label one cell, value on its box's bottom rule in that box.
- package 3: REGULAR_TABLE_BORDERS (A10, default off); tests/test_t12_as_printed.py (30 synthetic cases: card row, ruled table, grid table, line weight, Regular borders on/off with value identity, glyph join, mono font, side paragraph, box number label, cells inside the grid).
  General causes fixed: (1) the solver stopped at the FIRST conflict it could not solve, leaving every later conflict open (cells pushed past the grid's last column) - now gives up on that cell only; (2) a cell took its panel's edge although other cells of its row lie in the same panel (letter squares) - the box edge is used only when the cell is alone in the box on that side; (3) a glyph box hanging 2-3 pt past its filled square put the word in the panel around it (white letters on black squares got no fill) - a filled box holding the word by its middle wins; (4) side paragraphs picked the side by counting lines - now the narrow side; (5) touching join across bands joined overlaid text layers (perception v28) - not where a same-size word overlaps a piece; (6) a numbered callout (other colour) is not a box number.
  Cells past the grid on the 140: 109 in 35 docs -> 23 in 14 docs.
  Fidelity checker (tools/page_fidelity.py): fill test also accepts the box holding the cell by its middle (white letters on black squares were counted as "not filled"); base re-measured with the same checker: base/fid2.json fill_mismatch 19 (old checker 0).
- package 4 (A8 probes): table column claimed by a word's right edge only when half the word is in it (vendor `CHECK DATE:` over P.O.: column_split 13 -> 0); a box edge is not a cell's when another cell inside the box (any row) lies beyond it (carson rate table in a drawn frame: heading pushed to column 0); list markers sharing both edges follow their label's left edge; a date/figure in a box shared by several cells of its line, under a label on the label's left edge, is left-aligned (utah). Values identical: t11_valdiff replay_final vs replay 2783 compared, 0 changed (replay 36 hits, 0 misses).

## Items
ITEM A1: DONE - W-2 boxes are one merged cell each (box number + label one cell, value on the box's bottom rule in its box, `2026` one cell); copies laid out the same (each box one cell in every copy; spans across the 3 side-by-side copies 6/5/5 and 7/7/6 columns); render looked at; 39 columns.
ITEM A2: DONE - bank_us: rounded cards drawn as plain boxes with spacer columns, light banding and row rules drawn, statement dates together (render); border check 30/30 found, 0 missing, 0 extra.
ITEM A3: DONE - neobank: Opening/Closing pills label next to value (solver conflict pass); `Sort code 04-00-72` on one line (render); fidelity 0/0/0; borders 0/0.
ITEM A4: DONE - carson p1: Statement Date and Account Number values next to their labels (render); fidelity 0/0/0 (base 0/2/2).
ITEM A5: DONE - UNM `Document\nType` one wrapped heading cell (render); garcia wrapped label one cell (merge_room).
ITEM A6: DONE - 1098 widget text size from /DA (cap 12); instruction side column left out as paragraph text (both layouts; INCLUDE_PARAGRAPHS off) - render; side zone read on the narrow side.
ITEM A7: DONE - vendor list: Courier New for the mono page font; 4,880.00 not cut (150 dpi crop); PAID AMOUNT and DUE DATE apart (gutter indent); munis/tyler logo text read by OCR kept as header, marked Unverified (cell comment); fidelity 0/0/0 (base 0/0/13).
ITEM A8: NOT DONE - probes all 0/0/0 except W-2 pair_align 1 (`State Wages` / `$51,333.35`: the value is the top of a right-aligned column ending at x 383 with 600.00/50.00/$47,808.35 - right is as printed; the checker's under-pair rule takes a coincidental shared left edge). 140: total 646 -> 575 (same checker). Worse than base: boa/HTR x3 (pair_relation 6->7, column_split 41->44: values inside a panel take the panel's left edge, the label above is outside it), H24B column_split 4->5, acu column_split 4->5.
ITEM A9: NOT DONE - tools/border_check.py on 140: base missing 1296 / extra 6706 -> now 48 / 773 (6831 strokes). Probes missing 0 on all 12; extra 0 on 10, W-2 8 (a line under a cell merged over two rows is written under the merged block, one row low) and utah 3. 3+ synthetic pages per rule (card row, ruled table, grid table, line weight).
ITEM A10: DONE - REGULAR_TABLE_BORDERS (default off) in excel_organized; tests on/off with value identity (3 pages); OPERATIONS.md row.
ITEM F3: NOT DONE - the T9-worse items: H25B back to base (sample test passes), H24B pair_relation 1->0, but H24B column_split 4->5 and boa/HTR/acu still worse than base (see A8).
ITEM F4b: DONE - W-2 As Printed: no cut text (text_cut 0, LibreOffice 0 ###), labels joined with their box numbers, copies the same (see A1); render looked at.
ITEM F6: NOT DONE - saltlake p1 now has no cells past the grid (general solver cause: it stopped at the first unsolvable conflict; 109 -> 25 cells past the grid on the 140), but the page-1 explanation paragraphs are only partly left out: sentences with a coloured word or `boxes: Before-Tax` split into segments, so the shared paragraph rule (structure_geometry._plain) never sees one plain line. Not changed (shared with Regular).
ITEM L1: DONE - photo_carson: LibreOffice check 0 ### and 0 open errors in both layouts (fixed by the fit rules: need-limited merges + second fit pass).

## Finish
- Full backend suite (end): 6503 passed, 2 failed - test_t1_structure_route plan test (fails on base 6b564d7 too) and test_engine_generality comment check (a word in a new comment; fixed after the run, test passes).
- LibreOffice all 140 both layouts: 0 ###, 0 open errors, 0 cut text.
- Position check: dev 99.3% (= T11), heldout 97.3% (= T11).
- Layout snapshot (Regular) base 6b564d7 vs now: 8 of 140 changed (perception: 1098/1099 instruction side column left out as paragraph, W-2 glyph join, boa/HTR 1 cell, smartsheet moved only).
