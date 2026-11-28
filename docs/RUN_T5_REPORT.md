# RUN T5 Report

Branch `fix/review-fixes`. Date 2026-11-28. No live calls, no `.env` read, no deploy,
no flags changed. Prompt: docs/RUN_T5_PROMPT.md (a0f5620).

| item | commit | status | key number |
|---|---|---|---|
| 1 page furniture | 8931fa5 | DONE | title in 1 cell (was 8 on staging, 3 glued); 1 header row; 0 footer rows (was 8) |
| 2 one table across pages | 688c770 | DONE | 90/90 rows with TYPE/STS/DESCR in page-1 columns; 0 glued; 90/90 dates, 105/105 numbers |
| 3 sub-lines | 026dcc0 | DONE (one sub-part NOT DONE, see below) | sub-line column 90/90; 0 empty group rows; 14/14 subtotals match; total 237,183.08 |
| 4 verify and correct | this commit | DONE | dev right-header 95.6 → 99.3 %, right-row 83.8 → 99.3 %; tests/acceptance 79/79 |

**How it was measured.**
- `tools/layout_snapshot.py` (new): structure layout, geometry fallback, of all 82
  documents — the 69 PDFs under tests/test_pdfs (61 + 8 in round2) and the 13 keyed
  documents — and a per-document diff. Perceptions are cached by file hash under
  local_docs/t5 (perception.py is unchanged by T5).
- The acceptance checks per item were printed by a checker run on the real PDF
  (local_docs/DocAgent_testdocs/invoice/mobile_vendor_list_8pg.pdf) through three
  paths: the deterministic geometry fallback; a stubbed model plan shaped like the
  staging plans (title lines in one region on page 1, the subtitle among the group
  lines on later pages, the header line as header); and an adversarial stub (pages
  6–8: header line not marked, the plan's own five coarse columns) reproducing the
  staging page-7 shift. Outputs are in local_docs/t5/i*_accept_*.txt.
- "Before" for an item = the engine at the previous item's commit (item 1: a0f5620,
  which contains 6c29810), plus the staging workbook local_docs/test101/job_170
  (9aeed97, real model plans) where it shows the failure.
- Each rule has synthetic layouts that are not the vendor list (German, French,
  Spanish, English; 1–4 pages; 3–6 columns; 6–16 pt) in tests/test_t5_page_furniture.py,
  tests/test_t5_one_table_across_pages.py and tests/test_t5_sub_lines.py, each run
  through the fallback and (where a plan matters) a stubbed model plan. 11 of the 13
  tests fail on the pre-T5 engine (the other 2 are guards that must pass on both).

## Item 1 — Page furniture (commit 8931fa5)

**Acceptance (from docs/RUN_T5_PROMPT.md):** no cell contains the page title text
except the title once; no title words appear as a group/vendor; no repeated
header rows; 0 glued cells that join a title with other text.

**Rule.** `structure_engine.page_furniture`. TRIGGER: a line in the run of lines
at the very top (or very foot) of its page whose text and font size repeat at the
same height on at least 3 pages; the text may differ only in one bare page counter
(1–4 digits). Top furniture is kept on the first page that prints it; foot
furniture is left out on every page. WRONG FIRE: a document whose pages each open
with the same content line at the same height (it is kept once, on its first page,
and every exclusion is listed with its reason on the Layout check sheet). A
differing amount or date never matches, so a carried balance at the top of each
page stays content. Furniture is stripped from every plan list (lines, headers,
group lines, carried lines) for model and fallback plans; title lines of
different sizes are separate cells; a plan's group line in another size than the
table body is not a group.

**Thresholds (82 documents: 69 corpus + 13 keyed; 30 have ≥2 pages).**

| min pages | pos tol (pt) | docs affected | lines left out | holding an amount | wrong exclusions seen |
|---|---|---|---|---|---|
| 2 | 2 | 10 | 158 | 0 | 2× `CHECK DATE: …` table sub-line (a date inside a table) in 2 docs; 5 table-heading lines in long_digital |
| **3** | **2** | **9** | **147** | **0** | none found (every line inspected) |
| 4 | 2 | 6 | 138 | 0 | none, but the 4-page HTR/BOA footers (on 3 pages) are missed |
| 5 | 2 | 2 | 95 | 0 | misses all 4–6-page documents |
| 3 | 1 | 9 | 147 | 0 | same as 2 pt |
| 3 | 4 | 9 | 149 | 0 | +2× `CHECK DATE: …` (a dated table sub-line) |
| 3 | 8 | 9 | 151 | 0 | +4 dated table sub-lines |

