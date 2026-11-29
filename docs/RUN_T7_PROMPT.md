# RUN T7 – the Layout Engine (no-template path, As Printed download, scans, template intelligence)

You are Opus 5.5 working on branch fix/review-fixes in E:\docagent-integration. This is the last engine run before manual testing. Do the WHOLE prompt in one go, stage by stage, and report once at the end. Do not stop between stages unless a rule below says stop.

## 0. Rules (read twice)
- First action: save this prompt as docs/RUN_T7_PROMPT.md and commit. Keep docs/RUN_T7_PROGRESS.md updated after every stage (what is done, what is open, the next step). If your context is reset, re-read both files and carry on from the progress file.
- One commit per stage. No push, no merge, no PR, no deploy. No model calls (Gemini budget is nearly spent). Test with stored or stand-in model answers and say so in the report.
- Never read .env, never print secrets, never touch the Vercel project fluent-z-check, never open key CSV files in zips. Never run git checkout -- or git restore on a file you did not change yourself (in T6 this destroyed tests/reports/latest.*).
- Memory: the machine ran out of memory in T6. Run the test suite in batches (one test folder at a time, or `pytest <folder> -q -p no:cacheprovider`), close other processes, and never run the whole suite as one process.
- Everything general. No document name, vendor name, label text or number from a test file in engine code. Rules come from geometry, fonts, colours, drawn lines and the page's own words.
- Never invent a value. Every cell text is made of the page's own words (or OCR words). The existing check "every kept word is placed exactly once, nothing added" stays and applies to every new renderer.
- Report failures as failures. If something is not finished, not measured, or measured only with stand-ins, say so in the report in plain words. A stage that is only partly done is reported as partly done.
- Answer keys: do not edit a key to make a check pass. The ONLY re-keys allowed now are the 8 listed in Stage 0 step 4, each with a before/after line in the report.
- Simple words in every report.
- **The named documents are probes, not targets.** Salt Lake, carson, bank_us, neobank, vendor list, UNM, Utah, 1099 are examples that show how the engine behaves. The goal is that hundreds of other documents of the same kind come out right. So:
  1. Find the general cause of each failure (a class of layout or scan problem), fix the class, never the document. No special case for any file, label, vendor, number, page count or position.
  2. Every fix is checked on OTHER documents of the same kind: the other scan and photo pages (about 25 in the corpus), the other pay stubs, bank statements, invoices and tax forms among the 74 test documents and the 140 snapshot documents. Report for each fix: documents changed, documents better, documents worse (must be none), and a hand check of every changed cell.
  3. A fix that helps one document and changes nothing on any other is a warning sign. Say so in the report and explain why it is still a general rule, or drop it.
  4. Where an acceptance line below names a document and values, it is the example to verify, not the finish line. The finish line is the same behaviour on the other documents of that class. Report both.
  5. Add at least 3 synthetic test pages per new rule that do not come from the corpus (a different layout of the same idea), and make them pass.

## 1. What the owner wants (final, in his words, condensed)
1. With NO template there are two downloads of the same job:
   - **Regular** (what exists today, after T6): organised, compact blocks, each block only as many columns as it needs, one blank row between blocks, vendor/group key on every row, no paragraph text (listed on Layout check).
   - **As Printed** (new): the page as printed, in Excel. Same words, nothing added. Wherever the page merges, Excel merges. Blocks are spread over the page width by position. Group headings printed once (AT&T printed once; the rows under it have empty key cells until the group ends). Easy for a tax person to navigate and to compare with the PDF. Every small thing counts.
2. It must READ THE WHOLE DOCUMENT FIRST, understand its structure, and only then decide rows and columns. Rows and columns are decided together from the page geometry.
3. The code must be easy to change later: one clean pipeline with clear parts, so a new output or a new rule is a small change.
4. Scans (like the Salt Lake pay stub) must work as well as text PDFs.
5. Template path: the engine must be able to say which cells of a template are a table, which are a form, with reasons (the UI will use it later).
6. UI changes come later (T8). Only ONE small UI change is in T7: the download choice.

