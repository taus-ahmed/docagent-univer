# Run T19: report for the owner

Branch `t19/pages-and-one-sheet` (from ee55545, the T18 end). Nothing was pushed, merged or deployed. Gemini: **USD 0.0348 of 0.50** (one live check, 2 calls; the model reported `gemini-3.5-flash-lite`). Ledger: docs/t19_gemini_ledger.csv.

## In one paragraph
You can now choose the pages of every PDF before extraction, with or without a template, file by file. Pages you untick are not read at all. A job with two or more documents now downloads as ONE sheet by default, each document its own block with its own columns; a switch where you download puts each document on its own sheet. A job with one document, every page ticked, gives exactly the same three downloads as T18 (proved cell by cell on 460 workbooks). Two things could not be run from this session: the browser tests (with their four screenshots) and the ten-scans load test. Both are listed below with the commands to run them.

## What changed

| Phase | Commit | What changed | Gate |
|---|---|---|---|
| 0 | b80422e | Golden snapshot: 473 workbooks (T18's 460, proved equal hash for hash, plus 13 multi-document batches) | passed |
| 0B | 8674fb7 | A filled Excel file used as a template: only its structure is kept (your vendor-list case); build stamp on `/health` and in the footer | passed |
| 1 | 78ff5f9 | Page choice on the server: per file; unticked pages are not read | passed (server and engine) |
| 2 | 115728a | One sheet for many documents, each document its own block; `sheets=combined|per_document` on all three downloads | passed |
| 3 | 786c9c6, 22d7482 | Page picker on every upload; the "Put each document on its own sheet" switch | partly: code, unit tests, type-check, server smoke; **browser run not done** |
| 4 | d81d992 | Cross-check; found and fixed two faults | passed, except the ten-scans load test (**not run**: no Docker) |
| 5 | (this commit) | Full suites, this report | see "Tests" |

### Your template case (phase 0B)
- **Cause:** route a, uploading a filled Excel as a template. The T18 reader for records spread over several lines ran before the reader for headings. On a list with group subtotal lines and descriptions cut onto a second line, it took alternating rows for records and named columns from the data ("Description 2", "Date 3"). The list then ended early at the first subtotal, so the rest stayed as typed text.
- **Why T18 missed it:** none of T18's test files had subtotal lines, cut descriptions, a count line ("90 INVOICES") or page labels. T18 counted labels and values, not how many tables were found or where the title landed.
- **Now:** one table named by its own heading row, with no invented names. Data, subtotal rows, count lines and page labels are emptied. The layout is compacted (title on row 1, headings on row 3). The banner count equals what the sheet shows.
- **Old saved templates:** a typed cell that looks like data is not copied into results. The editor says "N cells in this template look like data … [Empty them] [Keep them]".
- **Tests3:** 41 of 82 workbooks pass all six properties. The failures are listed by file and cause in docs/t19_import_check.md. Most come from the check tool counting a form's side-by-side label lists as extra heading rows. Three are a 1099's own instruction lines left as text, and two are 8-cell payslips that are not seen as filled.

## The exact rule for blocks and empty rows
- **One document:** the downloads are as before, byte for byte. No extra row, no Layout check table is added.
- **Two or more documents, switch off (the default):** one sheet, `All documents`. The documents are written in upload order, each as its own block starting in column A. A block is exactly the sheet that document would get if downloaded alone: same columns, rows, values, formats, colours, comments, merges, row heights, and formulas moved to the block's rows. A 2-column document uses only columns A and B, even next to a 9-column one. **Exactly one empty row follows every block, the last one included**, so five 8-row documents take 45 rows. No title row goes above a block. The `Layout check` sheet lists each file with its sheet, first row and last row.
- **Switch on:** one sheet per document, named from the file name (at most 31 characters, unique). Each sheet is identical to the one-document download.
- **Excel's row limit:** the blocks continue on `All documents (2)` and so on, and the Layout check says so in one line. No document is dropped.
- Column widths: the widest any block needs, capped at 100.

## How a register template is told apart
A template is a **register** when it has one sheet and is exactly one table of rows with nothing else to fill (a title above the table is allowed; this is T17's `one_table` rule). Its documents become rows of that one table, whatever the switch says, and the page says so in one sentence with the switch greyed. Any other template (a form, fields beside a table, two tables) is a fixed form, and each document becomes its own block. Both cases are tested.

## Page choice
- Every PDF of two or more pages shows small pictures of its pages with ticks, all ticked by default, on both paths (one component). It has "Select all", "Select none" and a range box (`1-3,5`). A file with no page ticked cannot start, and a sentence beside it says so.
- **Unticked pages are not read:** no OCR, no model call, and they appear in no download. Page numbers keep the file's own numbering. Organized and As Printed say on the Layout check: "Pages 3, 4, 6 of 6 were not selected and were not read."
- The job shows "Read pages 1, 2, 5 of 6", and a re-run keeps the choice.
- The app shows no cost or time estimate anywhere, so there was none to change. The page quota counts only the selected pages. The app does not accept ZIP files, so there is no ZIP picker.

## The numbers
- **Live check** (8-page native file, pages 1, 2, 5): 2 model calls, USD 0.0348. No figure printed only on pages 3, 4, 6, 7 or 8 reached the model or any download.
- **Scan, 26 pages, all vs 3 ticked:** 270 s vs 30 s (0.11 of the time). Peak memory is 634 MB vs 580 MB. Memory barely falls because it is the OCR models (about 0.5 GB) plus one page at a time, as T18 made it.
- **25-page scan, T18 code vs T19 code:** 256/255 s vs 254/255 s; 605/614 MB vs 650/611 MB. The difference is within run-to-run spread.
- **Assembly:** 50 documents, one sheet: 0.46 s vs 0.35 s written one by one, so **about 0.1 s added**. The 80-document old job: 3.23 s (old grouping), 2.93 s (one sheet), 3.69 s (one sheet each).
- **RULE A:** every golden document alone, all pages: v2 has **320 workbooks, 40,428 cells, 0 differences**; probe has **140 workbooks, 48,733 cells, 0 differences**.
- **Old jobs, both switch positions:** 80 blocks and 80 own sheets, 0 differ. Organized and As Printed: 48 blocks/sheets, 0 differ.
- **Multi-document batches vs the golden one-document workbooks:** 96 blocks, 0 differ.

## Faults found and fixed during the run
1. Phase 0B's old-template check took some templates' own LABELS for data (for example "Statement Period", the W-2's box "9", "Beginning Market Value May 1, 2017") and left them out of the prompt. Fixed: a text the template uses as a label is never data. There is a test for it.
2. On the one-sheet As Printed download, ruled boxes over merged cells lost an edge. Fixed: every cell of a merge keeps its own border. There is a test for it.
3. The P3 commit 786c9c6 was missing four files that the upload page imports, so the frontend did not build at that commit. They were added in 22d7482.

## Faults not fixed, and why
- Tests3: the three 1099 instruction lines kept as text, and the two 8-cell payslips (above). This is fidelity work, outside this run's two changes.
- Freeze panes are not carried onto a stacked sheet, because a freeze belongs to a whole sheet, not a block.

## Your findings (docs/T17_OWNER_FINDINGS.md)
21 lines read at the start of every phase and again before this report. No new line was added during the run. Lines 1-17 (`P0`-`P2`) were handled in T18. Lines 18-21 (the four `T19:` lines, the template import) are fixed and tested in phase 0B (classes A-D). **For the fidelity run:** none left over from this file.

## Tests
- **Backend, full suite, run once after the last phase:** 7,250 passed, **4 failed**, 64 skipped, 19 xfailed (64 minutes).
  - Three of the failures are tests that checked the OLD behaviour these phases changed by name. Two expected Download Excel to give one sheet per inferred shape; that grouping is gone (phase 2, rule 6). One expected two cheques from one file as one 3-row table; each document is now its own block (rule 2). These tests now check the new rule and the switch-on form. No product code was changed for them.
  - The fourth read the review panel's source for the old page-list call. It now passes the pages the job read (phase 3).
  - The four re-run: 41 of 41 pass, including the rest of their files. Only test files changed, so per the prompt the full suite was not run a second time.
- **Frontend:** type-check clean; unit tests 135 of 135; lint shows only the 5 older warnings; the production build passes.
- **Browser (e2e): NOT run.** The Playwright runner cannot be reached from this session (see NEEDS OWNER). The new spec and the full browser suite are still to be run.
- `tools/no_probe_names.py`: clean.

## NEEDS OWNER
1. **Browser tests and the four screenshots** (picker without a template, picker with a template, switch off, switch on). The spec is written (`frontend/e2e/t19-pages-sheets.spec.cjs`). The Playwright runner in `E:\t18\pw` is outside what this session may read, and installing it here needed an approval this session cannot give. The full browser suite was not run for the same reason. In PowerShell 5.1:
   ```
   python scripts\e2e\stack.py --workdir E:\t19\stack1
   $env:E2E_PW = "E:\t18\pw"; $env:E2E_CREDS = "E:\t19\stack1\creds.json"; $env:E2E_OUT = "E:\t19\stack1"
   $env:E2E_PY = "E:\docagent-integration\backend\.venv\Scripts\python.exe"; $env:E2E_SHOTS = "E:\docagent-integration\docs\t19_screens"
   sh frontend/e2e/run.sh t19-pages-sheets
   sh frontend/e2e/run.sh
   ```
2. **Ten 10-page scans at once:** Docker Desktop would not start. Run `tools/t18_load.py --image docagent-t18:base --memory 2g --scans 10` (then `--memory 1g`) on an image built from this branch, and compare with T18: 1,105 s / 778 MB.
3. `vitest lib/templateGrid.test.ts` (phase 0B) was not run from this session.

## Test by eye on staging after the deploy
a. Upload 3 different documents with no template. Download Excel with the switch off: one sheet, three blocks, each with its own columns. Switch on: three sheets. Check that it did not extract again.
b. Upload five documents of one layout. Off: five blocks, one empty row after each.
c. Upload one wide and one narrow document. The narrow block uses only its own columns.
d. Upload a 6-page file with pages 1, 2 and 5 ticked, once with a template and once without. Every download shows only those pages, and the Layout check names the others.
e. Download an old job again, with the switch off and on.

## Deploy
No database change, no migration, no new setting needed (`BUILD_COMMIT` is optional). Deploy the backend first, then the frontend. **The default download for jobs of several documents changes to one sheet; old jobs too, the first time they are downloaded.** Details: docs/DEPLOY_NOTES.md.
