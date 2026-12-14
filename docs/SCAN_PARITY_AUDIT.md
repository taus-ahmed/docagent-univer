# SCAN PARITY AUDIT v2

Read-only audit. No engine, test or checker change. No model call: the replay cache gave 64 hits and 55 misses, with 0 live calls and 0 recorded. Not pushed.
Tool: `tools/t22_scan_parity.py` (`pairs`, `build-geo`, `build-llm`, `similar`, `compare`, `stage`). Outputs go to `local_docs/t22_parity/` (git-ignored); the full tables are `compare.md` and `compare.json` there.
Document names below are for diagnosis only. They must never become engine code.

## 1. The owner's requirement
- A digital document and a scan or photo of it must give the same workbook in all four downloads. That means the same columns, rows, order, merges, headings, cell types and formats.
- The only allowed differences are READING differences (characters the OCR read differently). They are counted separately and kept low.
- Every STRUCTURE difference is a fault (target 0). Scans and digital documents must run the SAME layout code once the words are known. Only reading is scan-specific.

## 2. Twin inventory and parity measurement

### Twins (DEV = 153 documents)
- **By name: 26 pairs, 21 digital originals.**
  - carson_bank_6pg has 2 members (photo_ and scan_, both 6 pages).
  - ccsu_invoice, irs_1099nec_ellis, irs_w2_2021 and utep_paystub each have a photo_ and a scan_ member (1 page).
  - 16 `local_docs/t17_real/*.scan.pdf` files are scans of the FIRST page of their original. For the 7 originals longer than one page, the original's first page was cut into its own PDF with its text layer intact (`local_docs/t22_parity/cut/`), so both members show the same page.
- **By text similarity:** the OCR words of every picture-only DEV document were compared against the text layer of every digital DEV document.
  - The 7 receipt photos (`receipt_photo/*.jpg`) best-match unrelated large documents (score ≤ 0.37), so they have no twin.
  - No other twin was found. All 26 scan members are picture-only (0 text-layer characters on every page).
- **Caveat:** isu_paycheck's "digital" original has a text layer that was itself made by OCR (T21 run 33). Its numbers below are not against ground truth.

### Method
- **Downloads:**
  - Organized and As Printed: `structure_result` (geometry only, as the route builds them).
  - Template download and Download Excel: `run_extraction` plus the blindset writers, replay only. The template for BOTH members is the digital member's inferred grid.
- **Cells:** compared over the document sheets (not Layout check or Legend).
  - EQUAL: same sheet/row/column, same text, type and format.
  - READING: same place with similar text (or both figures). A cell that is misread AND moved counts as reading and as structure.
  - STRUCTURE: everything else.
    - *moved*: the same text in another row or column. The bracket in the totals table counts moves to another column.
    - *split / joined*: one cell's text found in several cells of the other workbook, or the reverse.
    - *type/format*: same text, different cell type or number format.
    - *extra*: a scan cell with no digital counterpart.
    - *missing*: a digital cell with none in the scan.

### Per pair (D = digital, S = scan)