**Before (vendor list).** Staging, job_170 (model plans, 9aeed97): the title
appears in 8 cells (`A1`, `A34`, `A69`, `A105`, `A142`, `A186`, `A217`, `A251`), 3 of
them glued: `City of Mobile VENDOR INVOICE LIST`; `VENDOR | INVOICE LIST` is a
vendor on 3 rows (A36:B38); the column-header row is written 5 times. Offline at
a0f5620, geometry fallback: the footer `Report generated: | 06/24/2026 14:36 | Page
| n` is a sheet row on all 8 pages, plus `User:` / `Program ID:` on page 1; stubbed
model plan (title lines in one region, title among the group lines on later pages):
`A1 = City of Mobile VENDOR INVOICE LIST` (glued) and the same 8 footer rows.

**After (both paths, printed by the checker):**
```
fallback: title 'City of Mobile' in 1 cell: A1 'City of Mobile'; glued 0
          title 'VENDOR INVOICE LIST' in 1 cell: A3 'VENDOR INVOICE LIST'; glued 0
          group cells holding title text: 0; header rows: 1 (row 5: # | Name | INVOICE | P.O. ...)
model:    title 'City of Mobile' in 1 cell: A1; 'VENDOR INVOICE LIST' in 1 cell: A2; glued 0
          group cells holding title text: 0; header rows: 1
excluded (Layout check): 3 footer lines x 8 pages "page footer (printed at the same place
          on 8 pages)"; title, subtitle, column header x 7 pages "repeated page header
          (... kept once, on page 1)"
```

**Corpus change list (82 docs, fallback, `tools/layout_snapshot.py`, base a0f5620 → 8931fa5): 9 changed.**

| document | cells before → after | what changed |
|---|---|---|
| corpus/201403_cfpb_closing-disclosure_cover-H25B | 624 → 616 | 4 page footers `CLOSING DISCLOSURE / PAGE n OF 5 • LOAN ID …` left out |
| corpus/round2/201403_cfpb_closing-disclosure_cover-H25B | 624 → 616 | same |
| corpus/round2/201403_cfpb_closing-disclosure_cover-H25E | 439 → 431 | same |
| corpus/round2/HTR-043235 (1) | 430 → 424 | footer `How to read your statement n` left out (3 pages) |
| corpus/round2/HTR-043235 | 430 → 424 | same |
| keyed/boa_how_to_read | 430 → 424 | same |
| keyed/carson_bank_6pg | 432 → 423 | running header `JOHN TEST Account Number: 6547` kept on page 2 only (pages 3–5 left out); rows renumbered |
| keyed/long_digital_25pg | 2851 → 2785 | its carson + card-statement + vendor-list pages: running headers, footers; a reprinted card-statement table heading on page 8 written once (page 7) |
| keyed/mobile_vendor_list_8pg | 1289 → 1253 | 8 footer rows and `User:`/`Program ID:` left out |

