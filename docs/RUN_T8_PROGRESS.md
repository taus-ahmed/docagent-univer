# RUN T8 progress

Prompt: docs/RUN_T8_PROMPT.md (e2189fa). Branch fix/review-fixes. No push, no merge, no
deploy, no model calls, no environment file read. Engine runs use the dev STUB provider.
Measurements in local_docs/t8/ (tools/t8_measure.py for both layouts on the 140 snapshot
documents, tools/t8_flags.py for the whole engine with the stub).

The named documents of jobs 188-192 were NOT available as job records here (no local copy
of those jobs). Every number below is from the local corpus files, read offline; the real
model's answers for those jobs could not be replayed.

## Stage 1 - grid from tables (As Printed)
- Cause: the T7 grid is the common refinement of EVERY cell edge of the whole file: each
  table of a different shape and every ragged label edge added grid lines; every cell then
  spanned several of them and was merged.
- Fix (backend/engine/as_printed.py `_solve_document`, grid_solver compact mode):
  one grid per document of a file (doc_boundaries); a table's column edges are fixed lines,
  snapped across the document's tables (3 average characters); a table cell covers exactly
  its table columns (header and values share edges); a text edge outside tables makes a
  line only when 3 cells share it (else the conflict pass adds one only when a row needs
  it); never more columns than the T7 grid (guard); no column under 2 characters.
  Writer (excel_as_printed.needs_merge): one line of left/right-aligned text is no longer
  MERGED over the empty cells it runs into (it shows the same); numbers, dates, wraps,
  fills, centred text and multi-line cells still merge. excel_fit.text_overflow now
  follows text across empty cells to the first full one.
- 140 documents: see the final table in the report.

## Stage 2 - paragraphs, worksheets, furniture
- Paragraph runs and the plan's note regions left out of As Printed by default (Regular
  already did), listed "paragraph text not copied (kind; top/middle/bottom of the page;
  INCLUDE_PARAGRAPHS copies it)". INCLUDE_PARAGRAPHS=true: one merged wrapped cell across
  the document per paragraph (both layouts).
- Two columns of prose on one line are prose (structure_geometry.prose_piece).
- Fill-in worksheet BLOCK (2+ lines with `____` and no figure, >= 30% of the block) left
  out and listed; the T4 whole-PAGE skip is removed (it dropped everything else on the page).
- Separator-only pieces (`·`, `|`, `¦`, en/em dash, bullet) never a cell (left out, said).
- A table heading printed again on a continuation page kept once (unless another table
  heading came between).
- NOT done: OCR of a page-1 logo graphic with no text layer (2.2).

## Stage 3 / 3b - header blocks, financial statements
- As Printed: a piece ending in a date range is label | start | end (range mark left out,
  said). Words in another style (bold/size/ink) or, beside a figure, set apart by more than
  2.5 word gaps are separate cells. A capitalised line under a list label is its own cell;
  a drawn box holds one cell only when its lines continue one label/sentence.
- No page-break blank row when a table carries on to the next page.
- Regular: no invented `#` / `Name` headings.
- Rows never merge: a nil-dash row (`Other  -  -`) is a row line (it was read as text
  continuing the row above: "Unearned revenue Other", "1,876.00 -" typed as -1876).
- A section label with a colon followed by 2+ column headings heads the figures below.
- Regular label/value blocks: a figure anchors by its RIGHT edge (right-aligned amounts
  share one column).
- Perception v10: a space where the printed gap is >= 0.12 of the size (was 0.15) and 3x
  the word's other gaps, never between two digits; white (invisible) text never glued to
  printed text; Regular puts a leading white tag in its own margin column.
- NOT done: one value column ACROSS the separate blocks of a page in Regular (cash-flow
  amounts still sit in B/C/D by block).