| pair (scan member) | output | columns D/S | rows D/S | reading diffs | structure diffs | extra cells | missing cells |
|---|---|---|---|---|---|---|---|
| photo_carson_bank_6pg | Organized | 5/11 | 147/193 | 6 | 529 | 114 | 25 |
| photo_carson_bank_6pg | As Printed | 9/13 | 167/178 | 24 | 596 | 99 | 62 |
| photo_carson_bank_6pg | Download Excel | 5/10 | 148/151 | 11 | 414 | 34 | 28 |
| scan_carson_bank_6pg | Organized | 5/5 | 147/168 | 0 | 450 | 38 | 2 |
| scan_carson_bank_6pg | As Printed | 9/12 | 167/165 | 4 | 548 | 53 | 60 |
| scan_carson_bank_6pg | Download Excel | 5/5 | 148/148 | 13 | 430 | 43 | 67 |
| photo_ccsu_invoice | Organized | 4/4 | 13/14 | 3 | 6 | 1 | 1 |
| photo_ccsu_invoice | As Printed | 4/4 | 14/15 | 3 | 16 | 1 | 3 |
| photo_irs_1099nec_ellis | Organized | 7/7 | 14/25 | 19 | 51 | 19 | 4 |
| photo_irs_1099nec_ellis | As Printed | 8/10 | 18/22 | 18 | 61 | 25 | 8 |
| photo_irs_w2_2021 | Organized | 9/8 | 20/15 | 22 | 56 | 16 | 19 |
| photo_irs_w2_2021 | As Printed | 8/8 | 18/14 | 19 | 56 | 16 | 16 |
| photo_utep_paystub | Organized | 9/12 | 37/37 | 35 | 113 | 24 | 17 |
| photo_utep_paystub | As Printed | 14/9 | 34/37 | 32 | 124 | 25 | 31 |
| scan_ccsu_invoice | Organized | 4/4 | 13/13 | 3 | 15 | 1 | 1 |
| scan_ccsu_invoice | As Printed | 4/4 | 14/14 | 2 | 9 | 1 | 2 |
| scan_irs_1099nec_ellis | Organized | 7/7 | 14/20 | 7 | 41 | 9 | 4 |
| scan_irs_1099nec_ellis | As Printed | 8/6 | 18/22 | 7 | 47 | 9 | 2 |
| scan_irs_w2_2021 | Organized | 9/7 | 20/20 | 10 | 54 | 8 | 6 |
| scan_irs_w2_2021 | As Printed | 8/11 | 18/17 | 18 | 62 | 15 | 7 |
| scan_utep_paystub | Organized | 9/11 | 37/40 | 15 | 104 | 19 | 7 |
| scan_utep_paystub | As Printed | 14/10 | 34/38 | 14 | 124 | 20 | 19 |
| bancofcal_xyz.scan | Organized | 3/3 | 36/36 | 0 | **0** | 0 | 0 |
| bancofcal_xyz.scan | As Printed | 2/2 | 36/36 | 1 | 50 | 1 | 0 |
| fiserv_merchant_5pg.scan | Organized | 6/6 | 35/40 | 5 | 116 | 6 | 2 |
| fiserv_merchant_5pg.scan | As Printed | 6/8 | 38/46 | 5 | 108 | 10 | 2 |
| flowparse_bank_us.scan | Organized | 5/5 | 22/24 | 12 | 78 | 2 | 6 |
| flowparse_bank_us.scan | As Printed | 5/5 | 23/23 | 12 | 3 | 0 | 1 |
| flowparse_card_us.scan | Organized | 4/4 | 27/29 | 4 | 87 | 0 | 0 |
| flowparse_card_us.scan | As Printed | 4/4 | 28/28 | 2 | 3 | 0 | 0 |
| flowparse_invoice_tax.scan | Organized | 6/6 | 20/18 | 4 | 12 | 0 | 4 |
| flowparse_invoice_tax.scan | As Printed | 6/6 | 19/18 | 4 | 5 | 0 | 5 |
| flowparse_po.scan | Organized | 4/4 | 14/15 | 1 | 39 | 1 | 0 |
| flowparse_po.scan | As Printed | 6/4 | 14/15 | 2 | 10 | 3 | 0 |
| idaho_travel_summary.scan | Organized | 5/7 | 18/19 | 0 | 44 | 14 | 0 |
| idaho_travel_summary.scan | As Printed | 6/6 | 16/20 | 1 | 44 | 18 | 1 |
| irs6744_1099NEC_1099K_garcia.scan | Organized | 7/9 | 34/59 | 15 | 124 | 27 | 13 |
| irs6744_1099NEC_1099K_garcia.scan | As Printed | 8/8 | 54/59 | 22 | 129 | 10 | 9 |
| irs6744_w2_mcguire.scan | Organized | 7/9 | 19/28 | 7 | 63 | 9 | 6 |
| irs6744_w2_mcguire.scan | As Printed | 8/8 | 29/28 | 11 | 48 | 2 | 5 |
| isu_paycheck.scan (twin not ground truth) | Organized | 9/10 | 35/37 | 40 | 155 | 36 | 29 |
| isu_paycheck.scan (twin not ground truth) | As Printed | 12/9 | 35/38 | 46 | 124 | 30 | 22 |
| mammoth_2pg.scan | Organized | 5/5 | 42/42 | 0 | **0** | 0 | 0 |
| mammoth_2pg.scan | As Printed | 5/5 | 42/42 | 0 | **0** | 0 | 0 |
| ou_check_stub.scan | Organized | 11/13 | 50/43 | 21 | 213 | 18 | 23 |
| ou_check_stub.scan | As Printed | 13/16 | 48/44 | 18 | 213 | 14 | 15 |
| saltlake_paycheck.scan | Organized | 3/2 | 3/6 | 0 | 8 | 4 | 0 |
| saltlake_paycheck.scan | As Printed | 3/3 | 3/6 | 0 | 9 | 5 | 0 |
| tcnj_financials.scan | Organized | 3/3 | 23/23 | 0 | 6 | 0 | 0 |
| tcnj_financials.scan | As Printed | 3/3 | 23/23 | 0 | 2 | 0 | 0 |
| unm_paystub.scan | Organized | 9/8 | 42/44 | 1 | 151 | 3 | 1 |
| unm_paystub.scan | As Printed | 9/12 | 45/49 | 5 | 113 | 9 | 3 |
| utah_paystub_2.scan | Organized | 6/6 | 33/33 | 1 | **0** | 0 | 0 |
| utah_paystub_2.scan | As Printed | 5/5 | 32/32 | 1 | 35 | 2 | 2 |

