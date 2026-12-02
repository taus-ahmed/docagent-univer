# RUN T13 progress

Gate: `python tools/t11_gate.py --ids W1,R6,F6b,A8b,A9b,W2,W3,W4,W5,W6`

## Step 0
- key present; local_docs present (DocAgent_testdocs, job_records, t11, t5, t7b, templates xlsx).
- Base commit 383c1fd. page_model.py "modified" = line endings only.

## Work log
- Package 1 (W1, R6, F6b, A8b):
  - W1 check: tools/lo_check.py `clipped_text` reads each glyph's clip path in the LibreOffice PDF (pdfminer): less than 80% of a glyph inside its cell's clip = cut. A cell printed across a page break (top on one page, bottom on the next) is listed as `page_split`, not cut. The Layout check sheet is converted and checked too. T12-end PDFs with the new check: As Printed 74 cuts in 32 docs, Regular 40 in 31 docs (check sheet not converted then).
  - W1 fix (excel_fit): `fit_heights` - row height from the greedy word-wrap line count in the cell's merged width (Helvetica/Arial widths, `units*7+5` px columns), x 1.17 x font size + 2 pt, shared over a merge's rows, never lowered; a wrapped cell narrower than its longest word is widened to it (no `Gros s Sale s`); `text_need` measures text by printed width (capitals: `PAYER'S/BORROWER'S TIN` was reported to fit by character count and was cut by its neighbour); Layout check sheet columns sized and wrapped (`fit_check_sheet`, both layouts); a merge over several rows that would cross a page break starts the next page (`keep_merges_on_page`, manual break).
  - R6 (Regular): table cells that are numbers/dates in a column not printed right are written left; a table heading is aligned as printed against its column (`_head_align`: left when it starts where the entries start, right when it ends where a right-aligned column ends, else centred as before); a date with no printed alignment is written left (fields: `2024-02-02 | Valid Through:`). Glued date+text cells on the 140 (Regular, script /e/docagent_t13/glued.py): 622 in 25 docs -> 0. Carson Regular headers kept (Date, Description, Debits, Credits, Balance on page 1; later pages are continuations, heading kept once by the owner's rule).
  - F6b (structure_geometry, shared by both layouts): `_sentence_line` - one piece, no widget, not all bold, 6+ words, 40% lowercase (a third for a line continuing a paragraph), every colon a sentence colon (4+ words before it, 2 of the 4 nearest lowercase, no figure within 3 words after it: `this month: 4.116¢` and `envelope to: ENGIE Resources, 1360` stay fields); a sentence with a figure continues a paragraph only between two of its lines. Snapshot 140 vs T12 end: 12 docs changed - every removed cell is sentence text (saltlake p1 paragraphs, AUD opinion paragraphs, isu/ou explanation bullets, gallatin terms, SampleBill unchanged after the figure guard, idaho instruction line); no value, label or table cell lost (cell lists checked by snapshot_detail).
  - A8b: (1) a cell in a drawn box does not take the box's LEFT edge when a cell directly over/under it outside the box shares its printed left edge (`_paired_outside`); the right-edge half was tried and dropped (it made boa/HTR +1). (2) a table heading with ONE record under it is aligned with it when the figure is printed on the heading's edge. Checker (tools/page_fidelity.py) pair_align: a value topping a column of 2+ figures on one right edge is right-aligned as printed (diff: /e/docagent_t13/checker_A8b.diff; synthetic page test fails under the old checker, passes under the new; a lone misaligned value is still counted).
  - Tests: tests/test_t13_layout.py (49, synthetic); tests of the changed modules 619 passed, 3 skipped.

## Items
