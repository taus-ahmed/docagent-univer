# RUN T15: general layout rules, a document-quality audit, and a regression gate

You are working in the DocAgent repo (E:\docagent-integration, branch fix/review-fixes). The owner (Tauseef) tested 16 workbooks from 8 jobs by hand. The extracted VALUES are right. The LAYOUT is not good enough for clients. This run fixes the layout causes as GENERAL rules and builds an audit tool that finds the same defects on any new document without a human.

Read this whole file first. Then work item by item. This file and docs/RUN_T15_PROGRESS.md are the only source of truth. Do not rely on chat memory.

## 0. Rules (break none)

SAFETY
- Never read .env or any key file. Never print or paste secrets. Never use git worktree, junctions, symlinks, `--force`, `reset --hard`, `clean -fd`, or recursive deletes. The owner deletes his own files.
- Commit locally on fix/review-fixes after each finished item. Do NOT push. Do NOT touch main. No deploy. No PR.
- Do not commit: t15_loop.ps1, t15_run_*.log, t15_outputs/, tests/reports/latest*, `t11_gate.py --ids ...` junk file in the repo root. Do not touch backend/engine/page_model.py line endings.
- Never change the PDFium lock (backend/engine/pdfium_lock.py). All PDF rendering stays behind it.
- Do not change DB, storage, or auth. Do not work on the frontend.

SPEND AND SPEED
- Gemini total cap for this run: 4 USD. Use the replay harness for everything that is already recorded. Make a live model call only when the replay cache has no answer. Log every live call count in the progress file.
- Keep token use low: read files with offset and limit, grep before reading, never print a whole workbook or a whole test log (use `-q`, `-x`, `| tail -40`). Prefer the audit tool's summary tables.
- Run only the tests for what you changed. Run the full suite ONCE, at the end (item FULL).

GENERAL, NOT HARD-CODED
- The named documents (206 to 213 and the files below) are PROBES. Never write a rule that mentions a document name, a form name, a bank, a label text like "Total Ordinary Dividends", or a fixed column number for one document. Every rule must work from geometry (positions, sizes, alignment, rules and boxes) and text patterns that exist on any document.
- If a target cannot be reached by a general rule, say so in the progress file with the reason. Do not fake it.

NAMING
- Use T-numbers only. This run is T15. Item ids below are the ids the gate reads.

## 1. Setup (first run only, skip if docs/RUN_T15_PROGRESS.md exists)

1. `git status --short` and `git log -1 --oneline`. Confirm branch fix/review-fixes. Note the commit.
2. Read docs/DEPLOY_NOTES.md (settings section), docs/RUN_T14_PROGRESS.md (last 60 lines), and skim the renderer entry points (Regular R-rules and As Printed AP-rules). Find the test document corpus the T14 tools use (tools/t14_audit.py shows where). The probe documents are listed in section 3.
3. Create docs/RUN_T15_PROGRESS.md with: the date, the start commit, one line per item below as `ITEM <id>: PENDING`, and a line `NEXT: <first item>`.
4. Check how `tools/t11_gate.py` reads the progress file. If it only reads RUN_T1x files by a fixed name, add a small `--progress <path>` option. Prove it with `python tools/t11_gate.py --progress docs/RUN_T15_PROGRESS.md --ids A1` (it should say NOT DONE while A1 is pending).
5. Build the BASELINE before changing any renderer: run the probe documents (section 3) in both layouts via the replay harness and save the workbooks to t15_outputs/baseline/. These must match what the owner saw (as a sanity check, compare column counts with section 3).

## 2. Items (do them in this order; the order is by value, so if the session ends the best work is already done)