Merges, heading rows, value counts and the split of structure differences into moved/split/joined/type are in `local_docs/t22_parity/compare.md`.

### Totals

| output | pairs measured | same columns | same rows | same merges | pairs with 0 structure diffs | digital values | equal | reading | structure | moved (to another column) | split | joined | type/format | extra | missing |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Organized | 26 | 14 | 7 | 24 | 3 | 2,670 | 463 | 231 | 2,515 | 1,920 (388) | 35 | 16 | 5 | 369 | 170 |
| As Printed | 26 | 14 | 7 | 7 | 1 | 2,969 | 674 | 271 | 2,539 | 1,795 (972) | 61 | 28 | 12 | 368 | 275 |
| Template download | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| Download Excel | 2 | 1 | 1 | 2 | 0 | 834 | 59 | 24 | 844 | 662 (49) | 6 | 0 | 4 | 77 | 95 |

What this says, plainly:
- **Parity is possible with today's code.** Clean, simply laid-out scans come out structurally identical: mammoth_2pg in both downloads, and bancofcal and utah in Organized. tcnj is within 2 to 6 cells.
- **Structure differences outnumber reading differences about 10 to 1** (2,515 vs 231 in Organized; 2,539 vs 271 in As Printed). The problem is presentation, not reading.
- **Most structure differences are row moves within the same column** (Organized 1,532 of 1,920). One extra or missing row near the top shifts every cell below it, so a few line/row-building faults make hundreds of moved cells.
- **Moves to another column** (Organized 388, As Printed 972) and **column counts that differ** (12 of 26 pairs in each layout download) are the column-building faults.
- **As Printed loses merges on scans** (7 of 26 pairs keep the same merges; e.g. carson 44 → 27/25, fiserv 16 → 2). Merges there come from drawn strokes and rules, which a scan does not have in the same form (§3).
- **Download Excel** could be measured only for carson. Both members are a different model answer per member, so the structure counts there mix layout with model variation.

### What could not be measured, and why
- **Template download: 0 of 26 pairs.** The scan members were never recorded with the digital member's template. Several digital members were never recorded at all, because a cut first page or a document outside the probe set gives a new prompt. Live calls are forbidden in this run. Measuring it needs one recorded run of 26 scan members plus about 14 digital members with the shared template (owner approval, cents to a few dollars).
- **Download Excel: 24 of 26 pairs**, for the same reason (replay misses on the t17 scans and on the cut originals).
- **Held-out documents** (long_scan_25pg, IS-\*) were not reopened; the set is sealed. Their first-bad-stage entries below come from the T21 diagnosis plus the code map.
- **Limits of the comparator:**
  - It matches by sheet position and text, not by the page position of each printed word, so a row offset is counted cell by cell.
  - The reading/structure split uses similarity thresholds (0.5 at the same place, 0.75 for a moved misread), so a badly garbled label can count as missing + extra instead of reading.
  - "Heading rows" means rows whose cells are all bold. On scans, bold comes from ink, so that column partly measures bold detection.

## 3. Stage map (upload → four downloads)

Tags: SH = SHARED, DIG = DIGITAL-ONLY, SCAN = SCAN-ONLY, SH/C = SHARED-BUT-CONDITIONED.