## 2. Findings from T6 you must fix (nothing here is optional)
- Full suite not finished; failing test test_five_amount_scan_rule_adds_zero_calls_on_26_page_fixture (passes before T6). Find the T6 commit that broke it (git bisect between the T5 head 50f9712 and the T6 head), explain the cause, fix the cause.
- tests/reports/latest.json and latest.md were lost: regenerate by a fresh replay, commit them, say so.
- carson_bank_6pg still fails (275/271 keyed): 4419* and 4451* missing; four check rows in the wrong row; page-3 header treated as furniture; (316)777-1171 and "Carson Bank" under the wrong heading; "* Indicates Break In Sequence" placed. Fix all, in general.
- mobile_vendor_list: 295877 DAUGHTRY'S LAWN CARE LLC is printed at the foot of page 3 and placed on page 4. Fix: a group heading stays with the rows that follow it, but a heading printed at a page foot is placed where it is printed, and the rows continue on the next page under it (no heading repeated unless the page repeats it).
- flowparse_bank_us: Stage B built "Statement period" over its dates (E1, dates D3:E3). The owner decided: ONE row, label in C, start date in D, end date in E, with Routing | number | Account | number in B to E. General rule to implement: a single label with its value(s) printed directly under it, inside one key/value block, becomes one row (label, then value cells to the right, right edge on the last grid column). A strip of several labels over several values (Beginning balance / Withdrawals / Deposits / Ending balance) keeps labels on one row and values on the next. Make the rule geometric (count of labels on the line), not a word list.
- flowparse_neobank: one blank row remains between row 1 and the period; remove it. The SAMPLE DOCUMENT line is kept (row 2, left). Statement lines as in the owner's spec: lumo | Statement on the right edge; period as two cells; Kite Creative Ltd on the right edge; Account | number | Sort code | number; strip Opening | £ | Closing | £ | "12 transactions" (one cell); transactions are 2 columns, two rows per record (description | amount, then date | balance), real dates and numbers.
- utah_paystub_2: verify against the PDF's own text whether the printed label is "Utah Tax" or "UtahTax" and make the key match the PDF. The hidden "Other" current value and the clipped "Total Deduction 12 (true 712)" stay flagged. Fix "Employer Name:" column alignment and Gross / Deductions / Net Pay values under Current Total / YTD.
- Not done in T6: R5 (a label wrapped over two lines with its value beside it); chart labels, lone currency signs and paragraph text are still listed on Layout check and must be handled per R10.
- Job 186 (Salt Lake scan): the earnings numbers, the taxes table, the totals row (shifted one column), Pay Rate (page: $2,032.15) and Pay Group (blank on the page) are still wrong. T6 did not build table filling for scans.
- 401: the server returns four different messages and the frontend sends every 401 to /login without saying which. Fix the frontend to show the reason, and see Stage 5.