A1. AUDIT TOOL. Create tools/t15_audit.py: input a folder of PDFs/images (or a folder of finished xlsx plus their source PDFs); output a table per sheet and a JSON file. It needs NO ground truth. Checks (each is a number per sheet, defects listed with cell addresses):
  a. columns used; spacer columns (empty, or only covered by merges, or width 5 or less); sparse columns (2 or fewer values)
  b. cells containing dot leaders (3 or more dots, or spaced dots)
  c. page-number leaks (lone integer, "Page n of m", "n of m" in the top or bottom band) and footer rules above them
  d. header block wider than the main table (Organized and As Printed)
  e. data columns with no header inside a detected table (Organized)
  f. fused cells: one cell holding two or more separate fields (leader plus value; digits glued to a capitalised word; two tokens of different type joined by one space where the layout shows two separate boxes)
  g. field drift: in a detected table column, values that sit in a neighbouring column on some rows
  h. two-row records: a table where each record uses two rows
  i. Organized sheets: total width in characters, widest column, wrapped long text
  j. long text overflowing past the table width (not wrapped inside a merge)
  k. number conservation: every number in the PDF text layer (or OCR) must appear in the sheet, after normalising dates and thousands separators. Items removed on purpose (page numbers, repeated headers, graph labels, boilerplate) must be listed on the Layout check sheet. Anything missing and not listed is a defect.
  Add tests/test_t15_audit.py with small synthetic workbooks that trigger each check once and one clean workbook that triggers none.

L1. COLUMN GROUPING (As Printed). Build columns from groups of text edges that line up: left edges for text, right edges for numbers, centre for centred text, within a tolerance that scales with page width and font size. Delete spacer columns and columns that only exist to carry merges. A text run that starts at its own x does not make its own column when it sits inside the span of an existing group. Probe maxima (owner counted by eye): see section 3. These maxima become pass/fail tests, but the rule must come from geometry.

L2. INDENT. Indent levels must be cell indent (alignment indent), not extra columns.

L3. DOT LEADERS. A leader run (3 or more dots, spaced or not) separates a label from its value. Split into box or line number, label, value. Drop the dots. If nothing follows the leader, leave the value blank. Split a leading box number (for example "1a", "12", "A-3") from the label, including when there is no space. Same rule in both layouts.

L4. HEADER BLOCKS. In both layouts, label/value pairs in a header block must be packed inside the width of the main table that follows. Never let a header block widen the sheet. If several pairs share a row, put each pair side by side in the table's own columns.

L5. PAGE FURNITURE AND OMITTED TEXT. In BOTH layouts drop page numbers, footer rules above them, and repeated page headers or footers. In Organized only, also drop text that carries no data (boilerplate paragraphs, instructions, legal text, pages that are only prose). As Printed KEEPS boilerplate and prose, wrapped inside a merge across the table width (never overflowing). Every drop is listed on the Layout check sheet: what, which page, why. Never drop silently. A text that contains any number, amount, date, name or ID that is not elsewhere in the sheet is NOT boilerplate: keep it.

L6. LONG TEXT. Text longer than its cell or merge wraps inside a merge across the table width, with the row height set so it is readable. It never spills to the right.

L7. FIELD CONSISTENCY. Decide each column once per table (from the header row, or from the dominant alignment group when there is no header), then snap every row to that column. Numbers snap by right edge. A value must never change column between rows. A total row aligns with the column it totals.

L8. ORGANIZED WIDTH. Column width = content width, capped at 40 characters, with wrap for longer text. Header blocks follow L4. A key/value table has the minimum number of columns. Dates, amounts and IDs keep their own formats. Dates use an unambiguous format taken from the document (never mm/dd/yyyy for a document that prints day-month-year).

L9. CARD-STYLE LISTS. When a statement prints each record over two or more lines (description and amount on one line, date and balance on the next), Organized gives one row per record with a header (for example Date, Description, Amount, Balance). Detect it from repeated vertical structure, not from the word "transaction".

L10. FUSED CELLS AND HEADERS. Split fused cells into their fields (for example an invoice number glued to a payee name and a P.O. number; type, status and a following label in one cell). Every Organized data column gets a header; a column that has none in the PDF gets a short descriptive header derived from its content (for example the fill-down group columns), and the Layout check sheet says it was added. Group values that repeat down (vendor number, vendor name) stay filled down.

L11. TWO-SIDE FORMS (T-shaped layouts: two label/value columns on the left, two on the right). Keep them to the minimum columns that hold the groups, with correct merges. No empty columns between groups.

W1. WITH-TEMPLATE PATH. The same rules apply when a template is used. Using the existing template tests and tools, run at least 5 probe documents (a W-2, a 1099, a bank statement, a payslip, an invoice) with a template and check that every templated field is extracted with the correct value and lands in a consistent column. Fix only general causes. Report any field that is not exact.

G1. GENERALISATION RUN. Run the audit over the WHOLE corpus (all PDFs and photos, plus tests that exist for scans_made variants), both layouts, before and after. Report per check: baseline vs after, counts and a few examples. No check may get worse than baseline. Anything that remains is listed honestly with cell addresses.