**Reading (job time).** `perception_store.read` calls `perception.read_document`; a photo is first wrapped as a PDF by `_image_as_pdf` (SCAN).
- Text pages:
  - `page_words` from pdfplumber chars, carrying font, size as em, colour and rotation (DIG)
  - `_rules`, `_edges`, `strokes`, `page_boxes` (DIG)
  - fills, figures, hidden text, widgets (DIG)
  - `_bold_from_ink` (DIG on text pages)
  - `background` watermark pass (DIG in effect, see below)
- Scans: `ocr_pages` → `_read_by_ocr` → `ocr_words` → render, straighten, OCR, `ink_weight`, `scan_lines.find`, edges/boxes from ruled cells (SCAN).
- Then `side_zone` and `_lines_for` (SH/C).
- At download (`excel_organized.structure_result`): `_second_reading` / `two_readers` (SCAN), `letter_spacing.join` (SH), `scan_noise.clean` (SCAN), `ruled_rows.level_rows` (SH, needs boxes).

**(1) Organized**, `structure_engine._layout_document`:
- leaders, write_on_lines (SH); overset (DIG); box_starts (DIG); page_types (SH)
- `page_furniture` (SH/C)
- `_hidden_tags` (DIG)
- `fallback_plan` (SH), containing `_prose_between` and `_display_run` (SCAN)
- `_counter_repeats` (SH/C); `_watermark_lines` (DIG)
- `_panel_bands` / `_grid_bands` (SH); `_gap_bands` (DIG)
- `place_page` → `_kv_rows` (SH/C), `_label_style_parts` (SH/C)
- broken_figures, title_lines (SH/C), verify (SH)
- `_rules_to_cells` (DIG)
- writer; `scan_rules` retyping (SCAN)

**(2) As Printed**, `as_printed._build`:
- `column_starts` (SH/C)
- `page_cells`: stroke outlines (DIG), `_drawn_across` (DIG), `_small_beside_big` (DIG), `_own_baseline` (SH/C)
- `printed_rows.group_rows` + OCR cap-height pad (SH/C)
- `_tall_cell_rows` (DIG)
- `_solve_document` (SH); typing (SH)
- fills (DIG), `_stroke_borders` (DIG), rule borders (DIG), fold separators from strokes (DIG)
- `write_as_printed` (SH)

**(3) Template download and (4) Download Excel**, `extractor.run_extraction`:
- `preprocessor._process_pdf`, then `text_layer.read_page`. Char-based checks are DIG; reader-line grouping is SCAN; selective OCR is SCAN.
- (4) only: `shape_inference._infer_template_data` → `build_grid` → `compute_shape` (SH).
- `slot_extractor.run_slot_extraction` (SH), with three SCAN-only parts: the OcrText prompt, geometry-first slots on OCR pages, and `ocr_amount_repair`.
- `two_readers.apply` (SCAN).
- Writers: `excel_slot._write_slot_excel` (3) and `_write_inferred_sheets` (4) (SH).

**Where a layout rule runs differently or not at all on scans** (file:line, verified against the code where marked ✓):
- **perception.py**
  - :548 markup is read from text words only.
  - :585 `_sloped_lines` refuses OCR lines.
  - :696/700 `_beside_their_words` skips OCR words.
  - :742 a small OCR line is always taken as a superscript of the line below.
  - :1353-1377 chart labels come from text words only.
  - :1385 header-graphic reading never runs on the default path.
  - :1392 bold: fonts on digital pages, ink on scans (two detectors).
  - :1398 the `background` watermark pass runs before OCR and is never re-run, and OCR words have no colour or rotation for it to use.
  - :1531 an OCR word's `size` is INK height, not em. This is the root cause behind many size thresholds.
  - :1701 line tolerance is 0.5 for OCR vs 1/3 for text.
  - :1715 `_join_ocr_runs` runs on OCR only.
- **structure_engine.py**
  - :422 `style_unknown` words are left out of page bold.
  - :740 ✓ `_bold_label_pair` is off for OCR.
  - :1040 ✓ ONE_HEIGHT_RECORDS is off when `page.ocr`.
  - :3437 ✓ `_gap_bands` (side-by-side panels with no drawn rule) is off on OCR pages.
  - :4360 ✓ furniture drift is 1.5% of page height on scans only.
  - :5497 `_counter_repeats` uses a fixed ±2 pt with no scan drift.
  - :5381 `_watermark_lines` needs rotation.
  - :3963 `_rules_to_cells` (underline, subtotal, double rules) needs `page["rules"]`, which is pdfplumber only.