## 3. Architecture to build (one pipeline, clear parts)
```
file ──► INGEST ──► PageModel ──► STRUCTURE ──► LayoutDoc ──► RENDERERS ──► .xlsx
          │            │             │              │            ├─ regular
   text PDF / scan     words, fonts, │      blocks, cells with    ├─ as_printed
   image, OCR          colours,      │      (row, col, rowspan,   └─ (template slot filler reads
                       drawn rects/  │       colspan, style,          PageModel too)
                       lines, fills  │       word ids, role)
                                     └─ document-level pass first, then per-page placement
```
1. **PageModel** (one canonical object, engine/page_model.py or the existing perception module extended): per page, every word with x0,x1,top,bottom, font size, bold, colour, page number, origin (text layer or OCR with confidence); every drawn rectangle and line with fill colour and stroke (tiny rectangles under 2 pt joined into box edges); images. Everything downstream reads only this.
2. **Structure analysis** (deterministic geometry first; the model's plan is a hint checked against geometry, as today). Classify each block as: table (ruled or borderless), key/value block, label-over-value strip, heading, bar (filled rectangle with text), paragraph, group heading, footnote, furniture. Document-level pass FIRST: repeated furniture, repeated table headers, tables continued across pages, group-heading patterns, the column grids a table family uses on every page. Then per-page placement.
3. **LayoutDoc** (the intermediate representation): sheet → blocks → cells with row, col, rowspan, colspan, word ids, alignment, bold, fill, role and a reason string. Nothing is written to Excel except by a renderer. A renderer never looks at the PDF.
4. **Renderers**: regular (existing logic, ported to read LayoutDoc without changing its output: regular output must be byte-for-byte the same cells as after T6 for all 140 snapshot documents, except for the stated fixes) and as_printed (new).
5. Write docs/HOW_LAYOUT_ENGINE_WORKS.md: the diagram above, each part's job, the rules with their ids (R1–R10, AP1–AP9), where to change what, how to add a renderer. This is what makes future changes easy.

## 4. As Printed – the decisions (implement, measure, and report what you changed and why)
AP1 **Columns = common refinement of all cell edges.** Collect every left edge and right edge of every cell (drawn boxes first, text extents second), cluster edges within a tolerance (start with 1.5 average character widths, tune on the corpus), and use the clustered edges as grid lines. Every cell then covers the grid columns between its left and right edge. Example: a row of 3 cells each covering two grid columns, and the next row of 4 cells, give one shared grid of the union of all their edges; each cell merges over the columns it covers. Do not create a grid line that no cell edge sits on. Merge micro-gaps (narrower than one average character) into the neighbour.
AP2 **Text with no box.** A text cell covers from its own left edge to the next cell's left edge on the same line (left-aligned) or from the previous cell's right edge to its own right edge (right-aligned, for amounts). Decide alignment per column from how the cells in it line up (shared left edge, shared right edge, or shared centre) and set the Excel alignment to match.
AP3 **Plain text with a value on one line** ("Account number 7301558842", "Opening £4,312.88", "Number of Checks 8"). Split into label cell and value cell when: a colon is followed by a value, or the line ends in a number/date/amount token and the gap before it is wider than a normal word space, or the label is followed by an aligned value column. A line that is a name or sentence ("Card payment — Fernwood Coffee") stays one cell. Never split inside a name, an address, "Box 18", "PO Box 17867" or a city + ZIP line (these were wrongly split in an earlier attempt).
AP4 **Rows.** Rows come from text baselines (and drawn row edges). A gap larger than 1.5 line heights becomes ONE blank row (never more). A cell that wraps over several printed lines is one cell merged downward (rowspan), not several rows.
AP5 **Bars.** A filled rectangle with text on one or both sides is one band: the text cells merge over the part of the bar they sit in; keep the fill colour and bold. Fills elsewhere are not copied unless they are drawn bars or table header fills. Say what you decided.
AP6 **Paragraph text** (running sentences) is included in As Printed as one merged, wrapped cell across the block width. In Regular it stays listed on Layout check.
AP7 **Group headings** (a key + name line above a group of rows, for example a vendor) are printed once, as printed. The key cells of the rows under it are empty until the next heading. A group total line stays where it is printed. A sub-line printed under a record (CHECK DATE) stays on the row below it, in the column it is printed in.
AP8 **Pages.** One sheet, pages one after another, one blank row between pages. Columns are the document-level common refinement (so a table continued on the next page keeps the same columns). Page furniture is removed by the existing T5 rule and listed with its reason on a Layout check sheet. If the document-level grid needs more than 60 columns, report the number and the document; implement a fallback (separate sheet for pages with a different layout) only if the corpus needs it.
AP9 **Look.** Excel column widths follow the grid line distances, scaled so the page fits about 110–130 characters wide; row heights follow line heights; bold and relative font size as printed; no other colours. Numbers are numbers, dates are dates, leading zeros kept as text, trailing negatives and brackets handled (rules R8).
Fidelity checks (write them as tests that run on the whole corpus, not only the 9 files):
 a. **Words:** the multiset of words in the cells equals the kept page words (excluded words listed with reasons).
 b. **Order:** for any two cells on a page, if A is left of B on the same text line then col(A) < col(B); if A is above B in the same column then row(A) < row(B).
 c. **Overlap:** no two merges overlap and no two cells share a position.
 d. **Open:** the file opens with openpyxl and converts with LibreOffice without a repair message.
 e. **Look:** render 5 documents (UNM, mobile vendor list page 1, carson page 1 and the page 3/4 change, neobank, bank_us) to PNG through LibreOffice and LOOK at them next to the PDF page image. Write what differs. Fix what is wrong.

## 5. Stages (in this order; priority is top to bottom, so if you run short, the top stages must be finished)

### Stage 0 – make the base clean
1. `git status` must be clean (commit or report anything that is not yours).
2. Find and fix the failing acceptance test (bisect T5 head 50f9712 .. T6 head). Report the cause.
3. Run the full backend suite in batches and the frontend tests. Report real numbers per folder. Regenerate tests/reports/latest.*.
4. Re-key exactly these items, because they contradict decisions the owner made: flowparse_bank_us (Routing line as label/value pairs; "Account number 7301558842" as label + value; date range as two values), flowparse_neobank (two-column transactions with real dates and numbers; SAMPLE DOCUMENT line kept), mammoth_2pg (date range as two values), long_digital_25pg (date range as two values), unm_paystub ("1 University of New Mexico" as one cell), utah_paystub_2 (spelling as printed in the PDF). Write each before/after in the report. Report the dev and heldout scores before and after.
Done when: suite complete and green (or each red test explained), scores reported.

### Stage 1 – PageModel and the technology choice (time-boxed spike, then decide)
1. Extend perception so every page has the PageModel above (words, fonts, colours, drawn boxes and fills, lines). Unit tests on UNM: first table 9 columns at x = 58, 122, 175, 208, 233, 305, 355, 410, 458, 506; "Leave Type" box 58–305 and "Balance" box 305–506.
2. Research and decide, with measurements, how to find table structure. Evaluate (time-box about 1 hour each, only what installs on Railway's CPU image and is permissively licensed): the geometry you already have; pdfplumber / PyMuPDF find_tables; Camelot (lattice and stream ideas); img2table (OpenCV ruled-line detection + OCR, also borderless); OpenCV morphological line detection for scans; a Table Transformer model (only to say whether it is worth its size and cost, do not adopt a GPU or large-model dependency). If you have web access, read the current docs and licences; if not, say so. Pick by measured result on the corpus (cells correctly placed), cost, size, determinism. Write the decision and numbers in docs/ADR_layout_technology.md. Prefer deterministic geometry with no model call. Do not add a dependency without saying its size and licence in the report.
Done when: PageModel tests pass, ADR written, counts of boxes/lines/words per corpus file reported.

### Stage 2 – structure analysis, LayoutDoc and the grid solver
Build blocks/roles (section 3, item 2), the LayoutDoc, and the AP1–AP4 grid solver with spans. Document-level pass first. Tests: UNM "Leave Type" spans A–E and "Balance" F–I of its grid; "Earnings" spans its first columns; a synthetic page (7 columns, then 3 values, then 5 values) gives one shared grid where the 3 and the 5 spread over it by position; a row of 3 cells each covering 2 columns followed by a row of 4 cells gives the union grid and correct merges (write this exact case as a test). Report grid size per corpus file.

### Stage 3 – As Printed renderer and the download choice
Implement AP5–AP9 and the fidelity checks. Export route: layout=regular|as_printed (default regular), works from the stored perception and stored plan. Regular must not change (compare cell by cell on the 140 snapshot documents; list any difference). Frontend: ONE small change, in the existing download control add a choice "Regular" / "As Printed" (a dropdown or two items in the existing menu), calling the same route with the parameter. No other UI work. Frontend lint, typecheck and tests must pass. Report per file for the 9 files: cells compared with the PDF, differences left.

### Stage 4 – remaining Regular fixes (section 2)
Carson (all items), vendor list page-3 foot heading, bank_us one-row rule, neobank blank row, utah items, R5 wrapped labels, R10 (chart labels, lone currency signs, paragraphs). General rules only. Report before/after per file and the position-check scores.

### Stage 5 – scans and the templated path
Job 186 is the acceptance document (saltlake_paycheck.pdf, page 2 is a scan). Using the technology chosen in Stage 1:
1. For a scan page: find ruled boxes and lines by image processing, build the cell grid, OCR each cell (and keep the grayscale-versus-colour choice from T6), and produce PageModel words with positions. For borderless parts use the word positions with alley analysis.
2. The template slot filler reads PageModel only, and fills a slot by geometry (label position, then the value to its right or below it, in its own column). The model only confirms or fills what geometry cannot; text it returns that is not in the page words is rejected. Side-by-side tables are separated by the gap and by their own heading.
3. Acceptance, first on the class (all scan and photo pages in the corpus: report slots or cells correct before and after, per document, none worse), then on the example job 186 with the T6 stand-in answer (these values show the behaviour; do not build anything that only fits this page): earnings rows with their numbers, the taxes table (Fed Withholding, Fed MED/EE, Fed OASDI/EE, UT Withholding), the three deduction tables with their own labels and values, the totals row in the correct columns (Total Gross 2,069.65 | Fed Taxable Gross 1,937.92 | Total Taxes 421.03 | Total Deductions 134.25 | Net Pay 1,514.37), Pay Rate $2,032.15, Pay Group blank. Report slot by slot. A value read from OCR with low confidence is "Unverified", never "Low" just because there is no text layer.
4. 401: return a machine-readable reason with every 401 (expired, invalid, user inactive, signed out everywhere). The frontend shows a one-line message for each ("Your session expired, sign in again" etc.) and keeps the user on the page they were on where it is safe. Add tests. Do not extend token life without saying so.
5. Report per 2.0 template: slots filled / total with the dev stub provider (say it is not accuracy).

### Stage 6 – template intelligence for the future UI (engine side only)
The owner wants the template editor to know what is a table and what is a form, with reasons, because the old blue/green dots were removed and the current green dots are not reliable.
1. Add POST /api/templates/analyze (or extend /api/templates/shape): input a template grid; output per cell a role (label, slot, table header, table body, form field, section title, static), per region type (table or form) with a confidence and a short reason in plain words ("header row of 6 labels with 30 empty cells below it"), and a list of problems the user can fix. Reuse template_shape.compute_shape; do not duplicate it. Tests on all 20 2.0 templates and on a few hand-made edge cases (side-by-side tables, a matrix beside a form block, a lone label above a table).
2. Multi-sheet templates, backend only: design the data model (description JSON gains `sheets: [{name, cells, ...}]`, old single-sheet templates keep working untouched and load as one sheet), make shape/analyze/extraction work per sheet, and an export with one tab per sheet. Write the design in docs/ADR_multisheet_templates.md. If you cannot finish it safely, finish the design and the loading of old templates and say exactly what is left. Do not touch the template editor UI.

### Stage 7 – final verification and report
1. Re-run everything after your last code change: full backend suite in batches, frontend lint/typecheck/tests, position check (dev and heldout), the layout snapshot on all 140 documents, the contract-and-replay tests, the template harness replay.
2. For the 9 files (mobile_vendor_list_8pg, carson_bank_6pg, mammoth_2pg, flowparse_bank_us, flowparse_neobank, utah_paystub_2, unm_paystub, plus saltlake_paycheck and irs6744_1099NEC_1099K_garcia) in BOTH Regular and As Printed: cell-by-cell comparison with the PDF, differences listed one by one.
3. Look at the 5 rendered images (Stage 3e) once more.

## 6. Final report (one message, in this order)
1. One-paragraph summary: what works, what does not.
2. Per stage: commit hash, what was done, done-criteria result, measured with real data or with stand-ins.
3. Per file, Regular and As Printed: cells compared, differences left (one by one).
4. Job 186 slot by slot; job 187 slots filled / total.
5. Per 2.0 template: slots filled / total (stub), and what is not measurable.
6. Technology decision (ADR) in five lines, with the numbers that decided it, and any new dependency with size and licence.
7. Everything that failed, was skipped, was only measured with stand-ins, or that you are unsure about.
8. Every key or test change with the reason. Test and score numbers before and after.
9. What the owner should check by hand first, ordered by risk.
Then stop and wait for the owner's go-ahead. Do not push or deploy.
