# RUN T7b progress

Prompt: docs/RUN_T7B_PROMPT.md (632553e). Branch fix/review-fixes. No push, no merge, no
deploy, no model calls, no environment file read. Templated runs use the dev STUB
provider only. Measurements in local_docs/t7b/.

## Stage 1 - As Printed: no ###, print setup, contrast (IN PROGRESS)
- Cause: As Printed column widths come from the page's grid line distances scaled to
  ~120 characters; a number's formatted text (separators, currency, decimals, brackets)
  can need more than the columns it spans. Regular sizes columns from content (8-60).
- Fix: backend/app/services/excel_fit.py (needed width, widen the narrowest spanned
  columns only; print setup; WCAG contrast). Called by both writers.
- Check: tools/lo_check.py (computed rule + LibreOffice PDF text search for ###).

## Stage 2 - boxed tax forms in Regular (IN PROGRESS)
- Cause (evidence): on flattened tax forms (1) values typed in a colour were dropped as
  "markup" (garcia: FAST EATS, MARTA GARCIA, 63-400XXXX ... excluded); (2) the existing box
  reader was off for flat forms (STRUCTURE_READ_FLAT_FORMS) and split label/value by font
  size inside edge-nearest boxes, missing boxes such as 5a-5l; so a box's label was glued
  to the next box's value line by line (headings 0%).
- Fix: backend/engine/boxed_form.py - PageModel boxes; fill-in print style; strict page
  test (>= 4 label+value boxes, short values, labels no larger than values, boxes tile
  the page); figure wrapped inside a box joined.

## Stage 3 - geometry first on OCR pages (IN PROGRESS)
- backend/engine/geometry_slots.py + slot_extractor.merge_geometry; setting
  GEOMETRY_SLOT_FILL off | scans | all (default scans).