- **structure_geometry.py:** :91 `_display_run` and :1116 `_prose_between` are OCR only.
- **as_printed.py**
  - :108 `_tall_cell_rows` excludes OCR.
  - :209 `_mostly_bold` falls back when style is unknown.
  - :554 box letter needs real bold.
  - :715 `_style` ignores size for OCR.
  - :845 `_drawn_across` is text only.
  - :1078 outline boxes come from strokes.
  - :1296 `_small_beside_big` excludes OCR.
  - :1317 `_own_baseline` uses the line baseline for OCR.
  - :2038 cell pt is not converted from ink height, so scans are written about 30% smaller.
  - :2007 fills; :3355 fold separators; :3640/:3706 `_stroke_borders`; :3811 rule borders. All need vector strokes or rules.
- **Other files**
  - overset.py:46, box_starts.py:35, title_lines.py:87/140 and boxed_form.py:233 exclude OCR.
  - column_starts.py:39 has a 0.6 pt tolerance that never fires on scan jitter.
  - column_starts.py:108 has an em-based fixed width.

About 40 layout sites are conditioned on the scan, and one root input differs: size is ink height, not em. Scans also have no `rules`/`strokes`/fills, no colour and no rotation. These sites are the mechanism behind the owner's 27 → 9 example: a digital fix lands in a branch, threshold or input that scans never reach.

Legitimate reading-only switches, which stay: OCR and its ladder, deskew, confidence and trust flags, `scan_noise`, `two_readers`, `scan_rules` retyping, RapidOCR baseline snap, `_unstack`, the slot path's grounding floors, and OcrText.

## 4. First bad stage (job 279 S1-S5, hold-out gaps)

Method: `t22_scan_parity.py stage` shows, for each finding, the words the reader produced (with confidence and line id) and the cells that hold them, on the photo and on the digital twin.

| item | evidence | first bad stage | class |
|---|---|---|---|
| S1 wrong digits (`87,187.52`, `$14.305.21`, `$14,355.21`, `07/06/2019`) | the OCR words already hold them (conf 71, 49, -, 99.9) | reading | reading |
| S2 garbled labels (`Toeoe s`, `eest`, `Debite`, `u nd nmne`) | the OCR words already garbled | reading | reading |
| S3a logo and badge words (`C AR S…B A NK`, `EST. 1886`, `FDIC`) | read correctly, letter by letter; the digital path never reads them, because the logo is a picture | reading SCOPE: the scan reader reads picture areas that the digital path treats as pictures; the furniture filter then does not catch them | presentation |
| S3b `Page n of 6` | digital: listed on Layout check as a page number; scan: written as a value | furniture filter (SH/C: scan drift tolerance; `_counter_repeats` fixed ±2 pt) | presentation |
| S4a blank fill-in lines → `$ 5 3 d e` | the OCR makes words out of drawn lines; the digital has no such words | reading (the reader turns ink lines into glyphs); `scan_noise` does not remove them | reading |
| S4b fine-print paragraphs | the digital As Printed ALSO writes them (`E191`…`A207`) and Organized lists them on Layout check; the scan Organized writes them | paragraph filter (`_prose_between` is OCR-only and fails on garbled words) | presentation |
| S5.1 `Previous` / `balance` | words right; y=561 vs 557, put on two lines (p1l21, p1l22) | line building (`_lines_for`, OCR tolerance) | presentation |
| S5.2 `Credits` on the previous-balance row | `Credits` (y=569) on line p1l22 together with `balance` | line building | presentation |
| S5.3 `122 W` / `Main` | `122`/`W` on p1l4, `Main` on p1l5 (y 139/135/139) | line building | presentation |
| S5.4 `Deposit` / `131` in two cells | on other rows the `=` is read as its own word; on these 2 rows it is likely not read, which leaves a wide gap | reading → then column building (not verified row by row) | reading (plausible) |
| S5.5 `*` dropped on `4419*` | the OCR word is `4419` with no `*`; the digital gives `4419*` | reading | reading |
| S5.6 checks tables in columns D,I,M vs D,J,M | each page's table is solved alone, and the scan's x positions jitter; the 0.6 pt column tolerance does not fire | table and column building | presentation |
| S5.7 `Current Payment Due Date` missing | no OCR word for it (`u nd nmne`) | reading | reading |
| S5.8 `NBR 131` on its own row | digital: inside the description cell; scan: the wrapped second line is not joined to its record | line/row building (wrapped-value join) | presentation |
| long_scan_25pg row offset (hold-out) | the scanned page's header lines (`CHECK DATE:`, `Report generated:`…) stay inside a vendor's group and take its filled-down key; the digital twin has no offset (T21: 4 → 0) | furniture filter (page-header lines not recognised on the scan: the drift and size tolerances differ, and `_counter_repeats` has no scan drift) | presentation |
| IS-\* footer lost (hold-out, DIGITAL) | `Prepared by:` + firm name dropped by the text-only-page rule after the Phase 3 split | paragraph/furniture filter (structure_engine ~6435) | presentation (not a scan fault) |