## Stage 4 - false flags (stand-ins only)
- Found and fixed by class (with the stub's answers; the real jobs' flags could not be
  reproduced): stacked figures glued into one token by conservation `_beside`
  (`26.29` over `0.54` -> `26.290.54`); row sums compared with totals of OTHER blocks
  (now the total line right after the table's own last row); an empty slot's "amount
  printed near this label" taken from a line that only shares a word with the label
  (`Total current assets` for `Current assets`); a nil dash in a money field flagged.
- DRAFT already follows `review.unsettled` (a real open item); not changed.

## Stage 5 - speed
- Timings per stage in every result (`extracted_data["timings"]`) and one TIMING log line.
- One shared pdfplumber parse per file (engine/pdf_cache.py): the file was parsed 5 times.
- PAGE_CALL_CONCURRENCY default 3 -> 4; a page retry is logged with its reason.
- Output identical with the shared parse on and off (digest of the result minus timings)
  on carson, vendor list, mammoth, bank_us.

## Stage 6 - final runs (after ada04c1 and one comment rewording)
The terminal closed during stage 6. The uncommitted change found after it was the
stage 3b white-tag fix (white text on a filled box is printed). The final position check
then showed a regression (boa 100 -> 25 %, long_digital headers 96 -> 61 %). Two causes,
found by switching each T8 rule off in turn, fixed in ada04c1: the figure guard kept digit
groups printed apart as one word (perception v12 narrows it to `%` and currency signs),
and white text was cut as a "tag" where the page prints it (only a short white tag with
letters is cut now).

- Backend suite in batches (local_docs/t8/suite_final.txt): acceptance 79, contract 3,
  http 1020, top-level 254 files all passed (16+1+1+1 xfailed, 1 skipped, 1 deselected as
  before). One failure on the way: an engine comment used a word from a test document;
  reworded, file re-run green.
- Frontend: 104/104 tests, type-check clean.
- Position check: dev 99.3 % / heldout 97.3 % (= T7b).
- Layout snapshot, 140 documents (local_docs/t8/final.json, final_diff.txt):
  As Printed columns 2,381 -> 1,432; merges 21,112 -> 6,424; columns under 3 chars 69 -> 1.
  Fewer columns on 136 documents, same on 4, more on none; fewer merges on all 140.
  carson 35 -> 19 columns, 599 -> 267 merges; vendor list 22 -> 16, 737 -> 303;
  mammoth 9 -> 5, 104 -> 0; bank_us 12 -> 8, 40 -> 10; bancofcal 16 -> 7, 202 -> 34.
- Value identity: As Printed identical in printed characters and figures on all 140.
  Regular: no figure lost, changed or gained. 15 documents GAIN printed words (every gained
  word is printed on its page): pages the old T4 rule skipped whole are now laid out, and
  margin tags got their own cell. mobile_vendor_list loses only the invented `#` / `Name`.
- LibreOffice, 140 x 2: 0 open errors; As Printed 0 `###`; Regular 3 hits, all in boa /
  HTR-043235 (the same document 3 times): two printed `#` characters side by side in
  shrunk cells of a shredded page; computed number-width check 0 on those files.
- Template harness replay 98.7 %, defect 0.0 %, 0 misses. No-template replay: cache miss
  on EXP-2024-0081, the same key on the pre-T8 code (not caused by T8).
- Flags (stub, before -> after): carson 6 -> 5, utah_paystub_2 4 -> 3, bancofcal 6 -> 0,
  vendor list 1 -> 1, mammoth 0, bank_us 0. Removed: "amount printed near this label" for
  a total line or a line that does not print the label. utah's cut-off `12` still reported.
- Seconds (stub, whole engine, before -> after): carson 8.2 -> 5.5, vendor list 10.6 ->
  6.3, mammoth 4.8 -> 3.9, bank_us 3.8 -> 3.4.

## Not done / stand-ins only
- Stage 4 was found and fixed with STAND-INS only (stub answers on the local files); the
  real model's flags from jobs 188-192 could not be reproduced here.
- Regular: one value column ACROSS the separate blocks of a page (cash-flow amounts still
  in B/C/D by block).
- 2.2 OCR of a page-1 header graphic with no text layer: not done.
- Fields call inside the page-call pool: not done (estimate only, docs/RUN_T8_MODEL_CALLS.md).
- bancofcal: one white tag (`Lia`) lands after its label instead of the margin column.
