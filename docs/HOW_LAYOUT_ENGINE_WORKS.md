# How the layout engine works (RUN T7)

The no-template downloads (**Regular** and **As Printed**) and the scan reading are one
pipeline with clear parts. A new output is a new renderer; a new rule is a change in
one part. Companion documents: `ADR_layout_technology.md` (why geometry, no new
dependency), `ORGANIZED_LAYOUT_SPEC.md` (the Regular rules' history),
`HOW_DOCAGENT_WORKS.md` (the whole product).

```
file ──► INGEST ──► PageModel ──► STRUCTURE ──► LayoutDoc ──► RENDERERS ──► .xlsx
          │            │             │              │            ├─ regular
   text PDF / scan     words, fonts, │      blocks, cells with    ├─ as_printed
   image, OCR          colours,      │      (row, col, rowspan,   └─ (template slot filler reads
                       drawn rects/  │       colspan, style,          PageModel too)
                       lines, fills  │       word ids, role)
                                     └─ document-level pass first, then per-page placement
```

## The parts

| part | file(s) | job | reads | never |
|---|---|---|---|---|
| INGEST | `engine/perception.py` (`read_document`), `engine/ocr_source.py`, `engine/scan_lines.py` | a PDF page's words with x0/x1/top/bottom, size, bold, colour, origin; a scan's words by OCR (Tesseract, colour vs grayscale choice from T6) and its ruled lines by image processing | the file | decide structure |
| PageModel | `engine/page_model.py` (+ the perception page dict) | one canonical page: `words`, `lines`, `boxes` (filled cells with colour, ruled cells), `edges`, `rules`, `removed` (background, with reasons), `quality`, `ocr` | perception | call a model |
| STRUCTURE (Regular) | `engine/structure_geometry.py` (fallback plan: regions = title, kv, table, form, note, ...), `engine/structure_engine.py` (`layout_document`: furniture, plans, placement, page grid) | blocks and their cells; the stored model plan is only a hint checked against the geometry | PageModel (+ stored plan) | write Excel |
| STRUCTURE (As Printed) | `engine/as_printed.py` (`build`) + `engine/grid_solver.py` | the page as printed: cells cut at gaps, boxes and table columns; one document grid of columns; spans | PageModel, the same fallback plan (roles, table columns), `page_furniture` | write Excel |
| LayoutDoc | `engine/layout_doc.py` | the one intermediate form: sheets → blocks (kind, page, reason) → cells (row, col, rowspan, colspan, value, text, word_ids, style, role, reason) | — | look at the PDF |
| RENDERERS | `app/services/excel_organized.py` (`render_regular`, `write_layout`), `app/services/excel_as_printed.py` (`write_as_printed`, `write_layout_check`) | cells → worksheet; Layout check sheet; review marks | LayoutDoc only | look at the PDF |
| ROUTE | `app/api/routes/extract.py` `GET /api/jobs/{id}/export?layout=regular|organized|as_printed` | builds from the STORED perception (the file only for records stored before perceptions) | DB + storage | call a model |

## The document-level pass (first) and the per-page pass

1. `structure_engine.page_furniture(perc)`: lines repeated at one place on ≥ 3 pages
   (T5). T7: a page counter (`Page 1 of 6`) is furniture on every page, wherever page 1
   prints it; a repeated header that carries a field (`Account Number: 6547`) is kept on
   every page.
2. Per page, `structure_geometry.fallback_plan(page, prev_table, known_furniture)`
   finds the regions, carrying the previous page's table (continued tables keep their
   columns). Watermarks (`_watermark_lines`) and T7 footnote lines (`_footnote_lines`)
   are stripped from the plan with their reason.
