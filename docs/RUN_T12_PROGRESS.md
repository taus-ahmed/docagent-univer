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