Count: 6 reading (S1, S2, S4a, S5.4 plausible, S5.5, S5.7) and 10 presentation (S3a, S3b, S4b, S5.1, S5.2, S5.3, S5.6, S5.8, long_scan, IS-\*). Of the presentation faults, 4 are line building, 4 are furniture/paragraph filters, 1 is column building and 1 is reading scope. The measured table agrees: reading differences are about 1/10 of structure differences.

## 5. Design: scans use the digital layout code

**One page contract.** After reading, every page, digital or scan, is the same record, and the layout stage never asks where it came from:
- words: `text, x0, x1, top, bottom, baseline, size_em, bold, italic, colour?, rotation, conf, source=text|ocr`
- `lines`, built by ONE line builder with tolerances in em units
- `rules` and `strokes` (with thickness), `boxes`, `fills`
- `picture_areas` (logos, badges, charts, signatures)
- `reading`: per-page trust and confidence, used only by review marking

**What the scan path must hand over** (all inside the reading stage):
1. `size_em` from ink height via one conversion at the reader boundary, done once in `ocr_words`. It replaces the scattered OCR_CAP_HEIGHT fixes and removes the 30% small-font, row-height and threshold drift.
2. Deskewed boxes and baselines (exists today).
3. `rules` and `strokes` from `scan_lines`, in the pdfplumber schema with thickness. Fills from pixel darkness.
4. `picture_areas` from the image: dense non-text ink such as a logo or badge. Words inside them get the same treatment as text inside a picture on a digital page.
5. Bold from ink (exists). Colour and rotation as measured, or None.
6. `conf` and the reading ladder (two readers, spot re-reads, figure vote), unchanged.

**What stays scan-specific:** OCR engines and their ladder, deskew, `scan_noise`, confidence and trust flags, the review marks on low-confidence cells, and the slot path's grounding floors.

**Smallest set of changes, in order:**
- (a) `size_em` at the reader boundary.
- (b) One line builder: the same em tolerance, with `_join_ocr_runs` and `_unstack` moved into reading.
- (c) `scan_lines` emits `rules`, `strokes` and fills in the digital schema.
- (d) `picture_areas` on scans.
- (e) Delete the ~40 `origin == "ocr"` / `page.ocr` / `style_unknown` layout branches listed in §3, one family per change. Each branch becomes the digital branch.
- (f) Furniture and repeat tolerances become one measured jitter per page (0 on digital pages, as now).

**Digital output must not change, by construction:**
- Every change in (a)-(d) only touches OCR words and pages.
- Every deletion in (e) keeps the branch digital pages already take.
- (f) keeps 0 drift on digital pages.

It is verified before each commit:
- **golden diff:** 0 differences on all 80 v2 documents, four downloads each (`golden_diff.py`)
- **the 40-document family sample:** 0 differences (`t20_dev_build.py --changed-only`)
- **the DEV digital documents:** 0 cell changes, through the checker

A change that moves any digital cell is rejected or redesigned, never accepted with a note.

## 6. Keeping parity forever

