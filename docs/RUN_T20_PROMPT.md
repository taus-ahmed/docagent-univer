# RUN T20: Layout first, then correctness - general engine fixes for Organized and As Printed

You are working on DocAgent in this repo (E:\docagent-integration). Read this whole file, then work through the phases in order.
Resume rule: if docs\T20_PROGRESS.md exists, read it first and continue from the first phase not marked DONE. ONE PHASE PER RUN: do that phase, append to the progress file (phase, what changed, numbers, minutes, commit hash, what is left), commit locally, then STOP. Do not start the next phase in the same run.
Finish rule: when every phase is DONE or FAILED (with evidence), write docs\T20_REPORT.md, then create docs\T20_ALL_DONE.txt. Never create that file earlier.

## Why this run exists (owner, in plain words)
The owner ran real documents (bank and card statements, payslips, W-2s, 1099s, cheques, financial statements, an invoice list, scans) and read the Organized and As Printed downloads by eye against the PDFs. The faults are CLASSES of fault in the engine's logic: too many columns, numbers inside merged cells, wrong alignment, wrapped one-liners, values dropped without a word, words that are not on the page. His order: "We are not making changes for these documents. We make them so that documents anywhere in the world come out right. We use these documents only to check." Next month the owner uploads bank statements and forms nobody has seen, and they must come out right with no code change.
His order of work: LAYOUT first (columns, rows, alignment, look), then CORRECTNESS (types, nothing dropped or invented, flags). After both are built, verify layout, then verify correctness, on the documents that showed the faults.

## The principle (read it twice)
1. Fix the LOGIC. Every rule is stated as a property of ANY page: geometry (edges, gaps, vertical overlap), font flags, fills and lines, text-layer presence, character classes, repetition, arithmetic. Never a document name, form number, company, vendor, label word list, column letter, row number or expected file. tools\no_probe_names.py must pass before every commit.
2. The owner's documents are a YARDSTICK, not a target. They are used in exactly two places: (a) to reproduce a fault and write down its CLASS and cause in code; (b) in Phases 9 and 10 to verify that the rule holds. No expected-output file is stored for them and no test asserts their cell values. Tests assert PROPERTIES over EVERY real document on disk.
3. A rule that improves one document and worsens another is not a fix. The ratchet (Phase 0) must not go down anywhere.
4. Scans and digital files go through the same rules. Scan-only code is allowed only for noise in what OCR hands over (a confusable character, low confidence, jitter in box edges), stated as a property of the reading, and tested on digital files to prove it changes nothing there.

## Which downloads change (Rules A and B)
- ORGANIZED and AS PRINTED (user-facing): change only where a phase names it. Every difference against the golden snapshot is listed and explained (RULE B).
- TEMPLATE DOWNLOAD (user-facing "download with the template"): RULE A, byte-for-byte identical in every cell value, flag, comment, colour and sheet list. Do not add a sheet to it. Prove it with tools\golden_diff.py.
- DOWNLOAD EXCEL WITHOUT TEMPLATE (internal, used by the owner and team, not offered to users): unchanged except TWO named changes: (1) column widths (Phase 3), (2) a Layout check sheet that names unread pages and printed values that are not in the file, also for a one-document job (Phase 6). Nothing else.
- A job with ONE document and every page ticked: Organized and As Printed change only through the rules of the phases; the one-sheet / own-sheet switch behaves as T19 made it.

