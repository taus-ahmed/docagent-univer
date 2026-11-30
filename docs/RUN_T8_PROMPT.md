# RUN T8 – layout, false flags, speed (engine only)

You are Opus 5.5 on branch fix/review-fixes in E:\docagent-integration. Do the whole prompt in one go and report once at the end.

## Rules
- First action: save this prompt as docs/RUN_T8_PROMPT.md and commit. Keep docs/RUN_T8_PROGRESS.md updated after every stage.
- One commit per stage. No push, no merge, no PR, no deploy. No real model calls (stub provider and stored answers only).
- Never read .env, never print secrets, never touch Vercel project fluent-z-check. Never run git checkout -- or git restore on files you did not change.
- Memory: run tests in batches (one folder at a time).
- **The named documents are probes, not targets.** Every problem below was seen on one document, but it is a class. Find the general cause, fix the class, never a document. No special case for any file, label, vendor, number or position. Check every fix on the 140 snapshot documents, the 74 test documents and the ~25 scan pages. Report documents changed / better / worse (worse must be none), hand-check every changed cell. Add at least 3 synthetic pages per new rule that are not from the corpus.
- Never invent a value. Never edit an answer key to pass a check. Values must stay 100% as today: add a check that every numeric and text cell value before and after your changes is identical (only position may change).
- Report failures as failures. Say plainly what is not finished or was measured with stand-ins. Simple words.

## Findings from manual testing (jobs 188-191, real downloads)
Values were correct on bank_us, mammoth, carson, vendor list. Problems are structure, flags and speed.

## Stage 1 – grid from tables and forms (As Printed)
Seen: carson As Printed has 33 columns (A–AG), vendor list 737 merges, narrow columns, text lines of different documents on one sheet share one grid and get cut into slivers.
1. One independent grid per document on a sheet (multi-document files): each document gets its own column grid; the sheet is as wide as the widest.
2. Within a document, the grid comes from tables and forms: snap cell edges to the nearest table column edge (tolerance from font size), never merge two columns of one table into one cell, and do not create a grid line for a stray text edge. Compact: about the widest table's column count plus the few extra columns that blocks outside tables really need.
3. Every row of a table uses the table's column spans (header and values), so a header strip and the values below share the same edges. A label/value strip next to a table uses the table's edges when it lines up with them.
4. Widths: no column narrower than needed for its smallest content; no tiny sliver columns.
5. Report columns and merges before and after for all 140 documents. Target: fewer on every document, none more.

## Stage 2 – paragraphs, fill-in worksheets, page furniture
1. Paragraph text (sentences, disclaimers, instructions) and fill-in worksheet blocks (instructions with blank lines) are OFF by default in As Printed and Regular, listed on Layout check as "paragraph text not copied" with where it was. Setting INCLUDE_PARAGRAPHS (default off). When on: one merged, wrapped cell across the document width per paragraph (not one word per cell).
2. Logo/graphic text: when a page-1 header graphic has no text layer, OCR just that region; keep the result as page-1 header text, marked Unverified, never a table cell. Check on every page 1 with an image or vector logo in the top 15%.
3. A header that repeats on every page (account number, holder, "Report generated" style lines) is kept once, at its first place, and listed on Layout check as "repeated on N pages". A table header that repeats at the top of continuation pages is kept once unless the document marks a new table.
4. Separator-only text ("·", "|", "—" between pairs) is never its own cell.

## Stage 3 – header blocks and label/value blocks
1. Statement period: label, start date, end date on one row; the label sits so the dates end on the block's right edge (already decided: label in the column left of the two dates). Same in As Printed and Regular.
2. A date range is two cells in both layouts (job 191 As Printed kept one).
3. A label/value block (summary, closing dates, opening/closing balance): values share one column per block, adjacent to their labels; label-over-value strips keep labels row above values row and share the table's column edges.
4. Regular: no invented headings ("#", "Name"); a heading appears only if printed.
5. No page-break blank row inside a record (an invoice and its check date) or between a group heading and its first row.
6. No glued cells in As Printed: a cell holds one printed unit (not P.O. + date, not paid + due + type + description, not "INV PD ITEM:"). Rule: words separated by a column gap or a font/style change are separate cells.