3. Regular places each region as a compact block (`place_page`), then `_page_grid`
   aligns the page (R1/R4). As Printed builds ONE grid for the whole document
   (`grid_solver.solve` over every page's cells), so a table continued on the next page
   keeps its columns.

## The rules and where they live

### Regular (R1–R10; T6 numbering, T7 additions)

| id | rule | where |
|---|---|---|
| R1/R4 | one grid per page, as wide as its widest table; right-hand blocks end on the last column; level rows share a row | `structure_engine._page_grid` |
| R2 | a label and its value are two cells (`split_pairs`, `_label_figure_pairs`) | `structure_engine` |
| R3 | a date range is two cells | `_split_date_ranges` |
| R4 (T7) | ONE label on its own line with its value(s) printed directly under it is ONE row (label, values); a strip of several labels over values keeps two rows; a `Label:` takes any one piece under it | `_label_over_value_rows` |
| R5 (T7) | a label wrapped over two lines is one label, its value with it (value beside the first or the second line) | `_wrapped_labels` |
| R6 | two-line records stay two rows | `_join_record_blocks` |
| R7 | a one-word wrapped line under a line it would not fit on is one cell | `_wrapped_lines` |
| R8 | typing: money, dates, counts; identifiers stay text | `organized_layout.typed` |
| R9 | page numbers, watermarks; T7: page counters everywhere, field headers kept | `page_furniture`, `_watermark_lines` |
| R10 | paragraphs, notes, bullets, chart labels and lone currency signs are not copied; T7: listed once per page and reason on the Layout check; a footnote line explaining a mark (`* Indicates ...`) is a note, never a table row; the mark stays on its token (`4419*`) | `excel_organized.grouped_exclusions`, `_footnote_lines`, `join_words` |
| T7 | no blank row between a title and the subtitle printed tight under it | `_subtitle_follows` |
| T7 | a group heading printed at a page foot stays there; its records on the next page carry its key | `layout_document` (trailing group) |

### As Printed (AP1–AP9)

| id | rule | where |
|---|---|---|
| AP1 | columns = common refinement of all cell anchor edges, clustered at 1.5 character widths; box edges win; micro-gaps (< 1 character) merge; a line is only ever added at a cell's own edge | `grid_solver.cluster`, `merge_micro`, `solve` |
| AP2 | text with no box: left-aligned covers to the next cell's left edge on its row; right-aligned (figures, or a right edge shared down a column) covers back to the previous cell; in a box: alignment from where the text sits | `grid_solver.solve`, `as_printed._alignments`, `_align_in_box` |
| AP3 | `Label value` split when a colon or a value-shaped figure follows the label (never `Box 18`, `PO Box 17867`, a city + ZIP, a name) | `as_printed._split_label_value` (reuses `structure_engine.split_pairs`) |
| AP4 | rows by baseline; a gap > 1.5 line heights is ONE blank row (RUN T21 P4: an OCR line's height is its ink, so it is first put in type terms, em = ink / 0.7, `OCR_CAP_HEIGHT`; text-layer lines unchanged); a description wrapped onto the next line is one cell (`_wrapped_cells`; RUN T21 P4: an OCR piece's 1.3-size test is in type terms too, `_type_size`, except when the next line is again one piece at the same left edge - a list of items, each its own row); a box holding one column of lines is one cell merged down | `as_printed.build` (rows), `_box_is_cell` |
| AP5 | a filled box with text, ≥ 3× as wide as tall, not white, is a bar: fill copied over its width, bold kept, white text on a dark fill; filled table headings keep their fill; no other colours | `as_printed._bars`, cell `fill` |
| AP6 | paragraphs of running prose are left out of BOTH downloads and listed on Layout check (owner decision, 10 Dec 2026; `INCLUDE_PARAGRAPHS` on = one wrapped cell each) | `as_printed.page_cells` (paragraph_run) |
| AP7 | group headings printed once, as printed; sub-lines stay under their record | by construction (every line where printed) |
| AP8 | one sheet, pages one after another, one blank row between; one document grid; furniture left out and listed; > 60 columns reported (1 of 140: fidelity_brokerage, 61) | `as_printed.build` |
| AP9 | widths from grid distances scaled to ~120 characters; row heights from type size; typed values shown in their printed notation (`dd mmm yyyy`, `"+£"`) | `excel_as_printed.write_as_printed`, `as_printed.printed_format` |

### Run T16 (both sheets)

| rule | where |
|---|---|
| bold is also read from the ink: a word whose strokes are 22% thicker than the page's is bold (a page whose fonts say nothing, and every scan); it shows, and never cuts a cell | `ink_weight`, `perception._bold_from_ink` |
| drawn checkboxes: the mark goes into the option's own words; the sheet says `Option: checked` / `Option: not checked` | `checkboxes` |
| a short rule right under words is an underline; a rule under a figure is a bottom border (double where two are drawn); a rule of a grid is neither | `structure_engine._rules_to_cells` |
| a heading row may hold figures (`31-60 days`, `2024`); years stand over their own figures | `structure_geometry.mark_figure_heads`, `_snap_periods` |
| a date printed in three words is one value | `structure_geometry._dates_whole`, `column_starts` |
| one-space columns only on pages set in a fixed-width font | `column_starts._fixed_width` |
| a figure inside a label (`$5,000 or more`) is label | `form_boxes.in_words` |
| Organized: one column per printed amount level (items, totals), by right-edge clusters - run T20 replaced T16's one column of figures; two statements side by side are two blocks of columns | `_amount_levels`, `_two_sides` |
| Organized: one heading fill, bold totals | `excel_organized.HEADING_FILL`, `_total_rows` |
| symbols no font shows are left out and named on the Layout check; its reasons are a few plain words | `checkboxes.tidy_cells`, `excel_organized.plain_reason` |

Fidelity checks (`tools/as_printed_check.py`; tests in `tests/test_t7_grid_solver.py`):
a. every kept word in exactly one cell, cells made of page words only, every other word
listed with its reason; b. reading order kept (columns left to right on a line, rows
down a column); c. no two cells on one position; d. the workbook opens with openpyxl
(LibreOffice: `tools/xlsx_png.py` draws a sheet when LibreOffice is not installed).

## Added in run T17

- **Boxes that are table cells.** Boxes standing edge to edge, or whose rules run on into
  a narrow neighbour, are cells of one table and are not lifted out (`_panel_bands.tiled`).
- **Answers on ruled lines** with a small label under each line (`answer_lines.py`): the
  label goes beside its answer.
- **A column edge never cuts text.** An edge that printed words run across is not an edge
  (`column_starts.CROSSED_SHARE`); a description keeps the number it ends in.
- **Scans are read in a separate process** (`scan_worker.py`, T18): the same functions with the same arguments, so the words are the same.
- **OCR boxes grown over a drawn line** are cut back to their line's height (`ocr_rapid.py`).
- **Coloured capitals** over the page are flagged as a stamp (`two_readers._inked`).

## Added in run T18 (scans)

- A figure and a mark in one cell of a scan (`120.50 (b)`) is text, so it is coloured.
- **The extraction is a third reader** (`third_reader.py`, called from `two_readers`): its values are found on the OCR lines; lost points, stray marks, split figures and missed figures are put right. A figure read whole and surely is kept and coloured when only the extraction disagrees, unless the page's sums prove the extraction.
- **Numbers that prove themselves** (`self_check.py`): check digits, dates, balances, sums.
- **Hard rules** (`excel_organized.scan_rules`): no date in a column of amounts; money as text is coloured. `structure_engine._two_figures`: two figures are never one number.
- **Explanations between tables of a scan** become notes (`structure_geometry._prose_between`) and are listed on the Layout check.
- **The Legend** counts what its own sheet shows.

Both kinds of page:

- **Blocks side by side whose lines are not level** (a box of labels beside ruled tables: `structure_engine._grid_bands`) are laid out one by one and put beside each other.
- **A heading line of a year and words** (`2025   % of sales`) stands over its figures (`_snap_periods`).
- **A row in the same drawn cells as its heading** stays in its table, however close its words are (`structure_geometry._same_ruled_table`).

## Added in run T20 (As Printed columns)

- **A number or a date is one cell in one column** (`as_printed._one_column_figures`): it keeps the column of its span whose grid lines hold the printed edge of its type (right-aligned: its right edge x1, left-aligned: x0, centred: its middle). It is never merged. Before, a right-aligned amount covered back to the previous cell (grid_solver AP2), crossed lines other rows' edges made, and the writer merged it. The span's last column is NOT the edge's column: an inner column of item amounts can span on into the column of totals.
- **A heading starts in the column its figures start in** (RUN T21, `as_printed._headings_follow_figures`): narrowing the figures left their left-aligned heading on the span's first column, one column left of them. Inside one table region, such a heading moves its start to the one later column of its own span where every cell below it starts, when those cells are printed at the heading's left edge (within one character). Its right end, row and text do not change.
- **A column must earn its place** (`as_printed._fold_unsupported_columns`): a grid column where cells start on fewer than 2 rows folds into a neighbour that no row shares it with (right neighbour when its cells are right-aligned, else the left). Then two neighbouring columns that no row has cells starting in both fold into one (fewest rows first). Cells move sideways only; nothing changes row or text.
- **One rule for both downloads** (`engine/column_fold.py`): As Printed (per document grid) and Organized (`structure_engine._fold_columns`, over all pages of the document's sheet) call the same `fold_columns`. **Two amount levels never fold**: two columns that each hold figures on 2+ rows, with figures of one block (within 3 sheet rows of each other), and whose right edges differ by more than 0.6 of the page's median character width, are items and totals - two columns (F10). Figure columns of separate blocks may still fold. Organized skips the fold for a document with reviewer edits (edits find cells by row and column).
- **Organized amount levels** (`structure_engine._amount_levels`, replaces T16 `_one_amount_column` and its label-word trigger): a stretch of label/figure rows with 5+ figures whose right edges form 1-3 clusters puts each cluster in its own column, outermost rightmost.
- Widths are still the grid's proportions: a folded grid can leave a text one column narrower than before (run T20 phase 3 fits widths to content).
- Columns emptied by the two rules are dropped by `_drop_empty_columns`.

## Added in run T20 phase 2 (rows and order)

- **One printed line is one row** (`engine/printed_rows.py`, used by `as_printed.build`): items share a row when their vertical extents overlap by at least half of the smaller height, or the centre of one lies inside the other. Font size and baseline offset never split a line (before: rows were cut by baseline distance, so a 7-pt label printed beside a 14-pt title went a row above it). Rows never chain: an item is compared with the row's TALLEST item and must share a line with every member, so two small lines stacked beside a tall title stay two rows and side-by-side panels with offset line pitch do not collapse.
- **A record's continuation-line field is placed by position** (`structure_engine._column_positions`, Organized): a `Label: value` sub-line becomes a column placed immediately after the nearest column of the record's main line that starts left of the field's label (before: always after the last column). Group headings printed above records stay leading columns. The positions are carried to continuation pages (`syn_x`). Tables with repeated column groups keep the old order.
- **Total rows by arithmetic** (`excel_organized._total_rows`, Organized): a row is a subtotal/total when every figure on it equals the sum of the figures above it in its column (or in the inner amount column left of it) since that column's last total, over 2+ rows, or the sum of the column's earlier totals. Bold, with a thin top border on its figures. The T16 label-word list is gone. As Printed keeps the rules the page draws (Phase 4).
- **What stops a fold** (As Printed, `as_printed._fold_unsupported_columns` passes `apart` to `column_fold.fold_columns`): (a) a drawn vertical line that SEPARATES - no text in its run crosses it, 2+ rows of text on each side - and runs beside every cell of both columns (a frame between side-by-side form copies); slack 0.6 x the page's median character width; (a2, RUN T21 E1) a column of 2+ figures that all END, by the slack, left of where a heading above them (same page, same table region, another heading left of it on its line) STARTS: the figures belong to a heading further left, and the fold would move each of them one heading right (`_under_left_heading`; printed x only, never solver spans, so scan jitter cannot flip it); (b) two columns of left-aligned text whose left edges are further apart than an indent step (`INDENT_MAX_CHARS` characters): two blocks, not one column. Organized passes no `apart` (unchanged).
- **White text** (RUN T21 E2, both downloads, `structure_geometry.tag_beside`): a short white word is a margin tag, and is cut from its line, only when the word beside it is PRINTED (not white). White beside white is one heading or one sentence in white ink (a bar whose fill is not a drawn box); it was cut into one cell per word. In Organized a right-hand row joins a level left-hand row only when its columns are free of every cell there, a table's headings included (`structure_engine._page_grid`).
- **A choice question is a form, never prose** (RUN T21, both downloads, `structure_geometry.choice_words`): every piece of a line carrying a printed choice box (`[ ] will` / `[X] will not allow ...`), with the rest of its sentence - running-text lines directly above back to the last sentence end, directly below to the next - stays on the sheet. `features()` reports such a line as a `widget`, so no paragraph rule takes it, it never heads a table, and a table ends where only choice lines follow. A box with no option text, or a square drawn on running words, asks nothing.
- **Two panels beside a white gap** (RUN T21, Organized, `structure_engine._gap_bands`): the third way to find side-by-side blocks, after drawn boxes (`_panel_bands`) and ruled grids (`_grid_bands`). A vertical strip wider than the page's column gap that no word and no drawn rule crosses, 12+ printed lines on each side, no line of bare figures named by text across the gap, the sides set at DIFFERENT line pitches (half of each side's lines level with none opposite, the tilt of the page taken off first). Each side is laid out on its own; lines printed level share a sheet row and the others follow with no empty row (`_level_rows`). Text-layer pages only for now.
- **Boxes are panels only with an EMPTY gap** (RUN T21, Organized, `structure_engine._panel_bands.apart`): a word standing between two drawn boxes, level with both, is a column of ONE ruled table (labels | values | answers). Before, each box was laid out on its own and the values between them went into a third block, rows below their labels.
- **A lone right-hand amount ends in the grid's real last column** (RUN T21, Organized, `structure_engine._page_grid`): the last column of the widest placed row, not the count of its cells; a cell already inside the grid keeps its column.
- **A group heading over the gap between two headings** (RUN T21 Phase 4, both downloads, `structure_geometry.gap_heads`, `_drop_word_columns`): in a stacked heading, a short segment of an upper line that overlaps no heading of the bottom line, stands in the gap between two of them and has no row's word under it (`YTD` over the gap of `Hours | Earnings`) is a group heading over the two bottom heading WORDS either side of the gap. A column that only that word made (no row's word, no bottom heading, not drawn, not the first or last) goes; its width goes half to each neighbour. Before, such a word got a column of its own and pushed a total row one column left. A heading printed only on the upper line with values under it (top-aligned headings) stays a column. Nor is it a group when a bottom word either side of the gap is the second line of a heading printed on the segment's own line (`Bank Name` between `Document / Type` and `Account / Type`): a heading among headings (run 38). Two more refusals (run 39): a segment whose height overlaps the bottom headings' (one printed line read as two because some words reach lower: `TOTAL GROSS ... TOTAL TAXES`) is not above them; and a gap with two upper segments SIDE BY SIDE holds headings of columns the bottom line lost (a poor scan reading), so none of them is a group.
- **A heading phrase is not cut in two** (RUN T21 Phase 4 run 42, both downloads, `structure_geometry.header_labels` with the gutter, `_keep_phrases`): the words of one heading line closer than the page's gutter are one phrase. When a phrase falls over two neighbouring columns and the column holding its smaller piece also holds another phrase of the same line, that piece goes with its phrase. Over right-aligned figures the first word of a heading can stand left of the column's edge: `TOTAL` | `FED TAXABLE GROSS` read `TOTAL FED GROSS` | `TAXABLE GROSS`. A phrase that is alone in each column it touches (two headings printed run together) stays split, as before. Only the table regions' heading labels use it; the template download and Download Excel do not.
- **One right edge, one column, for text too** (RUN T21 Phase 4 run 44, As Printed only, `column_ladder.end_with_neighbours`): a right-aligned text outside a table that spans columns only because its left edge starts a little before a grid line stands in the column its right edge shares with right-aligned single-column cells on a row above AND a row below (within 3 rows, edges within 0.6 character). Which column a right-aligned cell starts in was chance - the line left of it is placed by an unrelated row - so a cell on the edge of the tolerance was spread over a stranger's column. Only that cell moves; the columns it gives up held nothing of its row.
- **A heading is not pushed off its figures** (RUN T21 Phase 4 run 45, As Printed only, `grid_solver._pack_rows` `torn`): a heading printed over an EMPTY column makes no grid line between it and the next heading, so the pack moved the next heading one column right, and every heading after it with it (a payslip's `Earnings`, `Hours`, `Earnings`, `Description`, `Current` each one column right of their figures). Now a right-aligned WORD whose right edge is a grid line, pushed to start at or past that line by a text standing at its own place, asks for a line at its own left edge - only when the push carries on (the next text of the row moved too), when it stands further than two snap tolerances from the text before it (not a word of one phrase, `Form 1099-NEC`), when another row's right-aligned text ends on the same edge and starts at or right of it (its figures), and never for a figure, for a lone sign or after one (`$` is its figure's). Figures pushed by a long label were tried and taken out: the new line cut the figure column in two (an empty column between `$` and its figures).
- **A scan's "rule" through text cuts nothing** (RUN T21 Phase 4 run 46, As Printed only, `as_printed._rules_clear_of_words`, used by `_rule_between`): the scan's line finder (`scan_lines`) reads the dark ground between the letters of light text on a dark panel (a callout) as thin vertical lines, and each of them cut the sentence there (`Summary | of | account`, one word per cell). A vertical line that, on two scanned text lines or more, passes inside a word's box or inside one ordinary word space (in type terms: an OCR size is ink) is not a rule between cells. One word crossed is not enough (a reader can run a word over a real rule); text-layer lines never count, so a digital page keeps every rule it draws. A RULED box one side of which is such a line is no cell either (`_boxes_clear_of_words`; filled boxes stay).
- **A word set vertically is one word** (RUN T21, both downloads, `letter_spacing.stacked_runs`): letters one under another that step down by less than their own size (a list's rows never do). It stands on the line of its first letter; before, each letter was a sheet row and pushed everything beside it down.
- **A field several lines high reads from its first line** (RUN T21, both downloads, `engine/tall_fields.py`): a fillable field 3 or more text heights high is a block (an address). The reading put it on its LAST line, where it was joined to the value printed beside its foot.
- **Text the page does not show is not read** (RUN T21, both downloads, `engine/hidden_text.py`, called by `perception._shown_part`): a PDF can keep an older version of a page under the new one. PDFium lists the page's objects in painting order with their clips; a glyph outside its own clip, or under an opaque shape painted later, is taken out BEFORE words are made (two versions run together spoiled the printed word too). Judged per word, by the larger part of its glyphs. Not judged: turned pages, pictures as covers (a scan over its own text layer), clips or covers made of several outlines, see-through fills; anything uncertain stays. Layout check says how many words and why, NOT the words: somebody may have covered an account number. The words stay on the perception page as `hidden`. The template download reads the text layer itself and is not changed.
- **Text in the colour of its own ground is not read** (RUN T21, both downloads, `hidden_text.blends`): the ground is the last fill drawn under the glyph before it. White on white is never read; in any other colour only runs WITHOUT letters go (a sign nobody sees), because dark headings on an equally dark bar are text somebody meant to print. An unknown ground (picture, shading) means the text stays. CAUSE: a bank guide keeps a minus sign in white before its deposits, and they were read as negative amounts.
- **Which line a word belongs to** (RUN T21, `perception._set_against`, `_beside_their_words`, perception version 40): small type is a superscript only within one text size of a larger word; a word that could be of two lines is of the one whose words it stands right beside. Never on a scan. A word set vertically in a condensed face is measured by the height of its letters, not by the size the font names (`letter_spacing._tall`).
- **A paragraph is left out whole or not at all** (RUN T21, As Printed, `as_printed._whole_paragraphs`): its lines were looked for one after another in page order, so a large title printed level with a side note cut the note in two and half a sentence stayed on the sheet. A line one pitch over or under a paragraph, on its left edge, in its size, and running on in lower case, belongs to it. When the line it begins on holds a figure, the whole paragraph stays on the sheet.
- **One value behind its label makes no column** (RUN T21, As Printed, `as_printed._lone_pair_is_one_text`): when the document's last column would hold a single text (never a number or a date) printed one space after its label, inside a block of plain lines on one left edge, the two are one cell as printed (`Tax ID: 40-200` under `Account No. 111-222`).
- **A tilted block is read straight** (RUN T21, both downloads, `engine/tilted_text.py`): 5+ lines and 60+ glyphs printed at one angle of 0.3 to 20 degrees are turned back about the block's centre before words are made, and the block's lines are made from its own words only. A stamp or a watermark (a line or two) and a quarter turn stay as they are.
- **A wrapped value is one text** (RUN T21, Organized, `_mark_printed_lines`): the data cell of a table record whose column wrapped it over two lines is joined by a space; labels and headings keep the page's line break. A second line that has no letters, or on which another cell is printed, is a separate item and keeps its break.
- **One right edge, one column, by majority** (RUN T21, As Printed, `_unify_columns`): figures printed on one right edge share the column MOST of them end in (the rightmost on a tie). Before, the rightmost always won, so one piece pushed right by a full row took every figure with a free cell beside it under the next heading (a deductions total out of its Amount column).
- **A title over several lines is one cell** (RUN T21, Organized, `engine/title_lines.py`): the rule As Printed has had since T9, for a title printed beside a form's boxes. Each of its lines used to go with whatever region its printed line fell in (`Nonemployee` on row 2, `Compensation` on row 6). Same size and weight, bold or larger than the body text, set tight on one edge or centre, nothing beside it; never a figure, a table cell, or a label with a value.
- **Large type and what stands beside it** (RUN T21, both downloads, `as_printed._small_beside_big`, `title_lines`): a short word in small type right before a mark in type 1.6 times larger, within its height, is one text with it (`Form W-2`). In Organized the pieces printed within the mark's height share its row, left to right as printed.
- **Labels side by side in one form box** (RUN T21, Organized, `structure_engine._side_by_side_labels`): a box printing several wrapped labels next to each other is read column by column, and each label keeps the tick or value printed in its own column. Before, the labels were read line by line into one mixed text.
- **A list mark stays with its text** (RUN T21, As Printed, `as_printed._list_mark`): `*` or a bullet that opens a line is in the cell of the text it introduces, whatever the weight or colour of either.
- **Bold by its short names** (RUN T21, `perception._font_flags`): fonts named `-Bd`, `-Blk`, `-Hv`, `-Demi` are bold.
- **The columns a page draws are the table's columns** (RUN T21, both downloads, `engine/drawn_table.py`): when a heading row stands in three or more drawn cells side by side and at least half of the rows are ruled at the same places, each drawn cell is one column, also where every row is empty. A group heading drawn over two of them belongs to the table; a title bar as wide as the table does not; a figure centred over two columns goes to the first, one printed at the right end of such a cell (a grand total) to the last; a row ruled like the table is a record even when its amounts are empty; the table goes on under a section bar of the same page. In As Printed (`hold_columns`) each drawn column then starts in one sheet column of its own. A table with no drawn cells is read by its ink, as before.
- **A repeated heading is kept when the page prints something above it** (RUN T21 E5, both downloads): a table heading printed again on the next page is written once only when the rows run straight on. Under a page's own title or address block it is written again, so no figure stands without its heading.
- **Printed level, one row** (RUN T21, Organized, `engine/level_rows.py`): a lone text of one free region joins the row of another it is printed level with, when a column the sheet already uses is free there.
- **A figure stays left of its unit** (RUN T21, Organized, `structure_engine._stack_columns`): columns made from shared edges are dropped for a block when they would turn the order of a line around.
- **A running label is one cell over a column edge** (RUN T21, As Printed, `as_printed._runs_on`): on a table's body line two plain words one ordinary space apart are not cut where a column begins between them, unless another line of the table starts a cell at that x (a report whose columns stand one space apart).
- **A cluster of edges beside a table's line makes no column** (RUN T21, As Printed, `grid_solver._compact_lines`): free edges are compared with the table's lines as a whole cluster before they are compared one by one.
- **A text set on one left edge is left-aligned** (RUN T21, As Printed, `_alignments`): a text its panel calls right-aligned or centred, which starts where two or more other texts of the panel start while fewer end where it ends, is left-aligned.
- **Sideways words are one text** (RUN T21, both downloads, `letter_spacing.turned_runs`): words printed a quarter turn, one after another, are one cell; inside a drawn cell it stands on the first line it is level with, in no cell it keeps a row of its own.
- **A drawn table that holds text only is a table** (RUN T21, `drawn_table.text_tables`): a heading row in three or more touching cells, in a weight or ink no word below has, with two or more rows ruled at the same edges and no amount.
- **A title over two boxes stays whole** (RUN T21, Organized, `structure_engine._whole_runs`): a box takes a title only when the whole printed text lies within its width.
- **Texts of several records are never one cell** (RUN T21, As Printed, `as_printed._two_entries`, `_block_of_lines`): two texts under one another are joined as one wrapped text only when they are not two entries. They are two entries when each printed line also holds a figure, date or row number on the same edge (the lower line at least half as many), when the lines open with row numbers that follow each other, when both end in a colon, or when the same text is printed again on that edge. Two names over a street are lines of an address. Stacked lines of which two open or end with the same word are a list. The gap is measured between the two texts, not between their printed lines.
- **A bold label and its value are two cells** (RUN T21, Organized, `structure_engine._bold_label_pair`): also with no colon and with a gap under the page's gutter, when the weight changes there and the gap is at least half the type size. Never on a scan.
- **Panel titles are widened over their values in a drawn table too** (RUN T21, Organized, `_derive_headers`): only when every title of the row stands over labels with a bare figure column beside them; no name is made up in a drawn row.
- **A sentence that opens with a word and a colon is one cell** (RUN T21, both downloads, `as_printed._rest_of_sentence`, `structure_engine._sentences_whole`): `Note: send two copies of this` over `form to the office` was cut at the colon like a label and its value. One text when the words after the colon stand an ordinary space away, and the next line opens in lower case on the same left edge and runs on under those words.
- **A date printed in words is never cut at a column** (RUN T21, As Printed, `_inside_dates`).
- **The column ladder: a column no printed edge holds goes** (RUN T21, both downloads, `column_ladder.drop_unprinted_columns`): when no two cells of a column, on different rows, share a printed edge, and every one of them has a free place in the column on its left or its right, each cell takes its own side and the column is dropped. A table cell never moves; nothing is set next to another row's figures. Cells move sideways only.
- **Figures printed on one edge stand in one column** (RUN T21, Organized, `column_ladder.one_edge_one_column`): outside the tables, figures are grouped by their printed right edge, page by page and on to the next page; a group goes to the column of the heading printed over it (no heading: the furthest column it uses), all that shares a row moves together or not at all. `headings_over_years` puts a period over the first of its years.
- **A name on a signature line stands over its caption** (RUN T21, As Printed, `column_ladder.stand_with_caption`).
- **A sheet wider than its page gives up columns by moves of several cells** (RUN T21, As Printed, `engine/column_squeeze.py`): only while the sheet has more columns than the edges its widest page prints twice plus two, or than its fullest row. A cell may push its neighbour one further. Cells of one printed edge, and a name and its caption, move together; no table cell moves; a label never moves away from its value; a text keeps room for its width.
- **A minus one word space before its amount is its sign** (RUN T21, both downloads, `structure_engine._operators_apart`, `SIGN_GAP`): nearer than 0.4 of the type size. Set further apart it is the operator of a summary and has a cell of its own.
- **Drawn boxes inside two longer panels give way to the panels** (RUN T21, Organized, `_bands_within`): when every box stands whole on one side of the page's white gap. The amounts on a panel's outer edge stand in its last column (`_outer_figures`).
- **An amount broken over two lines in its drawn box is one figure** (RUN T21; As Printed `_wrapped_figures`, Organized `broken_figures.join`), on the row of its label. Never outside a box.
- **A push button is no tick box** (RUN T21, both downloads, `perception.widget_words`): it holds no answer.
- **Two tables a word space apart are two** (RUN T21, Organized, `columns_for.two_tables`): three amounts end at the alley, three entries start at it, and the headings break there too.
- **A closing line of label and figure pairs is no record** (RUN T21, Organized, `structure_geometry.crowded_pairs`): a last line that is nothing but two or more `Label: figure` pairs, with more facts than the table has columns, stands under the table with a cell for each fact.
- **The headings of a form's boxes are no sentence** (RUN T21, both downloads, `structure_geometry._in_form_boxes`): a line whose words all stand in two or more low drawn boxes is never left out as running text, however many words it has. In Organized the text of the next box starts its own cell (`engine/box_starts.py`); not on a scan.
- **A tick box's sides are not its field's sides** (RUN T21, Organized, `form_boxes._field_edges`): a small square inside a larger box is left out when the box round a word is looked for. Labels printed over a row of tick boxes are one label each.
- **A centred heading stands over the amounts of its own ruled column** (RUN T21, both downloads, `engine/ruled_heading.py`): the page draws a rule before the heading and before every amount under it, and none between them.
- **Pages that cannot agree on one column keep it page by page** (RUN T21, `column_ladder.one_edge_one_column`).
- **A form's boxes stand in the columns of their printed edges on every row** (RUN T21, Organized, `structure_engine._form_field_columns`, `_page_grid`): two fields of one row on one left edge count as one wider field, and a row holding only right-hand boxes is not moved to the left.
- **An empty tick box takes no column** (RUN T21, Organized, `engine/empty_ticks.py`): it is written as nothing, so its mark goes into its label's cell before the columns are folded. A ticked box keeps its cell.
- **A starred note beside an amount is a text of its own** (RUN T21, Organized, `box_starts.starts`): `24.69` is a number in its column, `*Taxable` the next cell.
- **The answers of a ruled list are values** (RUN T21, Organized, `ruled_rows.answer_words`): two or more ruled rows cut at the same edges, a label of six words at most in the first cell, its answer beside it. An answer that is a whole sentence is not left out as running text. No heading row is needed, and two columns are enough.
- **A ruled row of a drawn text table is one record** (RUN T21, both downloads, `engine/ruled_rows.py`): the first line of every cell stands on the record's first line, and no sentence in such a row is left out as running text. An amount inside a sentence no longer hides the table; one that fills its own cell does (the figure rules take it).
- **The totals under a table stand in its columns** (RUN T21, both downloads, `column_ladder.totals_run_on`): lines of one text and one figure printed on the left and right edge of the total the table ends with (subtotal, then shipping, tax, total due).
- **Figures on one edge stand in one column, As Printed too** (RUN T21, `column_ladder.one_edge_one_column`, `years_over_figures`): a currency sign in a column of its own does not stop it, and a line of years stands over the figures printed under each.
- **A text set over the end of another text is a text of its own** (RUN T21, both downloads, `engine/overset.py`): words that overlap side by side in clearly different type (a title over the end of a date, a name over the caption it signs) are two texts; the covered one is put together again. Never on a scan.
- **A column heading does not take the first record's name** (RUN T21, As Printed, `_heading_over_record`): the lower line holds two or more figures in the same box and type size, one within eight text sizes of the name, and the heading's line holds none.
- **A folded column indents its labels** (`_indent_columns(..., folded)`): labels in a column the fold made get their printed offset as indent (capped at `INDENT_MAX_CHARS`); per block (a run of occupied rows) the shallowest label has indent 0. T20 P11 resume: a "label" is any text that is not value-shaped (`_value_shaped`: starts with a digit, sign, bracket or currency sign, or has a date shape), so "Line 12a" is a label. A column the grid never split at its indent steps indents its single-line labels too: per block, from the shallowest label, whole characters only (floor, so scan jitter under one character is no step), and only for a step that two labels share.

## Added in run T20 phase 3 (alignment, indent, wrap, widths)

- **Alignment per column of each block** (`app/services/excel_align.normalise`, run by both writers before the fit rules; a block = rows without an empty row between): a number is right-aligned; a lone dash among 2+ figures is right; a date in a column with 2+ dates is left (a lone header date follows the page); text is left. Centre stays only on text MERGED over a span; in Organized a centred title alone on its row is left. An unexplained offset (unmerged centre, right-aligned text) is dropped.
- **Centre across selection** (`excel_as_printed.centre_across`): in As Printed one line of text centred over several columns (one row, no wrap, not a paragraph) is no longer merged: the span's cells get `centerContinuous`, the text stays editable in its first cell; the span's inner border sides are cleared (`_open_centre_spans`) as the merge hid them.
- **Indent**: per block-column of text cells the shallowest label has indent 0 (the page margin is not an indent) and an indent no other cell of the block-column shares is dropped; deeper levels keep their step.
- **Touching cells** (`excel_organized._separate_touching`, T14 N1): the gap now goes to the right-aligned cell (indent from its right edge), so a label column keeps indent 0.
- **One line stays one line** (`excel_fit.fit_text`): a cut text without a line break up to `ONE_LINE_CAP` (100) column units widens its own columns by what its room lacks - never wrapped, shrunk or merged over its room. Only longer text wraps or shrinks as before. Organized's `MAX_COLUMN_CHARS` (40) still sizes columns first; a one-line text then widens past it.
- **Phase 3 resumed (I14)**: the cap is per COLUMN - a one-line text merged over n columns may take n x `ONE_LINE_CAP`, and an unmerged left-aligned one-line text over the cap widens the run of EMPTY cells right of it up to the table's last column (T15 L6 edge kept) instead of being merged and wrapped. `structure_engine._mark_printed_lines` tells printed lines apart by vertical overlap (`printed_rows.same_line`, never baseline) and writes the page's line breaks into an Organized cell whose text is its words line after line (P2 rule 3: a two-line label is one cell with a line break); text stacked one character per line is one run (no wrap). `as_printed._join` wraps only a group of more than one printed line.
- **Widths**: `excel_fit.width_every_column` gives every used column that has NO width one (longest unmerged, unwrapped content, 8 to 100). Run on every sheet of a layout download (Legend, Layout check, ... - `_add_review_legend` when `wb._organized_marks` is set) and on every sheet of Download Excel WITHOUT a template (`excel_download._widths_without_template`). The template download is not touched.
- Not done: Excel's "number stored as text" marker on identifiers (openpyxl does not write `<ignoredErrors>`; needs a post-save XML step) - left to Phase 5.

## Added in run T20 phase 4 (how it looks)

- **Printed size** (`organized_layout.printed_pt`, `font_pt`): every layout cell carries `pt` = the median printed size of its words, rounded to half points (always within 25% of the page). Both writers write the font in `pt`; `size` (`sheet_size`, body = 11) stays the engine's relative scale for its own decisions (titles, widths). A cell with no reading keeps the old rule (`size`, never under 8). As Printed row height = `pt` x 1.35 (floor 6, was 12). Phase 4 attempt 2 (`structure_engine._style_from_print`): an Organized heading cell made from a label TEXT with no words of its own takes `pt` / page bold / colour from the words that spell it word for word (style only; word ids unchanged); a derived heading takes its table's printed headings' style, else the median printed size of what it heads. Checker I6 (stated): a cell is compared with the shortest run of line words that spells it, case-exact; a multi-line cell by its first line; a text printed in several places in different styles is unknown, and a cell styled like any printing of its text is not a breach. Phase 4 attempt 3 (`structure_engine._is_tail`): a line under a table row continues a cell only when it lies UNDER that cell (its words overlap the cell's words horizontally, slack a third of the text size); a line the column index maps to the same column but printed beside it (prose in the margin, a heading further right) is its own row. A line on the row's own printed line (vertical overlap) is not judged by position.
- **Bold** = most of the cell's words with a known style (`as_printed._mostly_bold`, `structure_engine._style` `page_bold`): a plain bullet does not unbold a bold line. Organized writes `page_bold` where the reading knows it - a table heading keeps its fill and a total its top border as the distinct style, but is bold only when the page prints it bold. Organized now also writes the page's text colour (`font_color`, e.g. red negatives).
- **No border that is not drawn** (`as_printed._markup_inks`, `_is_markup_stroke`): a line drawn in the saturated colour of the page's markup words (an annotation box, a callout) is not copied as a border.

## Added in run T20 phase 5 (types and shown text)

- **Shown as printed, one rule** (`as_printed.printed_format`, now also called by `structure_engine._cell`): Organized shows each date in its own printed notation (`4/15/2013` stays unpadded, `Jan 15, 2024` stays a month word) and a figure printed without thousands separators without them. `organized_layout.typed`: `.00` is the number 0 shown `.00` (`#,###.00`).
- **Checkboxes** (`checkboxes.said`, `tidy_cells`): a ticked box is `✓` (`checkboxes.TICKED`) in the place it is printed; an empty box is nothing (an empty cell when alone). No word is added ("checked", "not checked", "VOID: not checked" are gone).
- **Identifiers** (`app/services/excel_ignore.save`): the Organized / As Printed route saves through it; every text cell holding only digits gets `<ignoredErrors numberStoredAsText>` written into the sheet XML after openpyxl saves (openpyxl cannot write it). Template download and Download Excel do not use it.
- **Not done (F17):** Organized still keeps a printed `|` between two facts inside one cell (As Printed splits there, `PAIR_MARKS`). Splitting in `structure_geometry.segments` was tried and reverted: on letterheads the extra cell became an extra column (I18 72 -> 101 on DEV).
- A lone dash stays the dash as text (unchanged; tested).
- **Phase 5 attempt 2.** `organized_layout.typed`: a minus printed AFTER the currency sign (`$-11,825.72`, `£-4`) makes the figure negative (it was stored positive: a wrong value, silently) with a negative section that keeps the sign there (`"$"#,##0.00;"$-"#,##0.00`). `as_printed.printed_format`: a month-word date keeps its printed day digits (`Sep 09, 2024` -> `mmm dd, yyyy`, `9 Oct 2026` -> `d mmm yyyy`; it was `d` for month-first and `dd` for day-first whatever the page printed). Checker I2 (stated, `fidelity_invariants.reading`): printed tokens are also taken from the engine's non-chaining printed rows (`printed_rows.group_rows`; `page_lines` can chain several lines beside a tall item and interleave their words), a figure wrapped in its box (`$87,500.` over `00`, the digit word directly beneath inside its extent) is one token, an OCR group dot (`18.041.50`, a number in no notation) also prints its comma form, and a figure after a label glued to its dot leaders (`2d)......350.00`) prints the figure. `display` shows a format's bare point (`#,##0.`).

## Added in run T20 phase 6 (nothing silently dropped)

- **Completeness note** (`app/services/excel_completeness.note`, rule = `fidelity_invariants.completeness`, the checker's own I1 / I19): after Organized, As Printed and Download Excel WITHOUT template are built, the stored page words of the ticked pages are compared with every cell. A page whose text is mostly in no cell is named "page N not read"; every printed amount in no cell is quoted ("3 values printed on page 1 are not in this file: ..."), on the Layout check (made for a one-document job too). No model call, no new reading; never raises; never changes a value. The template download never runs it.
- **Legend**: its first line adds "N pages could not be read" / "N printed values not in this file (see Layout check)"; with an unread page it never says "No value needs review", with a missing value never "Nothing needs review".
- **Not done (phase 6 rules 1, 2, 5):** per-region OCR of picture regions on a text page; letter-spaced / logo / repeated-furniture text as not-content; scan noise (junk cells left empty and flagged, a confusable sign fixed, a diacritic resolved by the second reading); a table written with headings and no rows gets no own note (its values are quoted by the note when printed).

## Added in run T20 phase 7 (flags)

- **The page's own arithmetic settles a total** (`fidelity_invariants.adds_up`, ONE rule shared by the checker's I8 and `excel_organized.mark_review_cells`): a figure equal, to the cent, to the sum of the figures directly above it in its column (blanks skipped, a dash counts as zero, text ends the run) or to the sum of the subtotals above. It is evidence only when non-zero and printed with cents or at least three digits (a run of zeros, or a day count of 31 under 10 and 21, adds up by chance).
- **Record flags** whose every reason is an arithmetic check (`_ARITH_REASONS`: totals, balance, payslip, receipt, balance-sheet identity, total row) are not put on such a cell; the Layout check says "the check ... failed on X, but on the page it is the sum of the N figures above it in its column, so the cell is not marked" (F14: a balance check that compared two different columns). A value with any other reason (ungrounded, misread) is marked as before. The Legend counts it as settled (`agreed`).
- **Scan readings** that disagree on such a total become a note without fill ("... it is the sum of the 2 figures above it in its column"); its items keep their amber mark.
- **Checker:** a review MARK is a review comment on a red/amber/grey cell (`is_marked`); a comment on an unfilled cell is a note.

## Added in run T20 phase 9 (layout verification)

- **An unreadable glyph holds no column** (`column_fold._no_readable_char`, the shared fold of As Printed and Organized): a cell whose text is only private-use / U+FFFD / `(cid:n)` glyphs (an icon before a title) does not make a row "shared", so it no longer keeps a margin column apart from the labels one step in (F1). The sheet never shows such a cell anyway.
- **Text back from a misread scan date is left-aligned** (`excel_organized.scan_rules`): the rule that turns a "date" in a column of amounts back into the text as read runs after the alignment pass; the text now takes the text rule (left), not the date's right alignment (I12).
- Measurement: `tools/t20_p9_layout.py` (every layout invariant on DEV, Phase 0 -> now; verification examples, owner download -> current build of the same sources, under one checker).

## Added in run T20 phase 10 (correctness verification)

- **A typographic minus is shown as printed** (`as_printed.printed_format`, shared by As Printed and Organized): a negative figure printed with U+2212 or an en dash before (or after) it gets a negative section with that sign as a literal (`"£"0.00;\−"£"0.00`). The stored value is the same negative number; Excel's own `-` showed where the page prints `−` (I2).
- Measurement: `tools/coverage_check.py SOURCE WORKBOOK` (or `--dev DIR`) counts every printed amount as in a cell, listed on the Layout check, or SILENT, and text dates, numeric text, "not checked", " | " joins and lone-dash text; `tools/t20_p10_correct.py` prints the correctness invariants on DEV (Phase 0 -> now) and the verification examples.

## Added in run T20 phase 11 (self-check on every job)

- **Self-check** (`fidelity_invariants.self_check`, called by `excel_completeness.note`): I1, I19 (completeness), I2 / I3 / I15 (`cell_checks`, the checker's own per-cell rule), I11 (`merged_figures`) and I9 (once a Legend exists) on the workbook just built. Breaches are counted on the Legend's first line and listed on the Layout check as "self-check" rows; values are never changed. Download Excel without a template: I11 only. Budget measured on a real statement: well under 1 s per 10 pages (`tests/test_t20_p11_selfcheck.py`).
- Measuring a new document: `backend\.venv\Scripts\python.exe toolsidelity_check.py <source file> <workbook>`.

## Added in run T20 phase 6 (attempt 2, letter-spaced words)

- **Letter-spaced text** (`engine/letter_spacing.py`, called once in `excel_organized.structure_result` for both Organized and As Printed): single letters (or OCR's two-letter boxes) chained on one printed line, similar size, nothing between them, set tighter than half a letter width, at least 4 letters, become ONE word per printed word (cut where a gap is 0.4 letter widths over the chain's usual gap). Letters set at a pitch (a chart's month initials, about a letter width apart) are left alone. A page with no chain is returned verbatim. The checker reads the joined words as printed tokens through the same function.

## Added in run T20 phase 6 (attempt 3, scan noise)

- **OCR reading fixes** (`engine/scan_noise.py`, called once in `excel_organized.structure_result` right after `letter_spacing`): only words with `origin == "ocr"`. A one-character word from the fixed `EQUALS_LIKE` set (shapes OCR returns for a printed `=`) becomes `=`; a word whose plain form (diacritics removed) is printed elsewhere in the SAME document takes that form. The word keeps its id and box and carries `read_as`. A document with no OCR word, or nothing to fix, is returned verbatim.
- **Untrusted scan cells were left empty** (T20): withdrawn in T21 phase 4, owner decision; see there.

## Added in run T21 phase 0B (measuring, tools only)

- **Parallel DEV build and check** (`tools/t21_pool.py`, used by `tools/t20_dev_build.py` and `tools/fidelity_check.py --set`): one task per (document, download) or per document, in worker processes (logical cores - 2), each in a Windows job object with a per-process memory cap (children inherit it; all die with the parent); a task that raises, a worker that dies or overruns is reported for that task alone and the worker is restarted. A workbook is written to `.part` and renamed, so a lost worker never leaves half a file. Workers run with `OCR_WORKERS=1`. `--serial` is the old loop and the identity reference. `t20_dev_build.py --changed-only FILES --out DIR` builds the fixed 40-document family sample (`docs/t21_check/changed_sample.json`) and prints its invariant counts; the full DEV set is still rebuilt before a phase gate. No engine code changed.

## Added in run T21 phase 4 (scans: read it, never blank it)

- **A disputed spot is read again** (`engine/spot_readings.py`, called from `two_readers._second_look` through `_read_again`, so it runs where the scan is read, in the scan worker): every figure the second reader does not confirm (a pen mark or stamp over it aside; at most `AGAIN` = 80 a page) is cut out of the page picture, its box never reaching over the word beside it, and shown as 6 or 7 pictures (2x and 3x, stretched grey, two black-and-white ones, levelled when its line is tilted) to RapidOCR's recognition model (`ocr_rapid.read_lines`, one batch) and to Tesseract (4 of them, as sheets).
- **The vote** (`vote`, `settle`): each reading weighs its reader's confidence, half when it has no shape a page prints (`shape`), less when its column prints another shape (`column_kind`). `$1.951.72` is `$1,951.72` (notation). In a column whose figures all begin with a currency sign, a first digit shaped like the sign (`5974.28`) is the sign; that alone never settles a figure.
- **What is written**: the text with MORE than `CHANGE` = 0.5 of the weight (a majority; run 32, measured on 294 spots whose digital original is on disk: 0.6 gave 247 right, a majority 249, none made wrong at any share from 0.25 to 0.7) and 3 readings, else the first reading stays, and its note names what the readings enlarged say (`voted`). The vote never writes a text with letters, and a well-formed first reading read surely (`SOUND` = 90) falls only to both engines (`overrules`: one engine shown seven pictures makes one mistake seven times). SETTLED (0.75, 3 readings, BOTH engines) means no colour, a note only (`why: reread`). A text changed and not settled is amber (`why: best`). The page's sums are asked first, with every reading heard twice (`_proved`); a figure that lost its point is settled only by a reading that has it.
- **Ink over the print** (`two_readers._ink_apart`): a word is under a stamp or a pen only when colour other than the paper's stands apart from the dark print, in strokes, in one hue, and not in the print's own colour. The tint of receipt paper, the red and blue fringe of a screen picture's letters and headings printed in colour are no ink.
- **A line to write on** (`engine/write_on_lines.py`, both layouts, digital pages too): three or more underscores are a drawn line, not a value. They are dropped as dot leaders are, what stands behind one is a cell of its own, and a stored plan that names such a line is read without it. A blank inside a running sentence stays as printed.
- **A picture on a page of text is a page of its own** (`engine/picture_text.py`, `perception.ocr_pages`; PERCEPTION_VERSION 42): a placed picture of 100 x 36 pt and more, 1.5% to 85% of the page, that the layer's own words cover less than a quarter of (`areas`), is read by OCR once; when it prints content (12 sure words on 3 lines with a figure or a `label:`; `content`) its words become a page entry numbered page + k/100 (`4.01`), inserted right after its page, with the picture's own ruled lines and boxes, quality `ocr` and its own trust. So it is laid out, read a second time and marked like a scan, and the page it stands on is laid out exactly as without it. Both layouts give it columns of its own (As Printed: a document of its own in `_documents`; Organized: no table, record or group runs into it or out of it), it makes and proves no page furniture, and no heading is "repeated" from it. Its file page is `int(page)` (rendering, the scan worker, `source_pages`). The Layout check names it `page 4 (picture 1)` (`picture_text.said`, also the checker's `page_named`). A picture that prints no content (a logo, an illustration too small to read) is left out and listed. The second reader's "only I see it" figures count only inside the picture.
- **Scan furniture** (`structure_engine._repeated_furniture`): a line repeated at the top or foot of 3+ scanned pages is furniture as on a digital page, within 1.5% of the page height (`SCAN_DRIFT`) and 25% of its letter height, since a scan never lies at quite the same place; digital pages keep 2 pt / 0.5 pt.
- **`00.0`** (`two_readers._noughts`, READING_VERSION 5): read on a page that prints two-decimal figures, it is `0.00` with its point one digit late (both engines do it, so no reader disputes it); written `0.00`, the first reading kept as `read_as`.
- **No cell is emptied** (`excel_organized.mark_review_cells`): `_untrusted` and its helpers are gone. A cell not shaped like a word or a number is marked and kept.
- Measure: `tools/t21_spot_try.py` (the readings against the scan's digital original) and `tools/t21_twin_check.py` (a workbook's figures against it).

## Where to change what

- A word is read wrongly → INGEST (`perception.py`, `ocr_source.py`). Bump
  `PERCEPTION_VERSION`.
- A drawn box or ruled cell is missed → `page_model.py` (`fill_boxes`, `ruled_cells`)
  or `scan_lines.py` for scans.
- A block is the wrong kind (table vs kv vs note) → `structure_geometry.fallback_plan`.
- Regular puts a cell in the wrong place → `structure_engine` (the rule table above).
- As Printed columns or spans are wrong → `grid_solver.py` (pure function, unit-tested).
- As Printed cuts or joins text wrongly → `as_printed.page_cells` / `_segments`.
- How a sheet looks → the renderer only.

## How to add a renderer

1. Write `render_x(ws, ldoc)` in `app/services/excel_x.py`: iterate
   `layout_doc.cells(ldoc)` (or the sheets/blocks), write values, styles, merges. Read
   only the LayoutDoc.
2. If it needs a different structure, build its LayoutDoc in `engine/x.py` from the
   PageModel (copy the shape of `as_printed.build`), and keep the word-accounting check:
   every kept word in exactly one cell (`tools/as_printed_check.check`).
3. Add `layout=x` to the export route (`_organized_export(..., renderer="x")`) and to
   `structure_result`.
4. Add the corpus check and at least 3 synthetic pages per new rule.
