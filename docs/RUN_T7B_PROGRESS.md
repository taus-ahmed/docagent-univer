# RUN T7b progress

Prompt: docs/RUN_T7B_PROMPT.md (632553e). Branch fix/review-fixes. No push, no merge, no
deploy, no model calls, no environment file read. Templated runs use the dev STUB
provider only. Measurements in local_docs/t7b/ (final numbers in local_docs/t7b/final/).

## Commits
| stage | commit | what |
|---|---|---|
| 0 | 632553e | prompt saved |
| 2 | 68dd79b | boxed tax forms read by their drawn boxes (Regular) |
| 1 | 7c75bb3 | no ###, print setup, contrast, nothing cut (As Printed + Regular) |
| 3 | ab9218a | geometry first for template slots on OCR pages (GEOMETRY_SLOT_FILL) |
| 4 | f785d05 | cell-by-cell check of 9 files; numbers shown as printed |
| 5 | (this file) | final runs |

## Stage 1 - As Printed: no ###, print setup, contrast (DONE)
- Cause: As Printed column widths are the page's grid distances scaled to ~120
  characters; a number's formatted text could need more than the columns it spans.
- Fix: backend/app/services/excel_fit.py, run by both writers: needed width per number /
  date cell (format, separators, currency, brackets, size, bold, padding); the NARROWEST
  spanned columns widened only. Text cut by a full neighbour (by alignment, either side):
  shrink to fit (<= 2x), wrap when its words fit, widen when one token. Landscape when
  wide; 1 page wide; pages tall stated (LibreOffice reads "0" as one page). WCAG 4.5
  contrast on fills. As Printed: a figure printed without separators shown without them
  (identifiers); words a drawn vertical rule separates never one cell.
- LibreOffice (all 140, both layouts): ### As Printed 1,625 in 50 documents -> 0;
  Regular 7 in 7 -> 0; computed rule 0; cut text 0; low contrast 0; open errors 0.
- Looked at (LibreOffice PDF -> PNG next to the PDF page): UNM, vendor list p1, Carson p1,
  neobank, bank_us. Differences left are in the report.

## Stage 2 - boxed tax forms in Regular (DONE)
- Cause (evidence): typed-in values in colour dropped as "markup"; box reader off for flat
  forms and splitting by font size in edge-nearest boxes (missed 5a-5l). Labels glued to
  the next box's value line by line.
- Fix: backend/engine/boxed_form.py (PageModel boxes, fill-in print style, strict page
  test); a figure wrapped inside its box joined.
- Position check heldout 90.3 -> 97.3 (garcia 0 -> 70.4, mcguire 0 -> 75.0); dev 99.3
  unchanged. Snapshot: 5 of 140 documents change, all tax forms, hand-checked.

## Stage 3 - geometry first on OCR pages (DONE, stub only)
- GEOMETRY_SLOT_FILL off | scans | all, default scans. Scan class: no document worse;
  Salt Lake 0 -> 2 of 7 owner-named slots; Carson scan rows 145 -> 162. Templates: scans
  changes only Salt Lake (25 -> 26 filled) and Utah (29 -> 31); all changes 6 digital
  documents, including prose read as values on an explainer page - not made default.
- Real-model accuracy NOT measured.

## Stage 4 - every cell of 9 files (DONE)
- docs/RUN_T7B_CELLCHECK.md, one line per difference with its reason.
- Fixed by class: money printed without decimals shown with .00; explicit plus dropped;
  unbalanced bracket typed as a number.

## Stage 5 - final runs (after f785d05)
- Suite in batches (local_docs/t7b/suite_final.txt): acceptance 79, contract 3, http 1020, top-level 1668+643+430+281+596+345+562+264+340 passed; 0 failed (19 xfailed, 1 skipped, 1 deselected as before).
- Frontend 104/104, type-check clean.
- Position check dev 99.3 / heldout 97.3. Snapshot 5 of 140 changed (tax forms).
- As Printed checks a-d: 139/140 pass; garcia FAILS check b (6 order pairs, one box cell).
- LibreOffice 140 x 2: 0 ###, 0 open errors.
- Template harness replay 98.7 %, defect 0.0 %, 0 cache misses.