**(a) A twin-parity check.**
- **Twin manifest:** a new `docs/twins.json` with file hashes, each scan member paired with its digital member (or cut pages). The manifest is test data only; the engine never reads it.
- **New checker invariant, I29 TWIN:** per pair and per download, the structure differences, listed by class (moved, other column, split, joined, type/format, extra, missing). Reading differences are listed separately with both readings. The `compare` part of the tool is the first implementation.
- **CI test** `tests/test_twin_parity.py`:
  - It runs on FROZEN readings (the stored perception pickle of each scan member), so it tests layout only, takes seconds rather than about 13 minutes of OCR, and does not depend on OCR versions.
  - It fails when any pair's structure count rises above a ratchet file. The ratchet only goes down, and the target is 0.
  - A second, slow job re-reads the scans nightly and reports reading differences.

**(b) Development rule.** Any change to a layout file is measured on BOTH members of every twin pair before commit. The structure count must not rise for any pair, and a digital-only improvement that leaves a twin's structure count unchanged where it should have fallen is reported as such. A new `if origin == "ocr"` (or `page.ocr`, `style_unknown`) in a layout module fails a lint test. The allowed list is the reading modules only: perception's OCR functions, ocr_source, scan_noise, two_readers, scan_lines and the slot path's confidence floors.

**(c) Rule text** for `docs/` and for `CLAUDE.md` (Common Gotchas). It is not added in this run, because only this report may be committed:
> **Scans and digital documents share ONE layout stage.** Reading is the only scan-specific part: OCR, deskew, confidence, the reading ladder. Once a page's words, lines, rules and pictures are known, the same code builds rows, columns, headings, merges and filters for both. A layout rule may not test `origin == "ocr"`, `page["ocr"]` or `style_unknown`; if a scan lacks an input the rule needs, the READER must provide it (size in em, rules and strokes from pixels, picture areas). Every layout change is checked on both members of the twin pairs (`tests/test_twin_parity.py`); structure differences between twins are faults, reading differences are listed.

## 7. Order of work (by visible gain; each step is capped at 2 runs)

| # | step | size | fixes | owner can eyeball after |
|---|---|---|---|---|
| 1 | Twin manifest + I29 + frozen-reading CI test with the ratchet at today's counts (no engine change) | S, 1 run | makes regressions impossible to miss | this table regenerated by one command |
| 2 | `size_em` at the reader boundary + one line builder (em tolerance) | M, 2 runs | S5.1, S5.2, S5.3, S5.8, most of the 1,532 same-column row moves | carson photo p1: `Previous balance` in one cell, `Credits` above `Deposits/credits`, `122 W Main` in one cell |
| 3 | Delete the layout OCR branches, family by family (bold/label pairs, one-height records, gap bands, tall cells, small-beside-big, title lines, overset, box starts) | M-L, 2 runs | column differences (12/26 pairs), moves to another column (388 / 972) | utep, ou_check_stub, irs W-2/1099 scans: same column count as the digital |
| 4 | `scan_lines` → `rules`, `strokes` and fills in the digital schema | M, 2 runs | merges and borders in As Printed (7/26 → most), underline/total rules, S5.6 per-page column drift | carson As Printed: borders and merged headings as on the digital |
| 5 | Furniture/repeat tolerance as one measured jitter; `picture_areas` on scans | S-M, 1-2 runs | S3 (logo, badge, page numbers), long_scan_25pg page-header rows | every carson page: no `FDIC`, `EST. 1886`, `Page n of 6` cells |
| 6 | Paragraph filter on geometry, not spelling; ink-line glyphs on rules dropped in reading | S, 1 run | S4 (paragraph rows, `$ 5 3 d e` junk) | carson pages 5-6 match the digital |
| 7 | Reading ladder for figures and labels (owner rules S1.1-S1.4, S2) | M, 2 runs | S1, S2, S5.5, S5.7 (reading) | the S1 figures and the ledger arithmetic on every row |
| 8 | Record the scan members once with the digital template (owner approval, cents) so the template download and Download Excel are in I29 | S, 1 run + a live record | template-download parity measurable | four-download table, no "not measured" |
| - | IS-\* footer (digital, separate): the text-only-page rule keeps a `label:` + value pair | S, 1 run | IS-\* I17 | IS-\* page 2 footer in Organized |

Steps 2-6 touch layout only and must each show golden 0 / sample 0 on digital documents. Step 7 touches reading only.
