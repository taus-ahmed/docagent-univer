# Scans and digital documents share ONE layout stage

(RUN T22 step 1; the rule text of docs/SCAN_PARITY_AUDIT.md §6c.)

> **Scans and digital documents share ONE layout stage.** Reading is the only scan-specific part: OCR, deskew, confidence, the reading ladder. Once a page's words, lines, rules and pictures are known, the same code builds rows, columns, headings, merges and filters for both. A layout rule may not test `origin == "ocr"`, `page["ocr"]` or `style_unknown`; if a scan lacks an input the rule needs, the READER must provide it (size in em, rules and strokes from pixels, picture areas). Every layout change is checked on both members of the twin pairs (`tests/test_twin_parity.py`); structure differences between twins are faults, reading differences are listed.

## How it is enforced

| check | what it does | ratchet |
|---|---|---|
| `tests/test_layout_ocr_lint.py` | counts the places a layout module asks where a page came from (`origin == "ocr"`, `page.get("ocr")` / `page["ocr"]`, `style_unknown`), per function, outside the reading modules | `tests/fixtures/layout_ocr_ratchet.json` (34 sites at the start of T22); only goes down |
| `tests/test_twin_parity.py` | lays out both members of every twin pair (`docs/twins.json`) from their FROZEN READINGS (`tests/fixtures/twins/`), Organized and As Printed, and compares the workbooks cell by cell | `tests/fixtures/twins/ratchet.json` (structure differences per pair and download); only goes down |
| `tools/fidelity_check.py --set twins` | checker invariant **I29 TWIN**: the same comparison, structure differences by class (moved / other column / split / joined / type-format / extra / missing) and reading differences listed with both readings | - |

Allowed places for an origin test: the reading modules (`ocr_source`, `ocr_rapid`, `scan_noise`, `two_readers`, `third_reader`, `scan_lines`, `scan_worker`, `ink_weight`, `picture_text`), perception's OCR functions (`read_document`, `ocr_words`, `_read_by_ocr`, `ocr_pages`, `_read_header_graphic`, `_wrong_layer`, `_bold_from_ink`), review marking of the reading (`excel_organized._second_reading`, `mark_review_cells`, `scan_rules`), the slot path's confidence floors (`extractor`, `slot_extractor`) and the checker (`fidelity_invariants`).

## Frozen readings

A frozen reading (`tests/harness/twin_frozen.py`) is what the reading stage handed the layout stage for one document, captured at four seams: `perception.read_document`, `perception.ocr_words` (words and the record, including `scan_lines`' ruled lines), `picture_text.read` and `two_readers.reconcile_perception`. Everything after them - `ocr_pages`' line builder and the whole layout - runs live, so the test needs no OCR, rendering, source file or model call.

- A **layout** change never re-freezes. If the twin test moves, the layout moved.
- A **reading** change (`ocr_words`, `scan_lines`, the readers) re-freezes with `tools/t22_scan_parity.py freeze --force`, and the commit says so and gives the before/after twin totals.
- The readings are test data; the engine never reads `docs/twins.json` or the fixtures.