## Standing rules (never break)
- Branch `t20/fidelity`. Start it from the HEAD of `t19/pages-and-one-sheet` (commit 4488973 must be HEAD or an ancestor: `git merge-base --is-ancestor 4488973 HEAD`). One commit group per phase. NEVER push, merge, open PRs or deploy. NEVER touch main. Never change Railway or Vercel settings.
- Never open or print .env or key files. Use the app's settings loader. Never write a key to a file or log.
- Do not commit backend/engine/page_model.py line-ending-only changes, tests/reports/latest*, docs\t17_gemini_ledger.csv changes, large binaries.
- Correct values are never flagged. Wrong values are never written silently. Garbage is never written as a value: a text that cannot be trusted is left EMPTY and flagged with a plain reason.
- Old saved templates and old jobs keep working. A database change needs an alembic migration and a line in docs\DEPLOY_NOTES.md (none is expected).
- Gemini spend: hard cap USD 1.00, ledger docs\t20_gemini_ledger.csv with the model name the API REPORTS. Organized and As Printed use no model; the Download Excel answers come from the response cache. If credit is refused, continue.
- This run touches NO frontend and needs no Docker, no browser, no vitest and no npm install. If a command is refused by the permission rules, do not retry variants: write it under NEEDS OWNER in the progress file and go on. Write helper scripts as files under tools\ and run them by path; do not use inline `python -c`.
- Do not wait for GitHub CI. PowerShell 5.1 is the owner's shell: every command you write for him must work in it.
- If a phase fails its gate after 3 honest attempts, mark FAILED with evidence and move on. Never fake a pass. Never write "improved" or "100%" without a before/after and the size of the set.
- Follow CLAUDE.md and the docs it links. Update docs\HOW_DOCAGENT_WORKS.md, docs\HOW_LAYOUT_ENGINE_WORKS.md and docs\DEPLOY_NOTES.md for what you change.

## How to run efficiently (owner's order, and the usage window)
The owner's plan has a 5-hour usage window. Runs that burn it in an hour are a failure of this run.
- NEVER run the full backend suite per phase. Per phase run only: (1) the tests that cover the files you changed, (2) tools\golden_diff.py on the documents the phase touches. The FULL backend suite runs ONCE, in Phase 11 (about 64 minutes).
- Use what T19 already produced as the baseline (docs\t19_golden, E:\t18\g_6 if readable, docs\t18_golden). Build new outputs only where none exist. Do not regenerate what exists. Do NOT generate documents; do not download anything.
- Keep context small: grep before you read; read the part of a file you need, not the whole file; never print a workbook dump longer than 40 lines; write scripts that print COUNTS and the few worst cases. Keep progress notes short (a phase entry fits in 15 lines).
- If a phase passes 2 hours, stop it, record what is left under NEEDS OWNER, mark it PARTIAL, and stop the run so the loop starts a fresh one.

## Inputs
- docs\T19_REPORT.md, docs\T19_PROGRESS.md, docs\T18_REPORT.md. Verify numbers you rely on by re-running.
- docs\t20_input\T20_FINDINGS.md: the owner's findings F1 to F25 (class, symptom, evidence, rule). EVERY item is top priority: reproduce it, write the cause in the code, fix it in the matching phase, report any you cannot reproduce.
- docs\T17_OWNER_FINDINGS.md: lines starting `T20:` are new owner lines; re-read at the start of every phase.
- The VERIFICATION SET: docs\t20_input\verify\ (job 269 to 274 downloads) and docs\t19_input\Tests3 (jobs 237 to 263 downloads), with the source PDFs (the owner's 27, the repo's tests\fixtures\acceptance\source_docs, F:\2.0 Testing if present). These are VERIFY-ONLY inputs (principle 2).
- The existing page-fidelity ratchet in the tests, tools\blindset, tools\precheck.py, tools\no_probe_names.py, tools\golden_diff.py.

---