## Stage 3b – financial statements and statement-like pages (job 192, cash flow / balance sheet / P&L)
Seen: VALUE ERRORS in Regular and label damage in both. Fix the classes below on every document, not on this one.
1. Rows never merge. Regular wrote "Unearned revenue Other" with -1876 / -1925 (printed +1,876 / +1,925, and the next row "Other  -  -" disappeared). A printed line is never joined with the line under it, and a sign is never added: add a check that every number's sign and digits equal one printed token (parentheses = negative, nothing else). Find why a row was joined (probably a tight line gap or a row of dashes) and fix the cause.
2. As Printed: separate printed lines are never one cell with a line break ("Customers / Other Operations", "Collection of principal / Sale of investment securities", "Purchase of property / Making loans", "Profit & Loss Statement / For Period Ending"). One cell with line breaks only when the page itself wraps one sentence/label inside one box. A value belongs to exactly one label line.
3. Spaces inside labels follow the visible gap: lost today in "HireofEquipment", "OfficeSupplies", "Assets -Small" (printed "Assets - Small"), "Liabilitiesand owner'sequity". Insert a space where the gap between two words is more than the usual word gap for that font size (and none where it is a kerning gap). Check every label against the printed word sequence on all 140 documents; report each changed label.
4. Margin tags: short tags in the page margin ("Cre", "Ent", "Pre", "Tot", "Lia", "Ass", "[42]") must not be glued to the label of the row ("Ent Current assets:", "Tot Total assets", "AssAssets"). Put the tag in its own cell (margin column), or if it is printed over/inside the label, keep both words as two cells. Do not delete them; they are printed.
5. Headers over values: a header ("Previous Year", "Current Year") and the amounts under it share one column in Regular. Today Regular has the header in C/E and the values in D/F (and B/C in other blocks, and C/F against D/G). Rule: right-aligned amounts whose right edges line up form one column; a header over them uses that column; the same table uses the same columns on every row; the same value columns are used across the tables of one page when they line up on the page (cash-flow amounts jump between B, C and D today).
6. Dash cells: a printed "-" in an amount column is kept as printed and is never flagged Low or "empty".

## Stage 4 – false flags and false completeness reasons
Seen on carson: 50 "Sits under a different column", 9 "check failed", 17 completeness reasons incl. "26.290.54" glued token and "$3,005.93 in no cell"; DRAFT label on a correct extraction.
1. Find the general causes (print the reason, rule and evidence for each flag on the 140 documents, group by cause).
2. Fix each cause. A flag may only fire when the cell value differs from, or is not in, the printed words; a correct value is never flagged. A token that is two printed tokens glued by the text layer is split by geometry, not reported.
3. Completeness: every printed word is placed, or listed with a reason (furniture, paragraph off, watermark, repeated header). "In no cell" for a value that is in a cell is a bug: find why.
   Also seen on job 192: 17 "Low" flags on correct cells (dash cells, "Investments", "Accrued wages"); 8 "row_sum_mismatch" reasons that sum the rows of one table against totals of other tables (a table's total must be taken from its own total row, within its own block); "3 figures in no cell: (68,000), (269,742), (29,450)" and "5 figures in no cell: 237,526.00…" although those numbers are in cells (parenthesis negatives and totals not matched to their cells). Every one of these is false and must go; the file must not say DRAFT for them.
4. DRAFT label only when at least one real review item exists. Legend counts equal marked cells (keep the existing hard check).
5. Report flags before and after per document, and for every removed flag say why it was false. Keep every flag on a genuinely wrong or unreadable value (utah cut-off "12" must stay flagged).

## Stage 5 – speed (mobile_vendor_list 8 pages took 608 s; carson 6 pages ~3 min)
1. Add timing per stage (ingest, OCR, structure, model calls, render, checks) to the job log and the result JSON (admin-visible, no secrets). Measure all of the above with the stub provider and report where time goes in code you control.
2. Fix non-model waste: repeated work per page that can be done once per document, quadratic loops over words/cells, repeated PDF opens, repeated renders. Report seconds before/after on vendor list, carson, mammoth, bank_us.
3. Model calls (read the code, do not call the model): list how many calls a document makes and why; make independent page calls run in parallel with a cap (setting, default 4); make retries only for a failed or empty table, once, with the reason logged; no call whose result is not used. Estimate the real-model time from call count and say it is an estimate.
4. Correctness first: the output of every document must be identical to before this stage except for timing fields.

## Stage 6 – final runs and report
After your last code change re-run everything: backend suite in batches, frontend tests and type-check, position check (dev and heldout), layout snapshot on 140 documents, contract-and-replay tests, template harness replay, LibreOffice conversion of all 140 in both layouts (count ### and open errors, must stay 0), value-identity check.

Final report, one message: 1. one-paragraph summary; 2. per stage: commit, result, measured with real data or stand-ins; 3. columns/merges/flags/seconds before and after; 4. documents better / worse (worse none); 5. everything failed, skipped, stand-in only or unsure; 6. every key or test change with reason; 7. what the owner should check by hand first, highest risk first. Then stop. Do not push or deploy.
