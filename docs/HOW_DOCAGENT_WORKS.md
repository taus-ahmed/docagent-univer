# How DocAgent works — from upload to every download

The real flow as the code runs it on `fix/review-fixes` (after Run T). For
each step: **where** (file · function), **model?** (does it call Gemini),
and **what it decides**. Companion documents: `ENGINE_ARCHITECTURE_V2.md`
(the three layers), `ORGANIZED_LAYOUT_SPEC.md` (the Organized rules),
`ENGINE-RESULT-CONTRACT.md` (the result dict), `OCR-READER-SEAM-DESIGN.md`.

Three downloads come out of one job:

| download | request | built from |
|---|---|---|
| **Regular** | `GET /api/jobs/{id}/export` | the stored extraction (model answers, verified) |
| **Audit** | `GET /api/jobs/{id}/export?include_audit=true` | the same, plus the Source and Review status columns |
| **Organized** | `GET /api/jobs/{id}/export?layout=organized` | the stored source PDF, re-read; the extraction is not used |

Plus the per-file ZIP (`/export/zip`), and the two older exports in
`export.py` (`POST /api/export/combined`, `/api/export/perfile`).

Every one of the three takes `sheets=combined` (the default: all documents on
one sheet, each its own block) or `sheets=per_document` (one sheet per
document) - RUN T19, step B1a. A job with one document is the same file either
way. In the app the switch "Put each document on its own sheet" sits where the
user downloads (the results page and the History page share the one sidebar,
`components/extract/JobResultsLayout.tsx`): off by default, shown only for a
job of two or more documents, remembered for the browser (`localStorage`,
never stored on the job), read at download time, so flipping it costs nothing
and starts no extraction. For a register template the switch is greyed and the
page says in one sentence that the documents are rows of one table.

---

## Part A — upload and extraction (shared by Regular and Audit)