G2. VALUES AND FIDELITY. Re-run the V2 fidelity run on the same 40 documents as before. The fidelity count must not be worse than the last accepted result (529 in docs/RUN_T14_PROGRESS.md; use the last accepted number there). Number conservation (A1 check k) must be clean for every probe in both layouts.

R1. REPLAY BASELINES. Render fingerprints will change. Re-record the affected replay baselines with the existing tools (tools/t9_record.py / tools/t11_record.py) inside the spend cap, and run the replay preflight locally so the CI contract-and-replay job does not skip tests silently.

FULL. Run the full backend suite once, in the background. Respect the PDFium lock. Fix or report every failure. Do not weaken or delete a test to pass. If a failure is test pollution rather than a product bug, say which and why.

DOC. Update docs/DEPLOY_NOTES.md for any new setting (each new setting needs a safe default and an entry). Write tools usage in the progress file. Put final probe workbooks in t15_outputs/final/ named `<document>_as_printed.xlsx` and `<document>_organized.xlsx`.

## 3. Probes and the owner's counts (As Printed, columns counted by eye)

| Probe document | Now | Owner maximum |
|---|---|---|
| irs6744_1099NEC_1099K_garcia | 15 | 8 (5 to 8) |
| irs_1098_joe_angela | 11 | no count: derive from groups, report |
| irs6744_brokerage_1099DIV_MISC_INT_B | 4 | 3 (box number, label, value) |
| flowparse_bank_us | 13 | no spacer or empty columns |
| flowparse_neobank | 9 | report |
| carson_bank_6pg | 26 | 9, 10 only with a general reason (the 3-by-3 checks table needs 9) |
| mammoth_2pg | 10 | 5 |
| cfpb_handout | 13 | report |
| flowparse_card_us | 11 | 4 |
| bancofcal_xyz | 8 | 4 |
| tcnj_financials | 11 | report |
| mobile_vendor_list_8pg | 19 | no count: no sparse or spacer columns, P.O. in one column |

Source PDFs: the DocAgent_testdocs corpus (1099/, bank_statement/, credit_card/, financial_statements/, invoice/).

Organized limits for every probe: no column wider than 40, no header block wider than its table, no unlabeled data column, no dot leaders, no page numbers. Probes that must pass specific checks:
- brokerage 1099 packet: no dot leaders; three columns (box, label, value); no page numbers.
- mammoth: closing balance sits inside the table width (next to opening balance), not outside it.
- neobank: one row per transaction with a header.
- bancofcal: no indent columns; total rows in the same column as the amounts they total.
- mobile vendor list: no value changes column between rows; no fused cells; every data column has a header.
- garcia 1099-K: the interview note wraps inside the table width; no page number.
- carson 6-page statement: the text-only last page stays in As Printed, is dropped from Organized, and the drop is listed on the Layout check sheet.

## 4. Progress file protocol

- After each item: edit the line to `ITEM <id>: DONE - <evidence>` (a command you ran and its result, or a test name) or `ITEM <id>: NOT DONE - <reason>`. Commit.
- Always keep a line `NEXT: <next item id>` at the top.
- After all items are DONE or honestly NOT DONE, run `python tools/t11_gate.py --progress docs/RUN_T15_PROGRESS.md --ids A1,L1,L2,L3,L4,L5,L6,L7,L8,L9,L10,L11,W1,G1,G2,R1,FULL,DOC`. Only when it prints ALL DONE, add the line `T15 STATUS: ALL DONE` as the LAST line of the progress file. The loop stops on that line. Never write it early.
- If you cannot finish an item, mark it NOT DONE with the reason and go on. Do not stop the run for one item.
- If you are about to run out of context or session, commit, update NEXT, and stop cleanly. A new session continues from the progress file.

## 5. Final report (write at the end of the progress file and print it)

Short and blunt. No consoling, no apologies.
1. A table of items: DONE / NOT DONE with evidence.
2. The probe table: columns before and after, owner maximum, pass or fail.
3. The audit table (G1): baseline vs after for each check.
4. Fidelity and conservation results.
5. Live model calls and estimated spend.
6. What is still weak, with probe name and cell address. List every defect you know about.
7. The commit hash and the list of new or changed settings.