Position check, a0f5620 → 8931fa5: carson missing 2 → 5 (the key lists the running
account header as content on pages 2 and 3; the owner's rule makes it furniture),
long_digital missing 14 → 19 (+6 heading items the key lists on page 8, −1 title now
found) and 4 `exclude:` items no longer placed; vendor list extra 125 → 89.

## Item 2 — One table across pages (commit 688c770)

**Acceptance:** all 90 invoice rows have TYPE, STS and DESCR in the same columns as
page 1; 0 cells where invoice number, P.O. and date are glued; every INV DATE cell is
a date and every INVOICE NET cell is a number (print the counts).

**Rules.**
1. *Continuation by a reprinted header* (`_strip_furniture_from_plan`). TRIGGER: the
   furniture left out on a page includes a line equal to an earlier table's column
   header line; the page's first table then continues that table, with its columns,
   headings and date columns, whatever columns the plan gave. WRONG FIRE: two
   different tables printing identical headings, the second at the top of later pages.
2. *A dated record is not a summary laid across* (`structure_geometry.across`).
   TRIGGER: a line with a date and an amount cut into ≥ half as many pieces as the
   heading has columns. WRONG FIRE: a dated summary line printed in many pieces.
   Census: `across()` fired on 11 lines in 9 docs; only the 4 dated ones (vendor list
   and its copy) are exempt at any fraction 0.25–0.75; without the date condition
   CFPB's summary lines (no date) would be exempt too.
3. *Left-edge anchoring* (`anchored_column`). TRIGGER: a word that starts inside a
   left-aligned column, runs past its right edge, is no amount or date, and that
   column is still empty on the row. WRONG FIRE: a value starting left of its own
   column's boundary while the column before is empty. No threshold.
4. *A record ending in a colon is no label line* (`_figure_label`). TRIGGER: a
   `Label:` chunk holding a date and ≥ 2 figures. WRONG FIRE: a label naming a dated
   period with a second figure in it, placed word by word.
5. *Dateless text out of a date column* (`_label_out_of_date_columns`). TRIGGER: a
   column whose other ≥ 5 values are ≥ 90 % dates holds a cell with letters, no date,
   no amount; it moves to the nearest empty non-date column on its left. A cell holding
   a date or amount never moves. Census over share 0.8/0.9/1.0 × min 3/5/10: the same 2
   cells move in every setting (`90 INVOICES` in the vendor list and its copy).

**Before** (item-1 engine 8931fa5; checker output). Fallback: 88 invoice rows found,
21 glued cells (`08632520260515 26008787`, `26003220BenjaminJone 26003220` ×18,
`AJ1H23L 26008082 04/25/2026 H062426 20218289 122.95 122.95 06/24/2026 INV PD ITEM:` ×2),
INV DATE 89 cells / 88 dates (`90 INVOICES`), vendor groups lost on pages 5 and 7.
Stub with the staging shape (pages 6–8: header not marked, own 5 columns): 87 rows,
TYPE filled on 66/87, 71 glued cells (`1003733 26009164 | 05/14/2026 …`), INV DATE
88 cells / 66 dates (`H062426 20218293` …), INVOICE NET 97 / 75 numbers (`06/24/2026` …).
Staging job_170: only 40 of 90 rows had INV/CRM under TYPE; rows 238–246 glued
`1003733 26009164 05/14/2026` in column A.

**After** (fallback, stub, adversarial stub — identical):
```
invoice rows: 90; TYPE 90/90, STS 90/90, DESCR 90/90 (cols K, L, M as page 1); INV/CRM under TYPE 90/90
glued cells: 0
INV DATE cells: 90, dates 90;  INVOICE NET cells: 105, numbers 105
```
Corpus change list (8931fa5 → 688c770): **2 documents** — keyed/mobile_vendor_list_8pg
1253 → 1290 cells and keyed/long_digital_25pg 2785 → 2822 (its copy of the vendor
list): the +37 are vendor ID/name cells on pages 5 and 7 and split glued cells.

**Full suite after item 1:** 6047 passed, 1 skipped, 19 xfailed, 0 failed (42 min).
**After item 2:** 6053 passed, 3 failed — the 3 failures are tests/test_t5_sub_lines.py,
the item-3 tests, which were in the working tree (uncommitted) and are not meant to
pass on the item-2 engine; every committed test passed.

## Item 3 — Sub-lines belong to the record above (commit 026dcc0)

**Acceptance:** exactly 90 invoice rows plus the vendor subtotal rows; 0 rows whose
first cell is the sub-line label; the sub-line column is filled on 90 of 90 rows; none
orphaned at a page top; vendor ID and vendor name are columns with headers on every
row; 0 empty group rows; vendor subtotals and the grand total (237,183.08) match the PDF.

**Rules.**
1. *Sub-line → column* (`_place_table`). TRIGGER: a `Label: value` line inside a table
   whose label is no column heading, at the font size of the line above (±0.5 pt),
   closer to it than 0.8 × the table's record pitch — or the first body line of a
   continued page; it becomes a column of the record above, headed by its label, one
   column set for the whole table across pages, typed; the label words count as
   placed. At a page top it goes to the last record of the page before, in that
   column. WRONG FIRE: a table whose own records are `Label: value` lines set tighter
   than its other records. Census of the share: 0.4, 0.6, 0.8 → the same 176 sub-lines
   in 2 docs (vendor list + its copy); 1.0 and 1.2 → +5 wrong attachments
   (`Total:`-style lines in INV-2024-0089, PO-2024-0041, HTR ×2, boa_how_to_read).
2. *A subtotal ends its group.* TRIGGER: after a row of amounts only, a line with no
   date belongs to no group until the next group line (a record keeps the group).
   WRONG FIRE: an amount-only line inside a group followed by a dateless line of the
   same group.
3. *A foot-of-page group heading whose records open the next page leaves no empty
   row.* TRIGGER: the next page's first rows inherit that group.
4. *A group line is never prose ending a table* (geometry). TRIGGER: an identifier
   then a name (no date, no amount) directly above a record. WRONG FIRE: a numbered
   12-word sentence directly above a table row.
5. *Absorbed lines keep their group role*; *a group-shaped line set off at the foot
   of a grouped table is its group line* (WRONG FIRE: a `2024 SUMMARY`-shaped closing
   line under a grouped table shows as an empty group).
6. *Wrapped form values.* TRIGGER: a piece printed apart from its label (a gutter
   between) continues onto the next line when that whole line is wrapped pieces at the
   same left edges and nothing is printed under the label. WRONG FIRE: a two-line value
   column next to a label whose own value is on the next line, printed at the value's
   edge. A first version (treat the piece as the label's value) moved cells in 20
   corpus documents and glued two `Total …` lines on SampleBill; it was narrowed until
   only utah changed.

**Before** (item-2 engine 688c770, fallback): 1 empty group row
`295877 | DAUGHTRY'S LAWN CARE LLC` at the foot of page 3; the grand total row carries
the last vendor (`294187 | SECOR ENTERPRISES, INC. | 90 INVOICES | 237,183.08`); 25
vendor groups recognised instead of 31, so 2 subtotals mismatch (GULF COAST
495.78 vs 1,456.74 summed; SECOR 54,271.94 vs 56,871.30); 6 vendor lines placed as
text in column C (`80068 HACKBARTH DELIVERY SERVICE INC`, `270921 THE WATER WORKS …`,
…); 26–28 "printed words not placed: CHECK DATE: …" flags on every page. Staging
job_170: 90 `CHECK DATE: | 2026-06-24` rows of their own (label under INVOICE, date
under P.O.), one orphaned at the top of page 3 (row 71). Pay stub (a0f5620):
`B6 Marketing Operations` / `B7 Specialist`, `D6 1069 Echo Lane` / `D7 Grand Rapids, MI,
34900` / `D8 United States`.

**After** (fallback, stub and adversarial stub agree):
```
table rows: 90 invoice + 14 subtotal; other rows: A1 'City of Mobile', A3 'VENDOR INVOICE
  LIST' (titles), the grand total row, the closing line '** END OF REPORT … **'
rows with the sub-line label in a cell: 0; sub-line column N 'CHECK DATE' filled 90/90
sub-line values on non-record rows (orphans): 0 (pages 3 and 7 tops attach to the last
  record of pages 2 and 6, typed as dates)
records without vendor ID + name: 0; header row: A '#', B 'Name'
empty group rows: 0; vendors 31: 14 subtotals equal their records' sum, 17 one-invoice
  vendors (the PDF prints no subtotal for them)
sum of invoice nets 237,183.08 = grand total row (D '90 INVOICES', H 237,183.08), no group
flags: none
pay stub: B6 'Marketing Operations Specialist', D6 '1069 Echo Lane Grand Rapids, MI,
  34900 United States'
```
"Exactly 90 invoice rows plus the subtotal rows": the table holds those plus the grand
total row, which the acceptance itself requires; the closing line is a separate row.

**NOT DONE: label-free address lines.** On unm_paystub `1 University of New` / `Mexico`
stay two cells. No layout property found separates a wrapped line from the next line of
an address block: "the next line's first word would not have fit" fires on `1 University
of New` + `Mexico` and equally on `Payroll Department` + `MSC01` (measured); the key
also lists them separately. Only values with a label wrap.

**Corpus change list (688c770 → 026dcc0): 4 documents.** mobile_vendor_list 1290 → 1280
and its copy in long_digital 2822 → 2812 (CHECK DATE label words counted, group rows
fixed, empty group row removed); utah_paystub_2 68 → 65 (3 wrapped pieces joined);
carson_bank_6pg 423 → 423 (moved only: the T4 sub-line code had turned the lone line
`Principal Summary:` into a column and carried `New Balance 913.01` onto the previous
page; both are now where they are printed).

**Full suite after item 3:** 6056 passed, 1 skipped, 19 xfailed, 0 failed (44 min).

## Item 4 — Verify and correct

**Position check** (`tools/position_check.py --engine new`, all 13 keys). Baseline = T4
final c8026fb (before 6c29810); a0f5620 (6c29810 in) differs from it only on the vendor
list (missing 28 → 26).

| document | T4 c8026fb hdr / row % | now 026dcc0 hdr / row % | missing T4 → now |
|---|---|---|---|
| boa_how_to_read | 100 / 100 | 100 / 100 | 2 → 2 |
| flowparse_invoice_tax | 100 / 100 | 100 / 100 | 0 → 0 |
| long_digital_25pg | 96.0 / 96.0 | 96.0 / 96.0 | 14 → 19 |
| mammoth_2pg | 100 / 100 | 100 / 100 | 0 → 0 |
| mobile_vendor_list_8pg | 93.9 / 73.6 | **100 / 100** | 28 → 2 |
| unm_paystub | 100 / 100 | 100 / 100 | 0 → 0 |
| utah_paystub_2 | 95.2 / 95.2 | **100 / 100** | 0 → 0 (split 2 → 0) |
| carson_bank_6pg | 97.5 / 96.1 | 97.1 / 95.7 | 2 → 5 |
| flowparse_bank_us | 98.2 / 98.2 | 98.2 / 98.2 | 0 → 0 |
| flowparse_cafe | 100 / 100 | 100 / 100 | 0 → 0 |
| flowparse_neobank | 92.3 / 92.3 | 92.3 / 92.3 | 0 → 0 |
| irs6744_1099NEC_1099K_garcia | 0 / 0 | 0 / 0 | 30 → 30 |
| irs6744_w2_mcguire | 0 / 0 | 0 / 0 | 10 → 10 |
| **dev total** | 95.6 / 83.8, glued 30 | **99.3 / 99.3**, glued 1 | 44 → 23 |
| **heldout total** | 87.5 / 86.6, glued 7 | 87.2 / 86.3, glued 7 | 42 → 45 |

**Every key item that got worse (9; full list local_docs/t5/pos_worse.txt):**
- carson_bank_6pg page 3: `JOHN TEST`, `Account Number:`, `6547` missing — the running
  account header, printed at the same place on pages 2–5, is kept once (page 2) by the
  item-1 rule the owner specified; the key lists it as content on pages 2 and 3.
- long_digital_25pg page 8: headers `Date Submitted`, `Submitted Amount`, `Chargebacks/
  Reversals`, `Adjustments`, `Fees`, `Amount Processed` missing — page 7 ends with the
  same table (same headings, dates continue 05/11 → 05/12); now that page 7's footer is
  furniture the table is read as continued and the heading is written once, on page 7.
  The key writes it again on page 8 (`table:` rather than `continued:`).
- The vendor list's 2 remaining misses are `295877` / `DAUGHTRY'S LAWN CARE LLC` on
  page 3: its group heading is printed at the foot of page 3 and its record on page 4;
  item 3 requires 0 empty group rows, so the group appears only on page 4. The key
  places it on page 3.
Improved: vendor list 101 fail entries fewer, utah 2, long_digital 5.

**tests/acceptance, run once on its own:** 79 passed (66 s). It is also inside the full
suite (`testpaths = tests`).

**docs/RUN_T4_REPORT.md corrected** (a "Corrections (RUN T5)" block plus inline notes):
item numbering (items 1/2 duplicate 3/4; commits are item-3 … item-8); the sub-line
work was misdescribed (same font size, not smaller; no ANNOT columns; broken page-top
carry; a cited test file that never existed); page furniture and one-table-across-pages
were never implemented; item 5's "0 empty group rows" broken by 6c29810 and "23/23
vendor IDs" untrue of the fallback; item 7's 12 vs 712 cause (the PDF prints $712: an
unmapped glyph U+FFFD in the form's grey at x = 525.8 before `12`, under the red markup,
is lost in extraction); measurements stale (predate 6c29810, no tests/acceptance).

## Layout check sheet

Every line left out by these rules is in `lay["excluded"]` with its reason, which
`excel_organized.structure_result` writes to the Layout check sheet:
`page footer (printed at the same place on N pages)` and `repeated page header
(printed at the same place on N pages; kept once, on page P)`. Corpus-wide the furniture
rule leaves out 147 lines in 9 documents, 0 of them holding an amount; the footers that
hold a date (`Report generated: 06/24/2026 14:36 Page n`) are outside any table. No other
T5 rule drops a cell: sub-line values move into a column, labels become one header,
dateless captions move left; no cell holding an amount or date is moved by the
date-column rule or the left-edge anchoring.

## What is NOT DONE or NOT MEASURED

- NOT DONE: label-free address lines wrapping (item 3, above).
- NOT MEASURED: real model plans. No live calls were allowed; the model path was tested
  with stubbed plans only. Staging's job_170 plans are not stored locally.
- NOT MEASURED: the organized export through the HTTP route (`?layout=organized`) and
  the xlsx writer on staging; the checker reads the layout the writer writes.
- A sub-line label first seen on a later page than the table's header row gets a
  column but no heading cell (the header row is written once, on the first page). Not
  present in the corpus.
- The T4 two-line-record fusion (`_merge_two_line_records`) keys on a `£` number format
  — tuned to one document; untouched by T5.
- 61 PDFs under tests/test_pdfs + 8 in round2 = 69, + 13 keyed = 82 documents; 30 have
  two or more pages, so the furniture rule cannot be exercised on the other 52.
