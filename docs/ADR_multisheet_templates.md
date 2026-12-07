# ADR: multi-sheet templates (RUN T7, Stage 6) - design, loading and analysis done; extraction and export not yet

Update (run T16): saving, extraction and export of several sheets are now built. The engine reads every sheet at once (`template_sheets.flatten`: sheet i starts at row i x 1000); the writer gives each its own tab (`app/services/excel_template.py`); the editor shows a tab per sheet.

Status before T16: design decided; backend loading, shape and analysis per sheet implemented;
extraction per sheet and the one-tab-per-sheet export NOT implemented (see "What is
left"). The template editor UI is not touched (T8).

## Data model

`ColumnTemplate.description` keeps holding the grid JSON. A multi-sheet template's
grid is

```json
{"sheets": [
  {"name": "Summary", "cells": {"0,0": {"value": "Invoice No"}}, "colWidths": [],
   "merges": {}, "repeatRows": [], "regions": [], "rules": []},
  {"name": "Lines", "cells": {...}, ...}
]}
```

Each sheet is exactly today's `SheetSaveData`, so every per-sheet reader is the
existing code. Rules:

- **Old templates are never rewritten.** A grid with top-level `cells` loads as ONE
  sheet named `Sheet1` (`engine/template_sheets.sheets_of`). Nothing migrates; nothing
  in the database changes.
- Sheet names: trimmed, at most 31 characters (Excel's limit), unique (`Data`,
  `Data 2`), at most 20 sheets; an entry without `cells` is ignored (and is a problem the
  analysis can report).
- `regions` and `rules` are per sheet (coordinates are the sheet's own). Declared-region
  shifting rules (CLAUDE.md) apply per sheet.
- `columns_json` (the simple CRUD list) is derived from the FIRST sheet, as today.
- Shape is still never stored (CLAUDE.md): `template_sheets.shapes(grid)` computes
  `[(name, compute_shape(sheet))]` every time.

## What is implemented (RUN T7)

| piece | where |
|---|---|
| loading (old = one sheet; multi = each sheet, names unique) | `engine/template_sheets.py` `sheets_of`, `first_sheet`, `is_multi` |
| shape per sheet | `template_sheets.shapes` |
| analysis per sheet (roles, regions, problems) | `engine/template_analysis.analyze` → `{"sheets": [...]}`; `POST /api/templates/analyze` |
| a reader that only uses the first sheet says so | `template_sheets.other_sheets_note` |
| tests | `tests/test_t7_template_analysis.py`, `tests/http/test_t7_template_analyze_route.py` |

## What is left (exactly)

1. **Save/validate**: `POST/PUT /api/templates` and `POST /api/templates/shape` accept
   only a top-level `cells` grid today. They must accept `sheets`, run the coverage gate
   per sheet (`coverage.blocking` of ANY sheet blocks the save), and answer per sheet.
2. **Extraction**: `app/services/template_parsing._parse_template` /
   `extract._compute_shape_for_grid` must, for a multi-sheet grid, run
   `run_slot_extraction` once per sheet against the same document (one model call per
   sheet, or one call with all sheets' slots and the answer split by sheet - the second
   is cheaper and should be measured first). Result contract: `extracted_data` gains
   `sheets: {name: {extracted_fields, <band>_rows, slot_map}}`; the top-level keys keep
   the first sheet's values so every legacy reader is unchanged.
3. **Export**: `excel_slot._write_slot_excel` writes one worksheet per template sheet
   (same writer per sheet, the sheet's own style/widths), the Legend once.
4. **Review / edits**: cell edits address `(sheet, ref)`; `PATCH .../results/{doc}`
   gains an optional `sheet` field defaulting to the first sheet.
5. **Editor (T8)**: tabs; saves `sheets`.

Until 1-3 are done a multi-sheet grid is not saved: create and update answer 422
("Templates with several sheets can be checked but not saved yet") -
`templates._refuse_multisheet`, tested in `tests/http/test_t7_template_analyze_route.py`.
Without that refusal the grid would be stored as prose and silently lose its sheets.
