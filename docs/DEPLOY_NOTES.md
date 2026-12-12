# Run T21 (not deployed)

- Phase 0 (page viewer, the UI COMMIT, deployable alone): **frontend change (Vercel rebuild) plus a backend parameter (Railway rebuild), no database change, no migration, no setting, no model call.** Each PDF's page picker gets a View button that opens a full-screen viewer (large page, zoom, previous/next, arrow keys, Space ticks, small-picture strip, Select all / Select none / range box - the same choice the picker sends). `POST /api/extract/page-count` also takes `width` and `pages` (one file, at most three pages, e.g. `pages=3,4,5`): `thumbnails` then holds large JPEG pictures of those pages only, the width rounded up to 480/800/1200/1600 px and capped at 1600; pictures are cached in memory per firm (96 entries, lost on restart). Without `width` the answer is exactly what it was. Deploy the backend first: an older backend ignores `width` and answers small pictures, which the viewer would show stretched.
- Phase 2, fifth engine fix (backend only, no database change, no setting, no model call; Organized and As Printed): two labels of a 1099 form that were left out as running text are kept; the labels of neighbouring form boxes, and the labels over a row of tick boxes, are a cell each; three facts of a payslip's closing line are no longer in one cell; a centred heading stands over its amounts (new files `engine/box_starts.py`, `engine/ruled_heading.py`). Template download and Download Excel unchanged.
- Phase 2, sixth engine fix (backend only, no database change, no setting, no model call; Organized only): the boxes of a W-2, 1099 or 1098 form stand under each other as printed on every row; an empty tick box takes no column; a starred note beside an amount has a cell of its own.
- Phase 2, fourth engine fix (backend only, no database change, no setting, no model call; Organized only): the answer beside a label in a ruled list is kept when it is a whole sentence; it was left out as running text and its label stood alone (`engine/ruled_rows.py`). Template download, Download Excel and As Printed unchanged.
- Phase 2, third engine fix (backend only, no database change, no setting, no model call; Organized and As Printed): a minus printed one space before its amount (`– $10,000`) is kept, it was lost; two long panels side by side are read panel by panel although only their first lines are boxed; a form's push buttons are no longer read as empty tick boxes; two tables printed a word space apart are two sets of columns; an amount broken over two lines in its box is one number (new file `engine/broken_figures.py`). `PERCEPTION_VERSION` 41: a stored page reading is made again when a job is next downloaded. Template download and Download Excel unchanged.
- Phase 2, second engine fix (backend only, no database change, no setting, no model call; Organized and As Printed): a drawn table whose cells hold sentences is written one row per record, with every sentence (before, some were left out as paragraphs); an invoice's shipping, tax and total due stand in the Amount column under the subtotal; a figure beside a currency sign stays in its year's column in As Printed; As Printed sheets wider than their page lose columns. Template download and Download Excel unchanged. New files: `engine/column_squeeze.py`, `engine/ruled_rows.py`.
- Phase 2, first engine fix (backend only, no database change, no setting, no model call): Organized and As Printed drop columns the page does not print (27 sheets of the 153 test documents narrower, 10 one column wider because two mixed texts are separate now). Organized: figures printed on one edge stay in one column, under their own heading, also over a page break. Both: a title printed over the end of a date no longer mixes with it. Template download and Download Excel unchanged.
- Phase 1, eleventh engine fix (backend only, no database change, no setting, no model call): As Printed no longer keeps half of a paragraph whose other half it leaves out, and an address block's one `Label: value` line takes no column of its own (4 of the 153 test documents change, one is a column narrower). In Organized and As Printed, numbers printed on the left of a ruled column are written on the left again. Template download and Download Excel are unchanged by it.
- Owner decision N2 (backend only, no database change, no setting): text a page holds but does not show (covered, cut off, white on white) is no longer given to the model by the TEMPLATE DOWNLOAD and DOWNLOAD EXCEL. 14 of 146 test PDFs read differently, the other 132 byte for byte as before. It applies to documents processed after the deploy; a saved answer for one of those files is not reused, so processing it again costs one model call.
- Phase 1, first engine fix (backend only, no database change, no setting, no model call): in the As Printed download a figure no longer moves under the next heading on tables whose headings and figures are set at different edges. On the 153 test documents 4 As Printed sheets get one or two columns wider for it; no value is lost or added. Template download, Download Excel and Organized are unchanged.
- Phase 1, second engine fix (backend only, no database change, no setting, no model call): headings and sentences printed in white on a coloured bar are no longer cut into one cell per word (Organized and As Printed), and in As Printed a total stays in the column of the figures above it. On the 153 test documents 5 As Printed and 5 Organized sheets get narrower, none wider. Sentences that were scattered word by word over a sheet are now recognised as paragraphs: they are left out and listed on Layout check, as every other paragraph is. Template download and Download Excel are unchanged.
- Phase 1, third engine fix (backend only, no database change, no setting, no model call): (a) a question answered by ticking a box (`[X] will not allow ...`) is a form answer and stays in Organized and As Printed; before, long ones were taken for paragraphs and left out. (b) Organized: a page with two panels side by side and nothing drawn round them (text-layer pages) is laid out panel beside panel, each read top to bottom. (c) Organized: a description wrapped over two printed lines in a table is one text with a space again, as before T20, not a text with a line break. Template download and Download Excel are unchanged.
- Phase 1, fourth engine fix (backend only, no database change, no setting, no model call): Organized no longer cuts a ruled table into two blocks when its values are printed between two drawn boxes (labels were written rows away from their amounts); in both downloads a word printed vertically takes one row and an address field stands on its first line. The template download and Download Excel do not change.
- Phase 1, fifth engine fix (backend only, no database change, no setting, no model call): Organized and As Printed no longer write text that a PDF holds but does not show (an older version of the page cut off or painted over); Layout check counts such words without repeating them. A statement pictured at a small tilt is read straight. Jobs read before the deploy keep the reading stored with them: process the file again for the new one. The template download does not change (it still reads the hidden text: NEEDS OWNER N2 in docs\T21_PROGRESS.md).
- T21 phase 4: typed fill-in lines (`______`) are in neither Organized nor As Printed any more. The template download and Download Excel are not touched.
- T21 phase 4, pictures on a page of text (backend only, no database change, no setting, no model call): Organized and As Printed now hold what such a picture prints, as a page of its own; a job with such a file takes a few seconds longer (one OCR reading per page that holds one). The template download and Download Excel are not changed. Jobs read before the deploy keep their stored reading until the file is processed again.
- T21 phase 4 (scans): backend only, no database change, no model call. A scanned page with disputed figures takes longer to read (each such figure is read again). Records saved before this keep their stored readings: their figures are no longer blanked, but are read again only when the document is extracted again.
- T21 phase 4, run 32 (scans; backend only, no database change, no setting, no model call): a figure read again is replaced when more than half of the readings say another text (was 60%); a cell that keeps its first reading names the other reading in its note. Template download and Download Excel not touched.
- T21 phase 4, run 36 (backend only, no database change, no setting, no model call): in Organized and As Printed, a group heading printed over the gap between two column headings (a pay stub's `YTD` over `Hours | Earnings`) no longer takes a column of its own. Template download and Download Excel do not use this code.
- T21 phase 4, runs 38-39 (backend only, no database change, no setting, no model call): As Printed leaves a blank row on a scan only where the page has a gap (an OCR line's height is read as type size); the group-heading rule above refuses a word on the bottom heading line itself and a gap holding two headings side by side. Template download and Download Excel do not use this code.
- T21 phase 4, run 41 (backend only, no database change, no setting, no model call): in As Printed, a description a SCAN wraps onto a second line is one cell, as on a digital page; a list of one-item lines under each other stays one row per item. Digital pages unchanged. Template download and Download Excel do not use this code.
- T21 phase 5, run 61 (backend only, no database change, no setting, no model call): in Organized, a table that prints a header row no longer gets made-up headings (`Description`, `Amount 2`, `ID`, `Name`) over its other columns; those columns stay unheaded. A list of records printed with no header at all still gets one (Date / Description / Amount / Balance), listed on Layout check. Template download, Download Excel and As Printed do not use this code.
- T21 phase 4, run 42 (backend only, no database change, no setting, no model call): in Organized and As Printed, a table heading phrase (`FED TAXABLE GROSS`) is no longer cut in two when its first word stands left of a right-aligned column's edge. Template download and Download Excel do not use this code.
- T21 phase 4, run 44 (backend only, no database change, no setting, no model call): in As Printed, a right-aligned text that ends on the same printed edge as the cells above and below it stands in their column instead of spreading over the column before. Template download, Download Excel and Organized do not use this code.
- T21 phase 4, run 45 (backend only, no database change, no setting, no model call): in As Printed, a table heading next to a heading whose column is empty no longer moves (with every heading after it) one column right of its figures. Template download, Download Excel and Organized do not use this code.
- T21 phase 4, run 47 (backend only, no database change, no setting, no model call): in As Printed, a table heading printed on the same right edge as its column's values now stands in the values' column (a scanned cheque table had `Date` one column left of its dates). Template download, Download Excel and Organized do not use this code.
- T21 phase 4, run 46 (backend only, no database change, no setting, no model call): in As Printed, on a scanned page a sentence in light text on a dark panel is no longer cut into one cell per word (the dark ground between its letters was taken for ruled lines). Template download, Download Excel and Organized do not use this code.
- T21 phase 7B, run 76 (backend only, no database change, no setting, no model call): in As Printed, a thin line drawn across a printed label (a callout's pointer on an explanation sheet) no longer cuts the label into two cells (`as_printed.RULE_ACROSS_TEXT` on). Template download, Download Excel and Organized do not use this code.
- T21 phase 7B, run 76 (backend only, no database change, no setting, no model call): in Organized and As Printed, a label that opens with a colon word and is followed on its line by one figure (`Less: Accum. Depreciation  $118,800`) is one label in one cell (`structure_engine.COLON_PREFIX`). Template download and Download Excel are unchanged.
- T21 phase 7B, run 82 (backend only, no database change, no setting, no model call): a printed line whose label/figure pairs step up a little across the page is read as ONE line (`perception.SLOPED_LINES` on). On DEV it changes one document's As Printed sheet (a label and its figure now on one row); golden replay of the template download and Download Excel: 0 differences. A second rule, `structure_engine.ONE_HEIGHT_RECORDS`, is in the code but OFF (no effect).
- T21 phase 7B, run 85 (backend only, no database change, no setting, no model call): in Organized, the next printed line of a left-out paragraph is left out with it and listed in the same Layout check entry, also when the sheet put other text between the two lines (`structure_engine.PROSE_NEXT_LINE` on). On DEV 2 of 153 Organized sheets change (4 half-sentence lines move to Layout check, nothing else). As Printed, template download and Download Excel do not use this code.
- T21 phase 7B, run 86 (backend only, no database change, no setting, no model call): the same rule also finds the next line of a callout whose first line was printed at one height with a line of small note text and left out with it (`structure_engine.FUSED_RUNS` on). Organized only.
- T21 phase 7B, run 91 (backend only, no database change, no setting, no model call): (1) a word set level with two printed lines by its box goes to the line it stands beside (`perception.BESIDE_LEVEL_BOX` on; both downloads; on DEV one document, a legend number now in one cell with its heading; template download and Download Excel: run 90's golden sample and source probe show 0 changes); (2) Organized: a one-line title printed beside a form's boxes joins the form row it stands level with instead of a row of its own above or under the form (`level_rows.TITLE_BESIDE_FORM` on; 5 of 153 DEV sheets, widths equal, nothing lost).
- Phase 1, seventh engine fix (backend only, no database change, no setting, no model call): Organized and As Printed take a ruled table's columns from its drawn cells, so a figure stands under its own heading also when other columns are empty; a table heading repeated on a page with its own title is written again. Template download and Download Excel are not changed by it. New files: `engine/drawn_table.py`, `engine/level_rows.py`.
- Phase 1, sixth engine fix (backend only, no database change, no setting, no model call): titles printed over several lines, form footers (`Form W-2`) and side-by-side labels in one box are whole in Organized and As Printed; fonts named `-Bd` / `-Blk` show as bold. Fonts are read when a document is uploaded: a job already saved keeps its stored page reading (its version is not compared), so the new bold shows on new uploads only.
- Phase 1, eighth engine fix (backend only, no database change, no setting, no model call): Organized and As Printed only - running labels and sideways words are one cell, drawn tables of text keep their columns. Template download and Download Excel unchanged.
- Phase 1, ninth engine fix (backend only, no database change, no setting, no model call): As Printed no longer writes the names of several rows of a list in the first row's cell (the payees of a fee table); Organized writes a bold label and its value in two cells also when they are printed close together, and a panel title covers its two columns again. Template download and Download Excel are unchanged.
- Phase 1, tenth engine fix (backend only, no database change, no setting, no model call): Organized and As Printed no longer show signs and words printed in the colour of their own background (a white minus sign made deposits negative in one guide); a sentence that opens with a word and a colon is one cell; dates in words are not cut. The page reading changes (perception version 40), so this shows on NEWLY uploaded documents; a job already saved keeps its stored page reading. Template download and Download Excel are unchanged - they can still give the model such hidden text (NEEDS OWNER N2).

---

# Run T19 (not deployed)

- Phase 0B (a filled Excel file as a template): no database change, no migration, no extra model call. One new setting, needed by nobody: `BUILD_COMMIT` (empty; Railway's `RAILWAY_GIT_COMMIT_SHA` is read under that name). `/health` answers `commit`; the app's footer shows "App <commit> · Server <commit>" (the app's own comes from Vercel's `NEXT_PUBLIC_VERCEL_GIT_COMMIT_SHA`, or `NEXT_PUBLIC_BUILD_COMMIT` in a Docker build).
- **Old templates change in one named way (the owner's order):** a typed cell of a SAVED template that the import classifier calls a document's value (a figure, a date, a reference, a business name beside a label) is no longer read into the prompt or copied into Download Excel, unless the person keeps it. The editor says so when such a template is opened ("N cells in this template look like data … [Empty them] [Keep them]"); "Keep them" writes `typed` on the grid. The stored template is not changed by the server. None of the 89 templates of the golden sets holds such a cell, so no golden output changes.
- Templates imported from a filled file now carry no `examples` (the example row is empty) and are compacted (rows and columns that only held data are gone). A template imported under T18 keeps working; import it again for the new layout.
- `POST /api/templates/import` also answers `cellsRead`; `POST /api/templates/shape` also answers `looks_like_data`. An older frontend ignores both.
- Phase 1 (page choice on every upload): no setting, no database change, no migration (the job's page choice is a `page_choice` mark in the existing `notes` column). `selected_pages` on `POST /api/extract/upload` now also takes one entry per file (`[{"name": "a.pdf", "pages": [1, 2, 5]}, null]`); the old one-list form still applies to every file. A page not ticked is not read at all (no OCR, no model call, not in any download). The job answers `page_choice` and `page_choice_text` ("pages 1, 2, 5 of 6"); the review's page route answers `selected_pages`; an older frontend ignores all three. `POST /jobs/{id}/rerun` repeats the job's page choice. A job started before the deploy has no choice recorded and is read whole, as before.
- Phase 2 (one sheet for many documents): no setting, no database change, no migration, no model call. The three downloads (`GET /api/jobs/{id}/export`, `layout=template|regular|as_printed`) take `sheets=combined|per_document`; **the default is now `combined`**: a job of two or more documents downloads as ONE sheet `All documents`, each document its own block with its own columns, one empty row after every block, and a `Layout check` sheet saying where each document is. Before: Download Excel gave one sheet per inferred shape (no template) or blocks with three blank rows (template); Organized and As Printed gave one sheet per document. `sheets=per_document` gives one sheet per document named from its file. A job with ONE document is byte for byte what it was. A register template (one table and nothing else) stays one continuous table. **Old jobs download with the new default the first time they are downloaded after the deploy**; nothing is re-extracted, nothing stored changes. `GET /api/jobs/{id}` also answers `register_template`; an older frontend ignores it. The frontend of this phase still sends no `sheets`, so it gets `combined` until phase 3 adds the switch.
- Phase 3 (the app): no setting, no database change, no migration, no model call. The upload screen shows every PDF's pages as small pictures with ticks (with a template and without), sends `selected_pages` per file, and shows "Read pages 1, 2, 5 of 6" on the job; the results page and History carry the switch "Put each document on its own sheet" (off by default, remembered in the browser's `localStorage` under `da_sheets_per_document`, never stored on the job) and send `sheets=combined|per_document` on Download Excel, the audit download, Organized and As Printed. `POST /api/extract/page-count` also takes `thumbnails=true` (small JPEG pictures of each page as data URLs; none for a one-page file, a locked PDF, more than 60 pages, or when poppler is missing - the picker then shows numbered ticks). The old page dialog (template + one PDF only) is gone. An older backend ignores `thumbnails` and `sheets` and answers as before.
- Phase 4 (cross-check): no setting, no database change, no migration, no model call. Two fixes found by the cross-check: (1) phase 0B's old-template check took LABELS of some templates for data (a label holding a date, a year or a box number, e.g. a template saved from "save this as a template" of a W-2 or a brokerage statement) and left them out of the prompt; a text the template uses as a label is now never data. (2) In the one-sheet download, As Printed's ruled boxes over merged cells lost an edge on the stacked sheet; the block now keeps every border of its own sheet.
- Phase 5 (report): no setting, no database change, no migration. New settings for the whole run: `BUILD_COMMIT` (default empty; optional). The thumbnail page limit (60) is a constant, not a setting. **Before deploying, run the browser suite and the ten-scans load test (docs/T19_REPORT.md, NEEDS OWNER): neither could be run from the T19 session.**
- Deploy the backend first, then the frontend.

---

# Run T18 (not deployed)

- Phase 1 (template import): no setting, no database change, no migration. Saved templates are read as before; new templates may hold the added keys `fill`, `structureOnly` and, on a table, `recordRows`, `headRows`, `heads`. An older backend ignores them, so after a ROLLBACK a template imported from a filled file may fill fewer cells: import it again.
- Phase 1B: no setting, no migration. A document with printed rows missing from the answer now finishes NEEDS ATTENTION, and may cost one more model call for such a page (`PAGE_RECOVERY_MAX_CALLS`, as before).
- Phase 2 (template editor): no setting, no database change. `POST /api/templates/shape` also answers `notes` (what to look at, with its cell); an older backend sends none and the new page then shows none.
- Phase 3 (speed and memory): no database change. New settings, none of them needed: `SCAN_PROCESS` (true), `SCAN_MEMORY_LIMIT_MB` (0 = worked out), `OUTAGE_TRIES` (3); `RATE_LIMIT_TRIES` is now 8. **Check in Railway: if `OCR_WORKERS` is set, remove it or set 1.** It now says how many scans are read at once, about 0.6 GB each. Memory: ten 10-page scans at once peaked at 0.78 GB (before: 1.83 GB, and killed in 1 GB); 2 GB stays the advice. Going back without a deploy: `SCAN_PROCESS=false`.
- Phase 4 (scans): no setting, no database change, no extra model call. Scans are coloured less and differently; a scan read before the deploy keeps its stored reading until its job is run again.
- Phases 5 and 6: no setting, no database change. A template saved from an inferred shape whose last table has two columns now says so in the grid (`regions`, as the editor saves it).
- Deploy the backend first, then the frontend (the page sends `keep` with an import and asks for the list of clients).

---

# Run T17 (not deployed)

**Check in Railway before the deploy:**
- `GEMINI_MODEL`: remove it, or set `gemini-3.5-flash-lite`. That is the model T16 and T17 were measured on. Since December 1, 2026 Google answers `gemini-2.5-flash` with it anyway (Google's deprecation page, read 2026-12-07); a name that is retired later fails every document. `GEMINI_MODEL_FALLBACKS` still lists the models tried after a "not found".
- **Gemini credit.** On 2026-12-07 the account used here had none left (HTTP 402). Every job fails until it is topped up at https://ai.studio/projects. Such a job now says so; before, it told the user to choose another template.
- Memory: 2 GB. Measured in the image with 2 CPUs: one 10-page scan 0.75 GB (T16: 1.8 GB), two at once 1.06 GB. 1 GB is enough for one scan at a time only.

| Setting | Default | What it does |
|---|---|---|
| `SCAN_READ_AT_EXTRACTION` | `true` | The job reads a scan for Organized / As Printed; before, every download did (17 s a page). |
| `OCR_WARMUP` | `true` | OCR models loaded at boot, on a thread. |
| `OCR_THREADS` | `0` | 0 = the CPUs the container may use, at most 4. |

- The image builds: 1.56 GB; `scripts/verify_image.sh` passes. If RapidOCR cannot start, Tesseract reads the pages and the log says so once.
- **DEPLOY FREEZE: never deploy while a client is working.** Running jobs live inside the one server process. A deploy or restart fails every job that is running (they can be run again by hand). Look at the admin page for running jobs first.
- No database change, no migration. No new setting after phase 1. Old saved templates are read as before, with one difference: a template that is ONE table and nothing else now gives one continuous table for several documents, with the source document beside each row.
- Old jobs: the cost page shows no price for a document whose model calls were not recorded (before, it showed a guess).
- Deploy the backend first, then the frontend.
- Rollback: redeploy the commit that is running now (write it down before the deploy). Nothing to undo in the database or the storage.

---

# Run T16 (not deployed)

| Setting | Default | What it does |
|---|---|---|
| `OCR_ENGINE` | `auto` | `auto` = RapidOCR when installed, else Tesseract. `tesseract` = as before T16. |
| `SECOND_OPINION_SLOTS` | `0` | RUN T16. 0 = off (as before). N = ask the model again about up to N flagged values per document. |
| `SCAN_INDEPENDENT_READERS` | `True` | The model is not shown the OCR words of a scan, so its reading checks them. `False` = as before. |

Templates (T16): uploading an Excel file, several sheets, examples and formulas are stored inside the template's existing JSON. No database migration. Old templates are read exactly as before. Deploy backend before frontend: the new editor asks `POST /api/templates/import` and `/preview`.

- New pip packages: `rapidocr==3.10.0`, `onnxruntime==1.32.0` and their dependencies (pinned in constraints.txt; `numpy` 2.4.6). About +240 MB in the image (measured as installed packages; the Docker image itself was not built). RapidOCR's models ship in its package: no download at run time.
- No database change, no migration.
- Deploy T16 as a whole: commit 271ecde (phase 6) alone can crash the Organized download of a page (fixed in phase 9).
- The Docker image was not built: build it and run scripts/verify_image.sh before the deploy.
- Layout (T16 phase 6): no setting. An old job whose page reading is stored keeps that reading (bold and checkboxes as before); new jobs get the new one.
- Rollback without a deploy: `OCR_ENGINE=tesseract`, `SCAN_INDEPENDENT_READERS=False`.

---

# Deploy notes — runs T8 to T15 (b47e1ae → HEAD)

Nothing here has been deployed. The procedure, checks and rollback mechanics
are in `docs/DEPLOY-RUNBOOK.md`; this file lists only what changed since T8
(`b47e1ae`) and what to check first.

## 1. Settings and environment variables

Every value is read from `backend/app/config.py` (`Settings`, an environment
variable of the same name overrides it). **New** = not in `b47e1ae`.

| Setting | Default | New / changed | What it does |
|---|---|---|---|
| `MODEL_CALL_CONCURRENCY` | 8 | new | Model calls in flight at once across the whole process (inference, fields, pages, retries, plans). Every call of every document takes one slot. |
| `DOCUMENT_CONCURRENCY` | 3 | new | Files of one job read at once, and documents of one file inferred at once (results kept in upload order). 1 = one at a time. |
| `INFER_CONCURRENCY` | empty | new | Older name of `DOCUMENT_CONCURRENCY`; wins when set. Leave empty. |
| `PAGE_CALL_CONCURRENCY` | 8 | changed (4 → 8) | Page-row calls of one document asked at once; the fields call shares the pool. |
| `PLAN_CALL_CONCURRENCY` | 8 | new | Structure-plan calls of one document asked at once (each still takes a `MODEL_CALL_CONCURRENCY` slot). Only used when `STRUCTURE_PLANS_AT_EXTRACTION` is on. |
| `RATE_LIMIT_TRIES` | 5 | new | Times a call that got HTTP 429 is asked in all. The wait is spent outside the concurrency slot. |
| `RATE_LIMIT_MAX_WAIT_S` | 60.0 | new | Cap on one 429 wait (Retry-After, else exponential + jitter). |
| `MODEL_RESPONSE_CACHE_SIZE` | 256 | new | Model answers kept in process memory for a repeated identical request (same file, template, settings, firm). 0 = off. Never written to disk. |
| `GEMINI_THINKING_BUDGET_INFER` | empty | new | Thinking budget of the template-inference call; empty = `GEMINI_THINKING_BUDGET` (the model default). |
| `GEMINI_THINKING_BUDGET_FIELDS` | empty | new | Thinking budget of the fields call; empty = model default. Kept empty on purpose: every lower budget tried lost values (T14 S3b). |
| `GEMINI_THINKING_BUDGET_PAGE` | 512 | new | Thinking budget of one page's table-rows call. 512 = no value wrong in the T11 trials, 14.9 s → 9.1 s per page call (T14 S3b). |
| `SIZED_GROUP_MAX_TOKENS` | 12000 | new | A sized page group's estimated answer is capped at this many output tokens (a 25k-token group outran the 120 s call timeout). 0 = the old budget (60% of the output limit). |
| `COMPACT_ROW_ANSWERS` | False | new | Asks for table rows in a compact key form. **Leave off**: tried live in T14 S5, one statement lost all its rows; turning it on also needs every recorded answer re-recorded. |
| `REGULAR_TABLE_BORDERS` | False | new | Regular layout: thin border round each detected table and label/value pair, medium under a heading row. Off = no borders added. |
| `INCLUDE_PARAGRAPHS` | False | unchanged default | Paragraph text (sentences, disclaimers, instructions) is left out of both Organized layouts and listed on Layout check. On = one merged, wrapped cell per paragraph. Since T14 AUD, a colon label whose value is such a sentence (`Payment terms: net 30 days. Please quote ...`) leaves with it and is listed with it. |
| `STRUCTURE_PLANS_AT_EXTRACTION` | False | unchanged default; now logged at boot | On = one model call per page whose geometry plan does not validate (cost). Off = deterministic geometry plan. A staging deployment variable had it on in T10; `main.py` now logs its value and the three concurrency values at boot. |
| `GEMINI_MODEL` | `gemini-2.5-flash` | unchanged | Note (T14 S5): the provider currently serves `gemini-3.5-flash-lite` for a request naming `gemini-2.5-flash` - check the model name in the call log after the first job. |

Unchanged since T8 and still read: `NO_TEMPLATE_USES_STRUCTURE`, `STRUCTURE_OCR_AT_EXTRACTION`,
`STRUCTURE_READ_FLAT_FORMS`, `GEOMETRY_SLOT_FILL`, `PAGE_CALL_MIN_PAGES`, `GEMINI_THINKING_BUDGET`,
`GEMINI_MAX_OUTPUT_TOKENS`, `LLM_MAX_ATTEMPTS`, `LLM_BACKOFF_BASE_S`, `LLM_RETRY_BUDGET_S`.

### T15 (b7bb259 -> HEAD): no new or changed setting

T15 changed only the two layout renderers (As Printed, Organized/Regular) and added audit tools.
`backend/app/config.py` is unchanged (`git diff b7bb259..HEAD -- backend/app/config.py` is empty), so
there is no new environment variable and no default to choose. The new tuning values are module
constants, not settings, so a deployment cannot change them: `MIN_TABLE_FILL` = 2 and
`INDENT_MAX_CHARS` = 12 and `LONE_SIGN` (engine/as_printed.py), `OVERRUN_MAX` = 1.25
(engine/grid_solver.py), `RECORD_FIGURES` = 3 (engine/column_starts.py), `FORM_WIDTH_ROWS` = 2
(engine/structure_engine.py), `WRAP_OVER` = 1.1 (services/excel_fit.py), `MAX_COLUMN_CHARS` = 40
(services/excel_organized.py). No database, storage or dependency change; rollback of T15 alone =
redeploy `b7bb259`. After a deploy, on the section 4 probes: As Printed has fewer columns and no dot
leaders, Organized columns are at most 40 characters wide, and every left-out page number or
text-only page is listed on the Layout check sheet.

### T20 phase 1 (columns): no new or changed setting

Only the As Printed and Organized renderers change (`engine/as_printed.py`,
`engine/structure_engine.py`, new `engine/column_fold.py`). No setting, database, storage or
dependency change; the template download and Download Excel are byte-for-byte unchanged on the
golden documents. New module constants: `LEVEL_ROWS` = 3 (column_fold.py), `COLUMN_MIN_SUPPORT`
(as_printed.py). On staging: an income statement's item amounts and totals are two columns in
both Organized and As Printed; no number or date sits in a merged cell of As Printed.

### T20 phase 2 (rows and order): no new or changed setting

Only the As Printed and Organized renderers change (`engine/as_printed.py`, new
`engine/printed_rows.py`, `engine/structure_engine.py`, `app/services/excel_organized.py`). No
setting, database, storage or dependency change. On staging: a statement's small header label
printed beside its large title is on the title's row in As Printed; a vendor list's `CHECK DATE`
(printed under the invoice number) is the column after INVOICE in Organized; a total row is bold
with a top border only when its figures add up.

### T20 phase 3 (alignment, indent, wrap, widths): no new or changed setting

Only writers change (`app/services/excel_align.py` new, `excel_as_printed.py`, `excel_organized.py`,
`excel_fit.py`, `excel_cells.py` Legend, `excel_download.py`). No setting, database, storage or
dependency change. The TEMPLATE download is byte-for-byte unchanged; Download Excel WITHOUT a
template changes only in column widths. On staging: amounts in Organized and As Printed are all
right-aligned, labels start at the left edge of their column, "Minimum payment due" is one line,
and Download Excel without a template shows its labels whole.
Phase 3 resumed (same files plus `engine/structure_engine.py`, `engine/as_printed.py`): no setting
or data change. On staging: a two-line column heading in Organized shows the page's own line break
(`Annual` / `Percentage Rate`); a long one-line note or a large title is one line, not wrapped.

### T20 phase 4 (how it looks): no new or changed setting

Engine and the two layout writers only (`organized_layout.py`, `structure_engine._style`,
`as_printed.py`, `excel_as_printed.py`, `excel_organized.py`). No setting, database, storage or
dependency change. Template download and Download Excel: 0 differences on the golden set. On
staging: an Organized / As Printed sheet of a statement printed in 7-8 pt shows 7-8 pt text (it
was 11 pt), titles are their printed size, red amounts stay red in Organized.
Attempt 2 (`structure_engine.py` only, Organized): headings written from a label text and derived
headings follow the printed size instead of 11 pt. No setting; template download and Download
Excel 0 differences on the golden set.

### T20 phase 5 (types and shown text): no new or changed setting

Layout engine and the layout download route only (`checkboxes.py`, `organized_layout.typed`,
`structure_engine._cell`, `as_printed.printed_format`, new
`app/services/excel_ignore.py` used by `_organized_export`). No setting, database, storage or
dependency change. Template download and Download Excel: 0 differences on the golden set. On
staging: a form with tick boxes shows `✓` and never "not checked"; account / check numbers in
Organized and As Printed carry no green triangle in Excel.

### T20 phase 6 (nothing silently dropped): no new or changed setting

Download builders only (new `app/services/excel_completeness.py`, called from
`structure_result` and `excel_download.build_results_workbook` without a template; the Legend
headline in `excel_cells._add_review_legend`). Reads the perception already stored with each result;
no model call, no setting, database, storage or dependency change. Template download: 0
differences. Download Excel without template: only a Layout check section ("Printed on the page,
not in this file") and the Legend's first line. On staging: download a no-template payslip with
Download Excel and look for the Layout check sheet naming any amount the results sheet lacks.

### T20 phase 7 (flags): no new or changed setting

Organized / As Printed review marks only (`excel_organized.mark_review_cells`, rule
`fidelity_invariants.adds_up`). No model call, no setting, database, storage or dependency change.
Template download and Download Excel: 0 differences (their marks are not touched). On staging: a
balance sheet whose totals add up shows no red total in Organized; the Layout check says which check
failed and why the cell is not marked.

### T20 phase 8 (template leftovers): no new or changed setting

Template import only (`template_structure._INNER_LABEL` in `Structure._is_heading`;
`template_import._workbook`: a DocAgent download with label/value pairs is filled). No model call,
no setting, database, storage or dependency change. Saved templates are not re-read; template
download, Download Excel, Organized, As Printed: 0 differences on the golden set. On staging: import
an Organized download of a 1099 as a template - the "Check to indicate ...: ..." lines head no
table and carry no answer.

### T20 phase 9 (layout verification): no new or changed setting

Two small layout rules (As Printed / Organized only): a cell made only of unreadable glyphs (an
icon) holds no column in the fold; text put back from a misread scan date is left-aligned. No model
call, setting, database, storage or dependency change. Template download, Download Excel,
Organized, As Printed: 0 differences on the golden set. On staging: a page with an icon beside its
title keeps its margin labels in column A.

### T20 phase 10 (correctness verification): no new or changed setting

One display rule (As Printed / Organized only): a negative printed with a typographic minus or en
dash keeps that sign through its number format; the cell value is unchanged. No model call,
setting, database, storage or dependency change; template download and Download Excel untouched.
On staging: a statement printing `−£4.60` shows `−£4.60`, and the cell still sums as -4.60.

### T21 phase 7 (run 70, three decimals and yearless dates): no new or changed setting

Organized: a figure with exactly three decimals (`13.100`, `$1.999`) is now a number when the
document's other figures fix "." as the decimal point (it was text). As Printed: unchanged. The self-check no
longer counts a yearless date (`03/16`, kept as text by the owner's decision) as "stored as text" on
the Legend line. Template download and Download Excel do not use these rules. No model call,
setting, database, storage or dependency change. On staging: a fuel receipt's gallons and price a
gallon are right-aligned numbers in Organized.

### T20 phase 11 (self-check): no new or changed setting

Every Organized / As Printed download and Download Excel without a template ends with a
self-check of what it built (no model call; the page words already stored). A breach adds plain
words to the Legend's first line and "self-check" rows to the Layout check; no value changes. The
template download is untouched (golden: 0 differences). No setting, database, storage or
dependency change. On staging: download Organized for a statement with a yearless date (`03/16`)
and read the Legend line "N numbers or dates are stored as text".

### T20 phase 4 (attempt 3, joined lines): no new or changed setting

One Organized rule: a line under a table row joins that row's cell only when it lies under the
cell (horizontal overlap); prose in the margin or a heading further right becomes its own row
instead of being glued into a label. No model call, setting, database, storage or dependency
change. Template download, Download Excel, Organized, As Printed: 0 differences on the golden set.
On staging: an electricity bill with a callout paragraph beside "Total Current Charges" keeps
that label in its own cell.

### T20 phase 5 (attempt 2, signs and dates): no new or changed setting

Two Organized / As Printed typing rules: a figure printed `$-11,825.72` (minus after the currency
sign) is stored as a negative number and shown with the sign where the page prints it (it was
stored POSITIVE); a month-word date shows the day digits the page prints (`Sep 09, 2024`). No
model call, setting, database, storage or dependency change. Template download and Download
Excel: 0 differences on the golden set. On staging: a brokerage or bank statement printing
`$-` amounts shows them negative and they sum as negatives.

### T20 phase 6 (attempt 2, letter-spaced words): no new or changed setting

New engine module `letter_spacing.py`; Organized / As Printed join letter-spaced letters into
words (`N O R T H` -> one word). No model call, setting, database, storage or dependency
change. Template download and Download Excel: 0 differences on the golden set. On staging: a
scanned bank statement with a spaced logo shows the bank name as words, once per page.

### T20 phase 6 (attempt 3, scan noise): no new or changed setting

New engine module `scan_noise.py`; Organized / As Printed fix two OCR confusions (`≈` for a
printed `=`, an accent the document's own spelling does not carry) and leave EMPTY, amber and
explained, a scanned cell that is junk-shaped or a figure whose two readings disagree by more
than one digit. Digital pages unchanged. No model call, setting, database, storage or dependency
change. On staging: a scanned statement shows `Deposit = 131`, `Statement period`, and any
blanked cell's note quotes both readings.

## 2. Database and storage

- **Database: none.** No model, table, column or Alembic revision changed since `b47e1ae`; `_run_migrations()` has nothing new to run.
- **Storage: none.** No key layout or backend change. Exports are still rebuilt on every download.
- **Dependencies: none** (`backend/requirements.txt` and `Dockerfile.backend` unchanged).
- Behaviour note: the page reader's perception version went 12 → 33. A layout is rebuilt from the
  document's words on each export; jobs whose words were stored by the old reader keep those words
  (no version check re-reads them), so an old job re-exported can differ from the same file uploaded again.

## 2a. Native crash: PDFium renders on worker threads (CI run #85)

- **Crash**: CI run #85 on `c8b38f8` died in the Backend tests step with a native crash (exit 139;
  `Fatal Python error: Aborted` on Linux / Python 3.11), about 14 tests in.
- **Cause**: `perception.not_drawn` renders pages through pdfplumber `page.to_image` (pypdfium2 /
  PDFium) at `NOT_DRAWN_DPI` and, for a dark candidate, at `NOT_DRAWN_CONFIRM_DPI`. PDFium is not
  thread-safe, and `perception.read_document` runs on job_worker threads (`DOCUMENT_CONCURRENCY`,
  page pools), so two renders overlapped and the process died.
- **Fix**: one process-wide lock, `backend/engine/pdfium_lock.py` (`PDFIUM_LOCK`), held for the render
  only; the PIL work runs after it is released. `tests/test_pdfium_thread_safety.py` runs a 4-thread
  render stress in a subprocess and fails on any `to_image(` under `backend/` outside the lock.
  Measured: unguarded, 4 of 10 stress runs crashed on Windows (3 of 10 on Linux); with the lock, 0 of 10.
  Cost: none measurable. `not_drawn` on a 2-page statement in a 3-document job took 0.17-0.23 s/page
  with the lock, against 0.33 s/page in the only unguarded run that did not crash (0.035 s/page alone).
- **Staging**: without this fix, `DOCUMENT_CONCURRENCY=3` (the default) would have crashed staging
  at random. Any job reading two or more files at once could kill the whole process. The process
  would take every job in flight with it, and `_release_stranded_jobs` would then fail those jobs
  at the next boot.

## 3. Rollback

Rollback commit: **`b47e1ae`** (the T8 end). Nothing to undo in the database or storage
(section 2), so rolling back is a code redeploy of `b47e1ae` (procedure in `docs/DEPLOY-RUNBOOK.md`).
Variables added since then are ignored by the old code and can stay set.

## 4. What to check on staging first, in this order

**Before any deploy to staging: the full `ci` workflow (every backend shard, `backend-split-check`, `backend`, `frontend`, `contract-and-replay`, `ocr-pinned`) must be green on the exact commit being deployed** (docs/CI_SPEED_REPORT.md).

1. **Boot log**: the line `Model calls: STRUCTURE_PLANS_AT_EXTRACTION=off ... MODEL_CALL_CONCURRENCY=8,
   DOCUMENT_CONCURRENCY=3, PAGE_CALL_CONCURRENCY=8`. If plans are `on`, a deployment variable sets it -
   decide before the first job (it costs one call per page).
2. **W-2** (`pitt_sample_w2`, no template): one job, one document. Check: four copies side by side in
   As Printed, copy 1 values in their boxes, `Ret.plan | X` kept, no bare box number as a value, the
   paragraph lines on Layout check. Cheapest check of the form path.
3. **carson** (`carson_bank_6pg`, 6 pages): page calls run (≥ `PAGE_CALL_MIN_PAGES`), every
   transaction row present, Regular and As Printed open with no `###`. Check the call log: page calls at
   most 8 at once, thinking budget 512 on page calls.
4. **Vendor list** (`mobile_vendor_list_8pg`): the sized groups (≤ 12,000 estimated output tokens each,
   no call near the 120 s timeout), one row per invoice, CHECK DATE column filled.
5. **A two-document job** (e.g. the W-2 and carson in one upload): both documents finish, results in
   upload order, the job's call count = the sum of the two single runs (the response cache does not
   cross documents), and a repeat download of the export makes no model call.
6. Only then: a template job on any of the above (the slot path is unchanged since T8, but it shares
   the concurrency limits).

## 5. Railway variables to look at (names only)

`GEMINI_API_KEY`, `GEMINI_MODEL`, `STRUCTURE_PLANS_AT_EXTRACTION`, `NO_TEMPLATE_USES_STRUCTURE`,
`STRUCTURE_OCR_AT_EXTRACTION`, `INCLUDE_PARAGRAPHS`, `REGULAR_TABLE_BORDERS`,
`MODEL_CALL_CONCURRENCY`, `DOCUMENT_CONCURRENCY`, `INFER_CONCURRENCY`, `PAGE_CALL_CONCURRENCY`,
`PLAN_CALL_CONCURRENCY`, `RATE_LIMIT_TRIES`, `RATE_LIMIT_MAX_WAIT_S`, `MODEL_RESPONSE_CACHE_SIZE`,
`GEMINI_THINKING_BUDGET`, `GEMINI_THINKING_BUDGET_INFER`, `GEMINI_THINKING_BUDGET_FIELDS`,
`GEMINI_THINKING_BUDGET_PAGE`, `SIZED_GROUP_MAX_TOKENS`, `COMPACT_ROW_ANSWERS`,
`GEMINI_MAX_OUTPUT_TOKENS`, `ENVIRONMENT`, `DATABASE_URL`, `STORAGE_BACKEND`.