| # | step | where | model? | what it decides |
|---|---|---|---|---|
| A0e | Choose pages (T19) | `frontend/components/extract/PagePicker.tsx`, rules in `frontend/lib/pagePicker.ts`; the pictures from `POST /api/extract/page-count` with `thumbnails=true` (`app/services/uploads.py` · `page_thumbnails`) | no | Every PDF added to the upload list shows its pages as small pictures with a tick on each, all ticked, BEFORE extraction starts - the same picker with a template and without one. "Select all", "Select none", a range box (`1-3,5`). An image or a one-page file shows no picker; a file with no page ticked cannot start (one sentence beside it). The choice goes with the upload as `selected_pages`, one named entry per file (A1); nothing is sent when every page of every file is ticked. A page not ticked is not read at all (A6). The job list and the results page say "Read pages 1, 2, 5 of 6"; the review dialog lists only the pages that were read, in the file's own numbering |
| A0f | View pages large (T21) | `frontend/components/extract/PageViewer.tsx`, rules in `frontend/lib/pageViewer.ts`; the pictures from `POST /api/extract/page-count` with `width` and `pages` (`app/services/uploads.py` · `viewer_pages`) | no | The picker's View button opens a full-screen modal (focus kept inside, Esc or Close, focus back on View): one large page fitted to the width with zoom, previous/next and arrow keys, a strip of the small pictures, and the picker's own ticks, Select all/none and range box - one state, so the picker shows the viewer's choice at once. The last tick cannot be removed there (one sentence says why). Only the page on screen and its two neighbours are drawn large, fetched once per page and size; the server rounds the width up to 480/800/1200/1600 px and caches per firm. Local render, no model call. |
| A1 | Upload | `app/api/routes/extract.py` · `upload_and_extract` → `_start_extraction_job` | no | the tenant (from the token, never the form), the template (`load_template_for_user`), page selection, page limit; refuses a disabled demo upload |
| A2 | Store the files | `app/core/storage.py` · `save_upload` | no | the storage key `clients/{client}/jobs/{job}/source/{file}`; a write that fails raises |
| A3 | Start the job | `_start_extraction_job` → `threading.Thread(target=job_worker._run_extraction_sync)` | no | the job row (`pending`), the options (categorize / summary / anomaly; "graphs" never reaches the server) |
| A4 | Per document | `app/services/job_worker.py` · `_run_extraction_job` → `_resolve_source`, `_open_locked_pdf` | no | which file is read, the password (memory only), cancellation between documents |
| A5 | Route by file kind | `job_worker._extract_with_template` (PDF and image alike) → `_extract_with_template_inner` → `engine/extractor.py` · `run_extraction` | no | image-only fallback (`_extract_image_with_template`) is used only when every engine record failed |
| A6 | Read the pages | `engine/core/preprocessor.py` · `preprocess_file`; per page `engine/text_layer.py` · `read_page` | no | the words with x/y, size and font, grouped into lines; shredded text layers rebuilt; wrapped figures repaired; fillable-form values written into the text (`acroform_field_values`); per-page origin native/OCR |
| A6a | Pages the user did not tick (T19) | `preprocess_file(pages=…)`, `extractor._run_extraction`, `perception_store.read(pages=…)`, `template_fit.apply(pages=…)` | no | The page choice is PER FILE (`selected_pages` on the upload: one list for every file, or one entry per file in upload order; a list naming every page is no choice at all). A page not ticked is NOT READ: no text layer, no OCR, no picture, no form field, not stored for Organized / As Printed, not named by the template check. The lists keep one entry per FILE page (empty, origin `skipped`), so every page number stays the document's own. The result says `selected_pages`, `pages_not_selected`, `file_page_count` and one plain line ("Pages 3, 4, 6 of 6 were not selected and were not read."), which the Layout check repeats. The job remembers the choice (`page_choice` mark; the job list says "pages 1, 2, 5 of 6"); a re-run and the review keep it; the page count the quota charges is the selected pages |
| A7 | OCR where there is no text | `engine/ocr_source.py` (reader seam), `engine/image_cleanup.py`, `engine/micr_reader.py` | no | the same word list for scans and photos; a cheque's MICR band read and checksum-verified |
| A7a | Where scans are read (T18) | `engine/scan_worker.py`, `engine/job_progress.py` | no | drawing, OCR and the second reading run in a separate process, one page at a time, the oldest job first. If that process runs out of memory the page is read again once, then the file fails with a plain reason; the server goes on. The job list says "Waiting (2 ahead of you)", "Reading page 3 of 10, about 1 minute left". Page pictures are kept in temporary files |
| A7b | Two readers on a scan (T16) | `engine/ocr_rapid.py`, `engine/two_readers.py` | no | RapidOCR reads the page words; the model reads the page picture without seeing them. A value is believed when both say the same; one spot is re-read enlarged to settle a small difference; otherwise the model's reading is written, flagged, with both readings in the comment. A text layer that does not match the picture is distrusted and the page is read by OCR |
| A7c | Is it the right label? (T16) | `engine/label_check.py` | no | The words printed next to a value are compared with what the template asks for; a value found next to a clearly different label is flagged in plain words, both labels named. `completeness` counts what the template asked for and what was found (shown on the Legend) |
| A7e | Scans in the layout downloads (T17) | `engine/two_readers.py`, `app/services/excel_organized.py` | no | Organized and As Printed get the same rule: a figure from a machine-read page that a second reader did not confirm is written and flagged, with both readings in the comment; what the second reader saw and the first did not is said on Layout check; a coloured stamp is flagged as a stamp |
| A7f | One printed value under two labels (T17) | `label_check.claimed_twice`, `slot_extractor.verify_span(siblings=...)` | no | two template cells may not hold the same printed figure when the page prints it next to only one of their labels: the other is flagged. A figure next to a box number is checked against that box's label |
| A7g | One table, many documents (T17) | `template_shape.one_table`, `excel_slot.py` | no | a template that is one table and nothing else gives ONE continuous table for the whole job, with the source document beside each row; any other template keeps one block per document |
| A7d | Second opinion (T16, off) | `engine/second_opinion.py` | only if `SECOND_OPINION_SLOTS` > 0 | Asks again, in a separate call, about a few values already flagged |
| A0 | Your own Excel as the template (T16) | `app/services/template_import.py`, `excel_template.py` | no | An uploaded .xlsx/.csv becomes a template: tables, cells to fill, examples, formulas, formats, several sheets. The download is written back in that layout, formulas moved to where the rows really are |
| A0b | A FILLED Excel as the template (T18) | `app/services/template_structure.py` | no | A file that holds data gives its SHAPE: labels, headings, formulas and formats stay, every value is emptied and filled in from each document (`fill` in the grid names the label of such a cell), a repeating block of 1 to 4 rows becomes one grey example record. A doubtful text is emptied: an empty cell is seen, a wrong word is not. "Keep my cell contents as typed" turns it off. A file without data is imported as before. Nothing else of the old document stays: a tab or a table named after it gets a plain name, and a "formula" that only holds its figures or names becomes a cell to fill in. The editor shows what there is to check beside its cell (`template_shape.cell_notes`) |
| A0c | A filled file is its STRUCTURE (T19 0B) | `template_structure.Structure`, `template_import._Sheet.grid` | no | A list under a row of headings is ONE table named by that row; a subtotal or group line, a cut description or a page's own line inside it does not end it, and no column name is ever invented from data (a column nobody headed is called "… (no heading)"). Page numbers, page labels and count lines ("90 INVOICES") are furniture: emptied, never labels. The example row is EMPTY (number formats and styles stay). The layout is compacted: rows and columns that only held data go, a blank row of the file between two kept rows stays once, nothing empty leads. The banner's count = the cells read − the cells typed in the template (`cellsRead`). Acceptance for any workbook: `tools/t19_import_check.py`. T20 P8: a long cell holding a label with its own colon and words after it ("<instruction>: <options/answers>") never heads a table (`_INNER_LABEL`); a DocAgent download (it has our Legend) is one read document, so a value beside a label in it is emptied, never kept as an example. T21 P7: a listing printed in GROUPS (a one-cell head line, records, a closing label line such as `<label>: <date>` after each, a blank) stays ONE table: at a label line of at most 2 cells, if within 4 rows a record like the first one follows and every line between holds at most 2 cells inside the listing's columns, the list goes on; those lines are the group's (`Structure.group_lines`), never records. T21 P7 (run 66): titles over label/value PANELS side by side are no table (every figure of the rows beneath stands in a column no heading stands over); a heading printed over TWO lines whose words stand in different columns (`Annual` above `Percentage Rate`) is ONE table, written as a one-row record band (`headRows` 2, `heads`), each column named by the words over it or one column beside it that the word's own line leaves unheaded (a word that could name two columns, or a column nothing names, leaves it as before) (`Structure._two_line_head`). T21 P7 (run 67): the look for more records under a listing's totals (≤ 12 rows) ends where the listing's own headings are printed again - another table begins there (`HEADS_AGAIN_END`; sections each headed `Description | Amount` were read as one list running through the next section's title and heading). T21 P7 (run 71): panels side by side whose headings START AGAIN with no blank column between them (`Date | Amount | Date | Amount`, `Description | Current | YTD` x3) are one table each - a heading equal to the segment's first heading parts the segment (`Structure._joined`); a two-column heading (`Leave Type | Balance`) is read at its OWN cells, so a heading or figures merged across columns give the same table as unmerged ones; (run 72) a line of 2+ words the sheet prints whole 3+ times (`Description | Previous Year | Current Year` over every section) is a heading: never read as headings down the side, and over a section of ONE record every word stays (`Structure._word_lines_again`, `TURNED_AGAIN`) |
| A0d | An OLD template that holds typed values (T19 0B) | `template_structure.data_cells` / `without_data`, `template_parsing._parse_template`, `POST /api/templates/shape` → `looks_like_data` | no | The same classifier runs over a saved grid (the engine's own tables claimed first): a typed cell it calls a value is not read into the prompt and not copied into any download, unless the person marked it (`typed` on the grid). A text the template itself uses as a LABEL is never data (T19 phase 4): a text with an empty cell to fill beside or beneath it (and no text just before it on its row), a heading of a table of 3+ columns with empty rows under it, and a table's title on the line above it - a label may hold a date, a year or a box number ("Box 3. Benefits Paid in 2026", "9"). The editor asks: "N cells in this template look like data. They are not copied into your results. Empty them? [Empty them] [Keep them]". The stored template is never changed by the server |
| A8 | Unreadable? | `extractor._unreadable` | no | a file with nothing readable fails here, before any model call |
| A9 | One file, many documents | `engine/doc_boundaries.py` · `split` (from `extractor._run_extraction`) | no | where a new document starts (repeated title + changed reference; page n of N); undecided boundaries are said, not merged |
| A10 | No template → design one | `extractor._infer_template_data` → `engine/shape_inference.py` · `infer_template` → `build_grid` | **yes** (one call, temperature 0) | the inferred fields, tables and columns; section lists, group columns and stacked headings detected by code are handed to the model as facts; batch documents of one kind share one schema |
| A11 | Template → shape | `engine/template_shape.py` · `compute_shape`, `choose_path` | no | labels vs slots (a cell with text is a label, an empty cell a slot), bands, coverage, whether the template can be served (fails loudly if not) |
| A12 | Fill the slots | `engine/slot_extractor.py` · `run_slot_extraction` → `build_prompt` → `ask` → `extractor._llm_json` → `connectors/llm_router.py` · `LLMRouter.extract` → `connectors/gemini_client.py` · `GeminiClient.extract_data` | **yes** (one call; page-at-a-time for long documents) | every slot's value and the quote it was read from; a response schema over 28 field slots is not sent; a 400 is logged with its cause and retried without the schema |
| A13 | Recover lost pages | `slot_extractor.recover_lost_pages` | **yes** (only when a page prints rows the answer lacks) | which page to ask again, naming its lost lines |
| A14 | Ground every value | `slot_extractor.verify_span`, `text_layer.canonical_value`, `matches_loosely` | no | is the quote printed and the value inside it (spacing ignored, numbers as whole printed numbers); ungrounded ⇒ that cell Low, never the row's other cells |
| A15 | Place every table cell | `text_layer.column_bands`, `check_placement` | no | does the value sit under its own printed heading; misplaced ⇒ Low, kept |
| A16 | Rows | `slot_extractor` · row identity (`source_occurrences`), `select_region`, `attach_tail_rows`, `order_grouped_rows`, `fix_stacked`, `split_total_rows`, `split_opening_rows`; `engine/row_groups.py` · `apply` | no | duplicates dropped (visibly); one region per band; a dateless, amountless tail line joins its row; side-by-side groups in page order; stacked sub-fields put back by line; the table's own total line left out; group line identifier and name written from the page |
| A17 | Columns the template lacks | `slot_extractor.unasked_amount_columns` | no | a printed amount column whose figures no value holds is named in a flag |
| A18 | Checks by family and by rule | `engine/validators.py` · `run_checks` (+ `bank_`, `invoice_`, `payslip_`, `cheque_`, `receipt_validators`, `rules.py`) | no | arithmetic: balances run, totals add, figures equal words; a failure marks the values Low with a reason |
| A19 | Derived totals | `slot_extractor.derive_totals` | no | a total not printed but equal to the sum of a column of its rows is `derived`, not Low |
| A20 | Conservation and completeness | `engine/conservation.py` · `check`; `engine/source_inventory.py` · `coverage` | no | every structural figure printed is held, named or raised as an attention reason; empty slots the page answers are "empty and flagged" |
| A20b | A printed row that reached no cell (T18) | `engine/row_coverage.py` | one more call, only when 2 or more rows of a page are missing | a printed line that stands in the columns of a table's rows and is in none of them is asked for again, then named on the Legend (NEEDS ATTENTION) and counted in the summary. Works on lists without amounts. Tables of fewer than 4 rows or of two plain columns are not covered |
| A20c | A list that goes on over the page (T18) | `engine/doc_boundaries.py` · `_running_head` | no | a page that opens with the table's headings again, without the title, belongs to the same document, whatever numbers its rows carry |
| A20d | Scans: a third reading (T18) | `engine/third_reader.py`, `engine/self_check.py`, `two_readers.reconcile_perception` | no | in Organized and As Printed the job's own extraction is compared with the two OCR readings of every scanned page: two of three decide, the other stays in the comment. Check digits (routing, IBAN, card), balances and sums prove a figure. All three differ: coloured, with all readings |
| A20f | Text the page does not show; a tilted block (T21) | `engine/hidden_text.py`, `engine/tilted_text.py`, called by `perception.read_document`; `hidden_text` also by `text_layer.PdfplumberSource` | no | All downloads: text cut off, painted over or printed in the colour of its own ground is not read (Layout check says how many words, never which), and (Organized and As Printed only) a block printed at a small tilt is read straight. Since owner decision N2 the model of the template download and Download Excel is not given such text either, nor is a value checked against it |
| A20g | Columns the page draws (T21) | `engine/drawn_table.py`, called by `structure_geometry._table_region` and `as_printed` | no | Organized and As Printed only: a ruled heading row names the columns; rules in HOW_LAYOUT_ENGINE_WORKS.md |
| A20h | Column ladder; a text set over another (T21) | `engine/column_ladder.py`, called by `as_printed.build` and `structure_engine._ladder`; `engine/overset.py`, called beside `leaders.split_leaders` by both | no | Organized and As Printed only: columns the page does not print go, figures on one printed edge share a column, a title printed over the end of a date is a text of its own; rules in HOW_LAYOUT_ENGINE_WORKS.md |
| A20i | Records of a drawn text table; a sheet wider than its page (T21) | `engine/ruled_rows.py`, called by `excel_organized.structure_result`; `engine/column_squeeze.py`, called by `as_printed.build` | no | Organized and As Printed only (the second: As Printed only): a ruled row is one record; columns go while the sheet is wider than its page prints |
| A20j | An amount broken over two lines in its box (T21) | `engine/broken_figures.py`, called by `structure_engine`; `as_printed._wrapped_figures` | no | Organized and As Printed only: the two halves are one number, on the row of its label |
| A20e | Scans: a row that slipped a line (T18) | `engine/two_readers.py` · `mixed_rows` | no | every figure of a row is on the page, but on the line of ANOTHER row's name: the row is written and coloured red ("The page prints this on another line"), in Download Excel only |
| A21 | No-template names | `engine/printed_names.py` · `column_renames`, `field_label`, `apply` | no | a column takes the heading the page prints over it (only when unambiguous); an unprinted name is marked inferred. T18: a label is only the words beside the value (not the next column's), and a bare `Date`, `No` or `Total` does not replace a name that says more |
| A22 | Confidence and review | `slot_extractor.confidence_for`, `review_metadata`; `app/core/confidence.py`; `app/core/review.py` | no | the six levels (high, grounded, unverified, low, edited, derived), review reasons, `needs_review`, document state |
| A23 | Does the template fit? | `engine/template_fit.py` · `apply` (end of `run_extraction`) | no | a form the document prints that the template does not cover is named |
| A24 | Options | `job_worker._post_categorize`, `_post_summarize`, `_post_anomaly` | **yes**, only when the option was chosen | categories, a summary, anomalies |
| A25 | Save | `job_worker._run_extraction_job` → `DocumentResult.set_extracted_data`; `_persist_failure`; `_flag_batch_duplicates` | no | the stored `extraction_json`; the job's terminal status (completed / partial / failed); a failed document carries `failure_reason` from its own attempts |

The review screen and edits read and write that stored dict
(`GET /jobs/{id}/results`, `PATCH .../fields/{ref}`, `PATCH .../rows/...`,
`POST .../approve`); no model call.

## Part B — Regular and Audit downloads

| # | step | where | model? | what it decides |
|---|---|---|---|---|
| B1 | Request | `extract.py` · `export_job_excel` (`layout=template`) | no | demo exports carry no provenance; Audit only adds `include_audit=true` |
| B1a | One document or many (T19) | `app/services/excel_download.py` · `build_results_workbook` | no | Built at download time from the stored results, never stored. ONE document (or a register template, below): written as before. TWO OR MORE: each document is written ALONE by the writer of B2, then put together (`excel_blocks.py`). `sheets=combined` (the default): every document's sheet copied, in upload order, onto ONE sheet `All documents` as its own BLOCK starting in column A at the next free row, using only its own columns and rows, with exactly ONE empty row after every block (the last too); nothing is added above a block; values, number formats, fonts, fills, borders, alignment, merged cells, row heights, comments, review marks and formulas (rewritten to the block's rows) are copied; each column as wide as the widest block needs. A sheet that would pass Excel's row limit continues on `All documents (2)`, said on the Layout check. `sheets=per_document`: one sheet per document, named from its file (unique, 31 characters, no character Excel refuses), cell for cell the one-document download. Download Excel no longer groups documents by inferred shape. The `Layout check` sheet lists where each document is (file name, sheet, first row, last row). A REGISTER template - one table and nothing else (`template_shape.one_table`, `excel_download.is_register`; a title above the table is allowed) - keeps T17's one continuous table whatever the switch says; `GET /api/jobs/{id}` answers `register_template`. The same switch serves Organized and As Printed (C2) |
| B2 | Which writer | `app/services/excel_slot.py` · `_write_excel` (templated: routes on the stored `template_type`) or `_write_inferred_sheets` (no template: the template the engine inferred for the document) or `_write_flat_table` (nothing to build from) | no | `slot` → `_write_slot_excel`; legacy jobs → `excel_legacy` writers |
| B3 | Write the cells | `excel_slot._write_slot_excel` → `put` | no | each value at the address it was asked for; dates as dates (`excel_date`); money as numbers with the printed notation (`excel_cells.coerce_cell_value`, `cell_format`: symbol, decimals, brackets, a trailing minus shown trailing); identifiers as text (leading zeros; a column with a zero-padded value is text throughout) |
| B4 | Tables | `_write_slot_excel` (band layout, `_band_layout`) | no | a band written with its actual row count; rows below move; subtotals interleaved (`row_groups.rows_with_subtotals`) |
| B5 | Marks and comments | `excel_slot` · `attach`; `excel_cells.provenance_note`; `review.export_mark` | no | a comment quoting the source words and page; review fills on every value a person still owes a look; "COLUMN NAME / LABEL INFERRED" on engine-chosen names |
| B6 | Audit columns (Audit only) | `_write_slot_excel(audit=True)` | no | the **Source** column (`file · p.N`) and the **Review status** column per row |
| B7 | Look and widths | `excel_cells._apply_cell_style`, `_fit_columns` | no | the template's merges, borders, fills; every written column gets a width |
| B8 | Legend | `excel_cells._add_review_legend` | no | the counts per document of what needs review |

ZIP: `export_job_zip` writes the same workbook per file. `export.py`
combined / per-file write openpyxl directly from the stored dicts.

## Part C — the Organized download

Run T20 phase 1: Organized and As Printed decide "does this column earn its place" with ONE
function (`engine/column_fold.py`); a statement's item amounts and its totals are two columns
in both downloads (`structure_engine._amount_levels`), never folded into one.
Run T20 phase 2: As Printed puts items that overlap vertically on one row (`engine/printed_rows.py`);
Organized places a field printed on a record's second line by its horizontal position, and finds
total rows by arithmetic, not by label words.
Run T20 phase 3: in Organized and As Printed numbers are right-aligned, text left, table dates
left, the shallowest label of a block has no indent, a one-line text widens its column instead of
wrapping (cap 100), and a page-centred title in As Printed is centred across its columns without
a merge. Every used column of every sheet has a width, also in Download Excel without a template.
(Phase 3 resumed: the 100 cap is per column, so a long one-line text widens the empty columns it
runs into instead of wrapping; a label the page prints on two lines is one Organized cell holding
the page's line break; text stacked one letter per line is one run.)

Run T20 phase 4: Organized and As Printed write each cell in the page's own printed font size
(half-point steps), bold where most of its printed words are bold, and in the page's text colour
(red negatives in Organized too); a line drawn in an annotation's colour is not copied as a border.
Phase 4 attempt 2: an Organized heading written from a label text (a table heading whose words sit
in no column, a record's sub-line heading) takes the font of the words that print that text; a
heading DocAgent derives ("Number", "Amount") takes the printed size of its table, never 11 pt.
Phase 4 attempt 3: in Organized a line printed under a table row joins that row's cell only when
it sits under the cell; prose beside it or a heading further right gets its own row, so a bold
label is never one cell with unrelated text.

Run T20 phase 5: Organized shows dates and figures in the notation the page prints (the same rule
As Printed uses); a ticked box is written `✓` and an empty box as nothing (no "checked" / "not
checked" words); digit-string identifiers stay text without Excel's green "number stored as text"
marker (layout downloads only). Phase 5 attempt 2: a figure printed with its minus after the
currency sign (`$-11,825.72`) is stored NEGATIVE (it was stored positive) and shown as printed; a
month-word date keeps the day digits it prints (`Sep 09, 2024`, `9 Oct 2026`).
Run T21 phase 7 (run 70): a figure with exactly three decimals (`13.100` gallons, `$1.999` a
gallon) is a number in Organized and (run 71) in As Printed - there typed only after every column is
set, in the cell its text stood in, so it adds no column (run 72: in its FIRST cell only - the span its
text overflowed into is dropped, a figure is never merged, I11) - when the document's other figures show "." is its
decimal point (`1,234.56`); with no such evidence it stays text as printed. A yearless date
(`03/16`) stays text and the self-check no longer calls it "stored as text".

Run T21 phase 7B (run 76): in As Printed a thin line drawn ACROSS a label (a callout's pointer)
no longer cuts it into two cells; in Organized and As Printed a label that opens with a colon word
and has one figure after it on its line (`Less: Accum. Depreciation  $118,800`) is one label.
Run 91: in Organized a form's title printed beside its boxes (`Interest Income` beside box 1)
stands on the form row it is printed level with, not on a row of its own above or under the form.

Run T20 phase 6: Organized, As Printed and Download Excel WITHOUT a template end with a
completeness check against the page words stored when the job ran (no model): a page whose text is
mostly not in the file is named as not read, and every printed amount that is in no cell is quoted,
on the Layout check (Download Excel gets one even for a one-document job). The Legend's first line
counts both. The template download is unchanged.
Run T20 phase 7: in Organized and As Printed a figure that the page's own column proves a total
(it equals the sum of the figures above it; non-zero, with cents or at least three digits) is not
marked when the only doubt about it is a failed arithmetic check (totals, balance, identity) or two
scan readers that disagree. The failed check is said on the Layout check in plain words; a reading
note stays on the cell without a fill. Download Excel and the template download keep their marks.
Run T20 phase 9: an icon glyph (a character no reader can name) no longer keeps a page's margin
labels in a column of their own in As Printed / Organized; a scan "date" put back to its text in a
column of amounts is left-aligned like other text.

Run T20 phase 10: a negative amount printed with a typographic minus (`−£4.60`) is shown with
that same sign in As Printed / Organized (the value is unchanged). `tools\coverage_check.py`
counts, for any source and workbook, every printed amount as in a cell, listed, or missing.

Run T20 phase 6 (attempt 2): a heading or logo printed with wide letter spacing
(`N O R T H   B A N K`) is written as its words (`NORTH BANK`) in Organized and As Printed,
the same way on every page, instead of one letter per word. Download Excel and the template
download are not touched.

Run T20 phase 6 (attempt 3): scan noise in Organized and As Printed. On a scanned page an
`=` that the reader returned as `≈` is written `=`, and a word that differs from the
document's own spelling only by an accent (`períod` beside `period`) takes that spelling.
Digital pages are not touched.

Run T21 phase 4: a figure of a scan is never left empty because its readings differ (until
now it was). Where the first two readings of a spot disagree, the spot is cut out, enlarged,
levelled and shown in other contrasts to both OCR engines, and the readings vote. A figure
both engines settle on is written with no colour and a note; one they do not settle is
written as the best supported reading says, filled amber, with the readings in its note.
No model is called. A reading replaces the first one only when it has more than half of the
votes; when it does not, the cell keeps the first reading and its note says what the
enlarged readings say, so the reviewer sees both.

Run T21 phase 4, step 3: a picture placed on a page that has a text layer (a pay stub, a
statement or a form pasted in as an image) used to be read by nobody: its words were in no
download. It is now read by OCR when the job reads the file and laid out as a page of its
own right after the page it stands on ("page 4 (picture 1)" on the Layout check), marked
for review as a scan is. A logo or an illustration is left out and listed. A line a scan
repeats at the top of every page is left out after its first page, as on a digital page.

Run T21 phase 4, run 36: a heading printed over the gap between two column headings (`YTD`
over `Hours` and `Earnings`) is a heading over both, not a column of its own; before, it
pushed a pay stub's total row one column to the left. Runs 38-39: not for a word on the
heading line itself (a line read as two), nor where two such words stand side by side over
one gap; and in As Printed a scan leaves a blank row only where its page has a gap (an OCR
line's ink height is put in type terms first). Run 41: the same for a description a scan
wraps onto a second line, which is now one cell as on the digital page, unless the next line
is one more item at the same left edge (a list: each item stays its own row). Run 42: a
column heading of several words (`FED TAXABLE GROSS`) is no longer cut in two when its first
word stands left of the edge of a right-aligned column of figures. Run 44: in As Printed a
right-aligned text that ends on the same printed edge as the cells over and under it stands in
their column, instead of spreading over the column before it. Run 45: in As Printed a table
heading beside a heading whose column holds nothing (a payslip's empty current `Hours`) no
longer moves, with every heading after it, one column right of its figures. Run 46: in As
Printed a scanned sentence in light text on a dark panel (a callout) stays one cell; the dark
ground between its letters had been taken for ruled lines and cut it into a cell per word.
Run 47: in As Printed a table heading printed on the same right edge as the values under it
stands in their column (a scanned cheque table had `Date` one column left of its dates).

Run T21 phase 5 (owner decision): Organized no longer makes up a heading for a column of a
table that prints its own heading row (`Description 2`, `Amount`, `ID`, `Name` were written
over columns the printed heading does not reach); such a column now stays unheaded. The one
case where a heading is still added is a list of records printed with no heading at all and
labelled nowhere else on the page (at least 2 records and 2 columns: `Date`, `Description`,
`Amount`, `Balance`); the Layout check says so. The checker and the job's own check count
any other made-up heading as an invented word.

Run T20 phase 11: every job checks what it built. At the end of the completeness note
(Organized, As Printed, Download Excel WITHOUT a template) the cheap invariants run on the
workbook from the page words the job already holds - no model, no new reading
(`fidelity_invariants.self_check`, the same rules as the checker). A breach is said in plain
words on the Legend's first line and the Layout check ("1 number or date is stored as text",
"3 numbers or dates may not be shown as printed"). Download Excel runs only the merged-figure
check (its labels are the model's). It never raises and never changes a value; the template
download is not touched.

| # | step | where | model? | what it decides |
|---|---|---|---|---|
| C1 | Request | `extract.py` · `export_job_excel(layout="organized")` → `_organized_export` | no | each document's stored source file; a 422 naming why when no document can be laid out |
| C2 | One sheet of blocks, or one sheet per document (T19) | `app/services/excel_organized.py` · `structure_result`, `combine_sheets` → `excel_blocks.stack` | no | each document is laid out on its own sheet first; with two or more documents and `sheets=combined` (the default) those sheets become blocks on `All documents` under the rule of B1a (one empty row after every block, nothing added above, comments and marks copied, the Layout check lists where each is); `sheets=per_document` keeps one sheet per document named from its file. One document: as before. A non-PDF (image) or a missing file is listed on "Not organized" |
| C3 | Lay out | `engine/organized_layout.py` · `layout` → `page_cells` per page → `_continue_tables` | **no** — the page only, the extraction is never consulted | every cell's row, column, kind and type (below) |
| C4 | Write | `excel_organized.write_layout`, `_fit` | no | page blocks one blank row apart; bold/italic/size from the font; headers centred; thick rules; number formats; widths 8–60; the file name right of the first row |
| C5 | Legend | `_add_review_legend` | no | as Regular |

### How Organized reads a page, in plain words

**Words.** pdfplumber's words with their position, font and size
(`_read_words`). Coloured markup that is a minority of the page (a
reviewer's red notes) is left out. A word the text layer glued to a figure
("Checks$1,783.32") is split in two. A fillable form's typed-in values are
added as words where the form shows them.

**Lines.** Words are sorted top to bottom; a word joins the current line
when its top is within half a word-height of that line's first word
(`_lines`). Each printed line becomes one sheet row.

**Segments.** A line is cut into segments wherever the gap between two
words is wider than the page's *gutter* (`page_gutter`: 4 × the ordinary
gap between words of a phrase, at least 6 pt). Words under 1.5 pt apart are
joined with no space. A segment holding `Label:` pairs is split into label
and value cells (every pair, `_split_pairs`).

**What is dropped (never copied).** Paragraph prose (8+ words ending in a
full stop, or 12+ words) and its wrapped lines; page numbers; lines saying
when/by whom/which program produced the report; printed form instructions;
a figure-free line already written on an earlier page (a repeated heading or
footer; "(continued)" ignored). `audit()` checks that every figure of every
kept line reaches a cell.

**Columns (free lines).** Every kept segment's left edge on the page is
collected and sorted; wherever two neighbouring edges are more than
max(25 pt, 2.8 × body size) apart a new run starts (`_columns`). **Each run
is one sheet column, A, B, C … in left-to-right page order.** A segment goes
to the run holding its left edge (a centred title to the run under its
centre). Two segments of one line in the same run get a column each.

**Rows.** One sheet row per printed line, in page order. A vertical white
gap more than 1.6 × the page's usual gap leaves ONE blank row. A label-free
line directly under a value, starting in that value's column, continues it
(an address over two lines).

**Regions it recognises.**

| region | how it is recognised | how it is written |
|---|---|---|
| title | the first line, one segment, 1.3 × the body size or more | its column, bold, centred when centred on the page |
| label/value pair | `Label:` (a colon) | label cell, value cell beside it |
| header over values (forms) | 2+ label-free, figure-free cells directly above a row of figures in the same columns | bold, centred |
| **table** | a heading line (2+ segments, no digits, no label) whose next lines are rows with a date or an amount, close under it | below |
| — table columns | the white alleys the data rows leave: x positions no data row's ink covers separate two columns (`_alleys`); every word goes to the column it sits in, every heading word to the column it sits over | one sheet column per table column, even when two are closer than the run cut |
| — heading lines above | up to two figure-free, multi-segment lines directly against the heading line | header rows of their own |
| — stacked headings | a second figure-free line directly under the heading, its words under the heading's; records two lines tall | two sub-field columns side by side |
| — wrapped heading | the same two lines, but every data line fills a column that is not stacked | one heading per column, top then bottom |
| — side-by-side bands | the heading's words repeat (Number Date Amount × 3) | one header; records band by band, sorted when the page is |
| — tail line | no date, no amount, directly under a row, right of the first column | joined to that row |
| — group line | an identifier then a name (no date, no amount, no digits in the name) with rows under it | identifier and name in the two columns left of the table, bold |
| — label line | `CHECK DATE: 06/24/2026` inside a table | a label/value pair |
| — continued table | its heading was written on an earlier page | not rewritten; its cells move to that page's columns by x overlap |
| underline / thick rule | a stroke under a segment / a rule ≥ 1.5 pt across 30% of the page | underline / thick bottom border |

**Values.** Dates become real dates shown `mm/dd/yyyy` (day/month order
from the document's own unambiguous dates, else left as text); money a
number with its printed symbol and decimals; a trailing minus a negative
shown trailing; identifiers (zero-padded, 9+ digits, under an identifier
heading) text with every character.

---

## carson_bank_6pg, page 1: why the sheet looks the way it does

The observations — the first 9 rows empty, values in G to I, the statement
date in column C — are what the code **before Run T** (07ec0de, what
staging runs) produces. Nothing is wrong with the reading; it is the column
rule above applied to this page's geometry.

What page 1 prints (pdfplumber, 612 pt wide, body text 8 pt, gutter 8.9 pt):

| y | segments, with their left edge x |
|---|---|
| 59–145 | the letterhead block, one segment per line, all at **x = 421**: `Contact us:`, `(316)777-1171`, `Branch:`, `Carson Bank`, `122 W Main`, `Mulvane, KS 67110`, `Visit our web site at:`, `www.carsonbank.com` |
| 192–213 | the address block at x = 79: `JOHN TEST`, `123 TEST`, `YOUR CITY, KS 03087` |
| 245 | `Page 1 of 6` at 519 (dropped: page furniture) |
| 275 | `Statement Date:` at **44**, its value `July 31, 20XX` at **≈126**; `Account Number:` at **454**, `6547` at **≈541** |
| 354–390 | summary labels at 44, amounts at 247–276 |
| 437–451 | `Debits` at 360, `Credits` at 453, then the summary rows with dates at 148 and amounts at 251 / 347 |
| below | the transaction table: dates at 44, descriptions at 95, debits ≈358–393, credits ≈451–480, balance ≈531–566 |

The left edges on the page cut into these runs (cut = 25 pt), which are
the sheet columns:

| column | x run | what lives there |
|---|---|---|
| A | 44 | labels, transaction dates |
| B | 79–95 | the address block, transaction descriptions |
| C | 126–148 | the statement date's value, the summary dates |
| D | 179 | — |
| E | 247–276 | summary amounts |
| F | 347–369 | Debits / debit amounts |
| G | 421 | **the letterhead** |
| H | 451–455 | `Account Number`, Credits |
| I | 519–544 | `6547`, the balance column |

**Why the first 9 rows are empty.** The page's first eight printed lines
are the letterhead, and every one of them starts at x = 421 — the right
half of the page. x = 421 is the seventh run, so they are written in
column **G**, and columns A–F of rows 1–8 are empty because nothing is
printed to the left of the letterhead on those lines. Row 9 is the blank
row for the white space between the letterhead (y 145) and the address
block (y 192), more than 1.6 × the usual gap. So in the sheet's left
columns the first 9 rows read as empty; the content is there, in G. The
layout copies the page's position faithfully: the letterhead IS printed to
the right of everything else.

**Why values land in G to I.** The same rule: G is the letterhead's x
(421); `Account Number:` starts at 454, inside the 451–455 run, so it is in
**H** (shared with the Credits column below it); its value `6547` starts at
≈541, inside the 519–544 run, so it is in **I** (shared with the Balance
column). Anything printed in the right third of the page lands in G–I
because the page has six runs of left edges to its left.

**Why the statement date lands in C.** `Statement Date: July 31, 20XX` is
one segment; the colon splits it into the label `Statement Date` (left edge
44, column **A**) and the value `July 31, 20XX`, whose own left edge is
≈126. 126 falls in the 126–148 run, which the summary dates (`06/28/2019`
at 148) also use — that run is the third, column **C**. Column B is the
79–95 run (the address block and the descriptions), so the value skips B:
it is written where it is printed, not next to its label.

### The same page on the current branch

Run T shifts the right-hand columns one to the left and keeps the rest:
the letterhead is in **F** (rows 1–10, rows 3 and 8 being the blank rows
its own white space now earns), `Statement Date` A / `July 31, 20XX` **C**,
`Account Number` G / `6547` H. The table's columns are now taken from the
data rows' alleys and its later pages keep page 1's columns, which changes
which runs exist, not the rule. Nothing on this page is lost or merged;
what the owner sees as "empty rows" and "far-right columns" is the rule
**column = the page's own left-edge run**, which never moves a value next
to its label when the page prints it far away.

If the owner wants the letterhead and the account number pulled to the
left (a value next to its label rather than at its x), that is a change of
rule, not a fix: the spec's open question "a value right-aligned far from
its label's column lands in its own column (correct position, but not
beside the label)" (v1, "Scans and irregular layouts").