## PHASE 0 - Pre-flight, golden snapshot, the CHECKER, the split
1. Settings loader works (do not print the key); branch rule above; `git status` recorded. Do not run the full suites.
2. GOLDEN SNAPSHOT: the T19 outputs for every document they cover (docs\t19_golden); build new ones only for documents not covered. Store under docs\t20_golden (commit only the manifest with hashes). Extend tools\golden_diff.py to print per-sheet column count, merged-range count and merged-number count. Self-diff must be zero.
3. THE CHECKER: write tools\fidelity_check.py and backend\engine\fidelity_invariants.py. For ANY pair (source document, Organized or As Printed workbook) it measures these invariants from the page itself (text layer, glyph boxes, image regions, fonts, fills, lines; for scans the OCR words and confidence), with no knowledge of the document type:
   - I1 COVERAGE: per page, the share of page text that is in a cell, or listed on Layout check with a reason, or flagged. A page with picture or drawn regions and almost no text is a breach.
   - I2 DISPLAY EQUALS PRINT: for every number and date cell, the text Excel would show (apply the number format) equals the printed token (spaces aside).
   - I3 NO INVENTED WORDS: every word of a text cell exists on the page. System words only from one short fixed list in one place; never extended from test files.
   - I4 COLUMN BUDGET: used columns against the page's clustered left and right edges.
   - I5 SAME LINE, SAME ROW: items on one printed line (vertical overlap) share one row in As Printed; in Organized a value is not more than one row from its label unless the page has a gap.
   - I6 STYLE: bold, fills, coloured numbers against the page's font flags and fills; font size within +-25%; row height against line height.
   - I7 NO JUNK: scan cells whose text is not word- or number-shaped (character classes) and not flagged.
   - I8 FLAG SANITY: a flagged cell that is a label; a Low flag on text that two independent readings agree on; a total check that compares anything but the table with the total printed in the same column below or beside it.
   - I9 NO SILENT PAGE: the Legend never says "No value needs review" for a page that I1 marks unread.
   - I10 NO FURNITURE AS VALUE: no cell inside a logo, chart, markup or repeated-furniture region.
   - I11 NO NUMBER IN A MERGED CELL: no merged range whose first cell is a number or a date. Limit 0.
   - I12 ALIGNMENT CONSISTENCY: within one column of one block, numbers share one alignment (right), text cells share one (left), table dates are left; centre only for a title/heading that the page centres over a span.
   - I13 INDENT BASE: in every block of label cells the shallowest label has indent 0.
   - I14 ONE LINE STAYS ONE LINE: a cell with wrap on whose text is one line on the page is a breach.
   - I15 TYPES: a text cell that reads as a quantity or a date (decimals, separators, sign, brackets, % or a date shape) is a breach, except identifier-shaped values (fixed-length digit strings without separators or decimals, repeated down a column). A property test, not a word list.
   - I16 WIDTHS: every used column of every sheet has a width; no text is cut by a non-empty right neighbour (wrap cells excepted).
   - I17 CROSS-DOWNLOAD AGREEMENT: Organized and As Printed of the same document carry the same values (same multiset of numbers and words), the same number of amount levels, and column counts within a stated ratio.
   - I18 COLUMN CEILING: used columns per block <= label levels + amount levels (blocks side by side count separately).
   - I19 PRINTED VALUE PRESENT: every amount token printed on a selected page (text layer or OCR; percent allowed as a fraction) is in the workbook or listed with a reason.
   The checker prints one table per file and one score per invariant, and exits non-zero on a breach above the limits. Limits are set from the first run on the DEV set, written in the progress file, and never loosened.
4. THE TEST SET IS REAL DOCUMENTS. Collect every real document on disk (the owner's 27, the repo's source_docs, tests\test_pdfs\round2, DOCAGENT_TESTDOCS, F:\2.0 Testing, the scan and phone-photo versions made from them with the existing scan tool). Do not use generator output as proof.
   SPLIT: the owner's documents and every document of the verification set are ALWAYS on the DEV side. The remaining real documents are split by a fixed rule: sort by the hash of the file name; first 60% DEV, last 40% HELD OUT. A scan or photo goes with the document it was made from; a layout family stays on one side. Never open, score or look at held-out outputs until Phase 11; record only count and file hashes. If fewer than 10 real documents remain for the held-out side, say so plainly; do not move owner documents to it.
   Tiny hand-made probes are allowed ONLY as unit tests of one detector inside the checker, never as proof that a fix is general.
5. Run the checker on the verification set and on the DEV set. Record the baseline per invariant. Every class of fault in T20_FINDINGS.md must be detected by at least one invariant on the owner's outputs (the verification examples listed there); if a class is not detected, improve the checker first and say so.
6. RATCHET: tests\test_fidelity_invariants.py runs the checker over a small fixed subset of the DEV set in the normal suite and fails if any invariant gets worse than its recorded value. Tighten after every phase.
Gate: golden snapshot self-diff zero; checker runs on the verification set and the DEV set; all classes detected on the baseline; ratchet test exists and passes.

# PART 1 - LAYOUT (Organized and As Printed)

## PHASE 1 - Columns and merges (findings F1, F9, F10, F11, F24)
Faults to remove: a margin or an indent becomes an extra column; one printed column of amounts is split over several columns because numbers are grouped by their LEFT edge although they are right-aligned, and merged cells then patch the split (more than half of a scan's merged cells held numbers; a statement used 9 columns where 4 were needed; a scan used 17); Organized folds two amount levels into one column.
1. Find where columns are made in the code (as_printed.py, organized_layout.py, excel_organized.py, page_model.py and what they call). Write the cause in 5 lines in the progress file before changing anything.
2. Edge type decides the column. Numbers and money align by their RIGHT edge (or decimal point); text by its LEFT edge; text centred over a span only counts as centred when at least three rows share that centre and neither edge.
3. Cluster the edges one-dimensionally with a tolerance taken from the page itself: a fraction of the median character width of the rows involved (never a fixed number of points). Edges closer than that are ONE edge: an indent step, a margin and a jittery scan box are not columns. On scans, derive the tolerance also from the measured jitter of edges that repeat on the page.
4. A column must earn its place: support = distinct rows aligned there (at least 2), or a vertical line or fill boundary separates it. A cluster without support folds into its nearest neighbour provided NO row has content in both (if some row does, it is a real column). Folding moves a cell sideways; it never moves, drops or rewrites text.
5. Work per BLOCK (a run of rows that belong together; a table, a form panel, a stacked statement), then join the blocks into the page grid with the fewest columns that keep every block intact. Ceiling per block: label levels + amount levels (side-by-side blocks count separately). A value that straddles two columns on the page is ONE cell, in the column holding the edge that belongs to its type. NEVER merge cells to cover a number or a date (I11 = 0). Merges remain only for a title or heading that the page itself spans over several column clusters.
6. ORGANIZED: keeps the page's amount levels as separate columns (the inner column of sub-item amounts and the outer column of totals are two columns), and the same number of amount levels as As Printed (I17). Where Organized already finds the right grid, As Printed uses the SAME column-finding code for the same page; share the function, do not keep two.
7. Tests (properties over EVERY real document): jitter test (shift every text item of a real page sideways by less than the tolerance: the grid is identical); I11 = 0; I18; I17; the column-count ratchet. Record before/after column counts per document.
Gate: I4, I11, I17, I18 zero breaches on the DEV set; no document gets more columns than before; every document whose column count changed is listed with before and after; template download and Download Excel golden diff zero.

## PHASE 2 - Rows and order (findings F2, F7)
Faults to remove: a small label next to a large title lands in its own row above it; two texts on one printed line land on different rows (different font size, different baseline); an amount lands one row below its label when the line has a rule; a field printed on a record's second line is put at the far right.
1. Row membership by VERTICAL OVERLAP: two items share a row when their vertical extents overlap by at least half of the smaller height, or the centre of one lies inside the other; the tallest item sets the row height. Font size and baseline offset never split a printed line. A rule or double underline under a total does not move its amount to the next row.
2. A field printed on a continuation line of a record (label and value on the second line of a repeating record) becomes a column placed by its HORIZONTAL position among the columns of the record's main line: immediately after the nearest column to the left of the field's start. Its heading comes from its label. Every record of the repeating group gets it in the same column. Group headings printed above records stay leading columns as today.
3. A multi-line block (name and address, employer and address, a title over several lines) is one block in reading order. A label's box number sits on the label's first line. A value sits in the row of its label's first line (As Printed: exactly where printed; Organized: same row unless the page has a gap). A two-line label is ONE cell with a line break, never two cells in two rows.
4. Two tables side by side stay two tables. Several copies of one form on a page are a grid whose columns are the form's own columns repeated; I4 holds.
5. Subtotal and total rows are recognised by position and the column they sum (never by words) and get a distinct style (bold, top border); their label cell keeps the printed label.
Gate: I5 zero breaches on the DEV set; property test: in every repeating group the column order follows page position (non-decreasing x of field starts, except items on another line placed by rule 2); ratchet not worse; template download and Download Excel golden diff zero.

## PHASE 3 - Alignment, indent, wrap, widths (findings F3, F4, F5, F12, F18, F19)
Faults to remove: amounts centred or left-aligned among right-aligned ones; labels centred or indented among left-aligned ones; first-level labels start far from the left (the whole offset from the page margin written as indent); one-line texts wrapped into two lines; Download Excel with no column widths.
1. ALIGNMENT PER COLUMN PER BLOCK, from edges: numbers right (on the shared right edge), text left, table dates left (explicit left on a real date cell). No cell gets centre or an indent as a fallback for an unexplained offset; the offset is dropped. Centre only for a title or heading that the page centres over a span. In AS PRINTED a page-centred title keeps its look using Excel's centre-across-selection (alignment centerContinuous on the span, no merge, the text stays in its first cell and is editable). In ORGANIZED titles are left. Dates in a header area (not in a table column) follow the page.
2. INDENT: levels come from distinct left edges inside a block of label cells. The shallowest level has indent 0. Deeper levels keep the page's own step (as today). An indent is written only when at least two cells of the block share it. Excel's indent setting stays allowed; leading spaces never.
3. WRAP: switched on only where the page shows that text on more than one line. A one-line text stays one line: if its column is narrower, widen the column (cap 100 characters), or let it overflow when the right neighbour is empty.
4. WIDTHS: every used column of every sheet (As Printed, Organized, Layout check, Legend, and DOWNLOAD EXCEL WITHOUT TEMPLATE, named change) gets a width that fits its longest non-wrapped content, minimum 8, cap 100. No text is cut by a non-empty neighbour (I16). The template download is not touched.
5. IDENTIFIERS: identifier-shaped digit strings (property test of I15) stay text, left-aligned, and Excel's "number stored as text" marker is suppressed for them (ignored-errors on those ranges).
Gate: I12, I13, I14, I16 zero breaches on the DEV set; every changed output listed; template download golden diff zero; Download Excel differs only in widths.

## PHASE 4 - How it looks (finding G2)
1. Bold, italic, underline and font colour follow the source font flags per cell. Fills of bars and boxes follow the page's fill. Red or coloured negatives keep their colour in Organized as well as As Printed.
2. Font size follows the page's size, rounded to the nearest Excel size, never more than +-25% from the page. Row height follows the page's line height and wraps only where rule 3 of Phase 3 allows.
3. No underline, border or line segment that is not drawn on the page (a drawn annotation box is a markup region, not a border to copy).
Gate: I6 zero breaches on the DEV set; template download and Download Excel golden diff zero (Download Excel only the Phase 3 widths).

# PART 2 - CORRECTNESS

## PHASE 5 - Types and shown text (findings F8, F13, F17, F21)
1. THE SHOWN TEXT decides. For a form field take the displayed text from the field's appearance; if only a raw value exists, format it like the other cells of the same box type on the page; if unknown, keep the raw text. (I2 = 0.)
2. REAL TYPES: a token that reads as a quantity (digits with decimals, thousands separator, sign, brackets, currency or percent) is stored as a NUMBER with a number format that shows it exactly as printed (symbol, separator, decimals, position, trailing minus, brackets). A percent is a fraction with a percent format showing the printed decimals. A date is a real date value with a format that shows it as printed (a range "a - b" is two date cells with the dash kept between them, or one text cell, the same on every document). A figure printed with two notations keeps each.
3. A LONE DASH in an amount column stays the dash as text, right-aligned like the amounts. It is never stored as 0. Arithmetic checks may treat it as zero without storing it.
4. IDENTIFIERS (I15 property) stay text.
5. CHECKBOXES: an empty box is an EMPTY cell; a checked box is the font's check-mark symbol; no word is added that the page does not print (never "not checked", never "VOID:" in front of a label).
6. NEVER JOIN SEPARATE FACTS in one cell with a separator. Separate boxes, separate x clusters or a gap wider than the line's own typical gap are separate cells. A name stays apart from its address; vertical or rotated text is one run, never one cell per letter. Words are joined only when the page has no gap between them.
7. Same code for digital and scans (a scan only differs in the reading).
Gate: I2, I3, I15 zero breaches on the DEV set including scans and fillable forms; zero "not checked" strings; Download Excel and template golden diff zero.

## PHASE 6 - Nothing silently dropped or invented (findings F15, F20, F22, F23, F25)
1. PER-REGION READING: text layer where there is one; where a page or region has little or no text layer but drawn glyph shapes or a picture, read that region with the same OCR reader as scans (same resolution and memory rules). A region that cannot be read is written as nothing, listed on Layout check, and put on the Legend as a completeness reason. "No value needs review" appears only when I9 holds.
2. NOT CONTENT, decided by properties: text inside a logo or picture region; letter-spaced text (single characters at regular gaps) kept as ONE word or marked furniture, never three spaced variants; chart text; annotation shapes and their callouts; repeated page furniture including a header repeated in the middle of a table; watermarks. These are never values; markup and chart text are listed on Layout check with the reason. Printed key and legal paragraphs stay in As Printed as plain text at their position and stay out of Organized figure columns. A heading and its body are kept together or both listed.
3. COMPLETENESS CHECK (I19, I1), at the end of every job, without a model call: compare the amount tokens and words of the selected pages (text layer or OCR) with what the workbook holds. Any printed value that is not in the file is listed on the Layout check ("3 values printed on page 1 are not in this file: ..."), never silently. This applies to Organized, As Printed and DOWNLOAD EXCEL WITHOUT TEMPLATE. It does not apply to the template download (no sheet is added there). A table written with headings and no rows is never written without such a note.
4. UNREAD PAGES are named in the Layout check of every download that has one, and in DOWNLOAD EXCEL WITHOUT TEMPLATE even for a one-document job (named change: it gets a small Layout check sheet).
5. SCAN NOISE: a scan cell whose text is not shaped like a word or number, or on which the two readings disagree beyond a small edit distance, is NOT written: the cell stays empty and is flagged amber with a plain reason, and the position is kept so the layout stays. A label that differs from the other reading only by a diacritic or a confusable character is resolved by the better reading. A confusable sign ("=" read as a similar sign) is fixed, not flagged.
Gate: I1, I3, I7, I9, I10, I19 zero breaches on the DEV set; on the scans no junk word is in a cell; template download golden diff zero; Download Excel differs only in widths and the Layout check sheet.

## PHASE 7 - Flags and warnings (finding F14)
1. A label or heading is never marked as a value; a correct value is never marked Low; if two independent readings agree on the text, a failing check must point at the right table and cell or say nothing.
2. Every row-sum and total check compares a table with the total printed in the same column below or beside THAT table, using the TRUE numeric values (a dash counts as zero in the check only). When the match is uncertain say so in the plain reason and do not mark the cell.
3. Every flag shows a readable reason.
Gate: I8 zero breaches on the DEV set; the number of flags on correct values is 0 on the DEV set where two readings agree; Download Excel flags not touched.

## PHASE 8 - Template leftovers (finding H; time-box 1 hour, skip what does not fit)
1. A template imported from a filled file keeps the source column order (it follows the fixes of Phase 2); fill cells of footer labels sit in one consistent column where the page has them in one.
2. A filled file's own instruction text lines (printed notes that are not data) and a small filled form with few cells are recognised by general properties (repetition across rows, position, classifier), not by words.
Gate: tests of the template import still pass; the T19 import check does not get worse.

# PART 3 - VERIFY (no new features; fix only a rule that fails, in a general way)

## PHASE 9 - LAYOUT VERIFICATION
1. For every layout rule (Phases 1 to 4) run its property test over EVERY real document (DEV) and print before and after counts: columns per sheet, merged ranges holding numbers, numbers not right-aligned, text not left-aligned, blocks whose shallowest label is indented, one-line texts wrapped, sheets without widths, I4/I5/I6/I11 to I18.
2. Then print the verification examples of T20_FINDINGS.md: for each, the measured property before and after (for example "columns used: 9 to N, ceiling M", "merged numbers: 8 to 0"). These examples VERIFY; they are not expected files. If a rule fails on an example, find the general cause, fix it generally, re-run ALL rule tests, and re-print.
Gate: every layout invariant has 0 breaches on the DEV set; every verification example meets its property or is listed with its cause under "not fixed".

## PHASE 10 - CORRECTNESS VERIFICATION
1. Same for Phases 5 to 8: coverage of printed amounts over all real documents with a text layer (tools\coverage_check.py, a script that prints counts and the worst cases), text dates, numeric text, "not checked", joined facts, invented words, junk, flags on correct values, unread pages named.
2. Print the verification examples of T20_FINDINGS.md (silent drops, invented words, scan noise, wrong flags, text dates) with before and after, same rule as Phase 9.
Gate: I1 to I3, I7 to I10, I15, I19 zero breaches on the DEV set; verification examples meet their property or are listed with their cause.

## PHASE 11 - Self-check on every job, hold-out, full suites, report
1. SELF-CHECK AT RUNTIME: at the end of every job run the cheap invariants (I1, I2, I3, I9, I11, I15, I19) on the workbooks just built, with no model and no extra reading (budget under 1 s per 10 pages). Any breach is written on the Legend sheet in plain words ("1 page could not be read", "3 numbers may not be shown as printed") and listed on the Layout check. It never raises an error and never changes a value. The template download is not changed. Test: a deliberately broken workbook triggers the message.
2. HOLD-OUT: open the held-out documents now, once. Run the checker on Organized and As Printed and report per invariant the breaches before (baseline code) and after. A breach that the DEV set did not show is a gap in generality: report its cause, fix it in a general way, and do not use the held-out documents again as proof.
3. Golden diffs: template download zero differences; Download Excel only the named changes; list every Organized and As Printed difference by class and phase.
4. Re-read docs\T17_OWNER_FINDINGS.md and T20_FINDINGS.md: every item is fixed (with the test that proves it) or reported as not reproducible with what you tried.
5. Run the FULL backend suite once. Fix failures; re-run only the failing tests; run the full suite a second time only if you changed code outside those tests. Known failures are in docs\T19_REPORT.md.
6. Write docs\T20_REPORT.md: per class the cause found, the general rule, before and after per invariant on DEV and HELD OUT, the verification examples table, the faults not fixed and why, the checker limits, NEEDS OWNER, and what to look at by eye next. Plain language, short.
7. Update the three docs named in the standing rules.
Gate: self-check exists and is tested; held-out breaches at or below the DEV limits (or reported as gaps and fixed); golden diffs as above; full backend suite passes except named pre-existing failures; report written.

## What to hand back to the owner
- docs\T20_REPORT.md (plain language).
- The command to check any new document: `python tools\fidelity_check.py <source file> <workbook>`, with a one-line PowerShell example.
- A short list to test by eye on staging after the deploy: one document of each of three types, one scan, one document with a picture page, one fillable form, a scan and a digital file in one job, a 6-page file with pages ticked, and each of the three downloads of one bank statement.
