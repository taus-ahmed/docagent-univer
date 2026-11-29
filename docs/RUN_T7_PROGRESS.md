# RUN T7 progress

Prompt: docs/RUN_T7_PROMPT.md (e6634ba). Branch fix/review-fixes. No push, no merge, no
deploy, no model calls, no environment file read. All measurements below are offline:
real PDFs and the local corpus; templated runs use the dev STUB provider or nothing.

## Commits
| stage | commit | what |
|---|---|---|
| 0 | e6634ba, 8786a36, 451fe76 | prompt; owner's T6 files tracked; base clean (OCR pin, re-keys, report) |
| 1 | ba79a38 | PageModel boxes (perception v6), scan line finder, ADR |
| 2 | 6aaf531 | LayoutDoc, grid solver, As Printed structure, fidelity checks |
| 3 | b3b325d | As Printed download, route, Regular / As Printed choice in the UI |
| 4 | 181c11a | Regular rules (one-row label/value, R5, footnotes, page counters, foot headings, R10) |
| 5 (partly) | 0a15ca4 | OCR block reading (perception v7), scan cells, geometry slot reader, 401 reasons |
| 6 | 174313d | POST /api/templates/analyze; multi-sheet design + loading (save refused until built) |
| 7 | 9029e29, 612d6c3, + final | As Printed wrapped cells / identifier labels; invented examples in comments; final numbers |

## Stage 0 - base clean (DONE)
- The five-amount acceptance test broke at 237608e (T6 D): the grayscale OCR choice now
  reads the `$888` page 23 of long_digital prints (red FEE PAID box). Pin {23: 0} -> {23: 1}
  (a TEST change); the rule it guards (0 extra calls) holds. T6's note "grayscale ruled
  out" was wrong.
- Re-keys: flowparse_bank_us (period as a range; Routing line as kv pairs; Account number
  as kv), flowparse_neobank (two rows per record, 2 columns; SAMPLE line kept), mammoth_2pg
  (range), long_digital_25pg (range), unm_paystub (`1 University of New Mexico` one item),
  utah_paystub_2 (`UtahTax` -> `Utah Tax`: the text layer has no space, the page prints two
  runs in two colours with a visible gap - OWNER TO CONFIRM).
- Position check: dev 99.1/99.0 -> 99.3/99.3, heldout 77.9/82.5 -> 88.9/88.0 (re-keys only).
- Template replay: 98.7 %, defect 0.0 %, 0 cache misses (tests/reports/latest.*).
- Suite (batches): all green except the batch run after Stage 4 edits were on disk
  (3 tests that encode the T5/T6 rules the owner reversed; changed in 181c11a).

## Stage 1 - PageModel and technology (DONE)
- perception v6 `boxes` (filled cells with colour; ruled cells from edges via pdfplumber's
  lattice functions); UNM tests pass (9 columns at the drawn edges; Leave Type 58-305,
  Balance 305-506). 140 docs: 299 pages, 72,521 words, 9,138 boxes (3,893 filled, 5,245 ruled).
- ADR (docs/ADR_layout_technology.md): geometry + boxes; Pillow line finding for scans;
  NO new dependency. Keyed heading lines in their own cells: lattice 8/21, stream 2/21,
  boxes 8/21; geometry right-heading 99.3 % dev. Licences not re-checked online.

## Stage 2 - LayoutDoc and grid solver (DONE)
- Regular writer reads the LayoutDoc: 140/140 documents render identically (old vs new writer).
- grid_solver + as_printed; tests incl. the owner's 3x2-then-4 case and 7/3/5 columns.
- Grid sizes: median 12 columns, max 61 (fidelity_brokerage - the only one over 60; no
  fallback built).

## Stage 3 - As Printed + download choice (DONE; LibreOffice checks NOT done)
- `?layout=as_printed` (and `regular` = organized); Layout check sheet; review marks.
- Fidelity checks a-c and d (openpyxl) pass on all 140 documents. LibreOffice is NOT
  installed (winget install did not complete): conversion without a repair message and the
  LibreOffice renders were NOT done; looked at with tools/xlsx_png.py (a Pillow drawing of
  the cells) next to the PDF page images instead.
- Frontend: one dropdown (Regular / As Printed) in the Organized download card; tests
  104/104, type-check clean; `npm run lint` cannot run (no ESLint config in the project).

## Stage 4 - Regular fixes (DONE)
- carson 100/100 (was 98.2/96.8), bank_us 100/100, neobank 100/100, vendor list missing 2 -> 0,
  utah 100/100. Position check: dev 99.3/99.3, heldout 88.9/88.0 -> 90.3/90.3.
- Snapshot 140 docs vs base: 27 changed; checked by class (cheques, demand drafts, POs,
  statements, invoices, financials); one wrong fire per rule found and fixed (R5 codes,
  `* ... *` notices, `*** ... ***`, `Customers` over `Other Operations`).
- NOT done: the boxed tax-form class (1099, W-2: position check 0 %) - a box-form rule.

## Stage 5 - scans and templated path (PARTLY DONE)
- Done: OCR also reads a page as one block (psm 6), more confident reading kept; OCR lines
  holding overlapping words split; scan ruled lines -> PageModel edges/cells; geometry_fill
  (fields, matrix cells, tables by section title) with 13 synthetic tests; 401 reasons.
- NOT done: wiring geometry_fill INTO the slot extractor (model only confirms). The T6
  stand-in answer for job 186 was never saved, so the acceptance is reported from geometry
  alone (local_docs/t7/j186_geometry.txt).
- Stub run of the 20 2.0 templates: local_docs/t7/templates_stub_run.txt (not accuracy).

## Stage 6 - template intelligence (DONE; multi-sheet extraction/export NOT done)
- POST /api/templates/analyze; tests on all 20 templates + edge cases.
- Multi-sheet: design ADR, loading, shape + analysis per sheet; save refused (422) until
  extraction and export per sheet exist (listed in the ADR).

## Stage 7 - final verification
See the final report in the conversation; numbers in local_docs/t7/ (suite_final.txt,
pos_final.json, snap_final.json / diff_base_final.txt, ap_check_final.json).

## Final runs (after the last code change, 612d6c3)
- Backend suite in batches: acceptance 79 passed; contract 3; http 1020; top-level 1-30
  1668 (+1 xfailed); 31-60 643 (re-run after the comment fix; the first run had 1 failure,
  test_engine_generality, fixed in 612d6c3); 61-90 430; 91-120 281; 121-150 596; 151-180 345;
  181-210 562; 211-240 282; 241-250 293 (+16 xfailed). 0 failing.
- Frontend: 104/104 tests, type-check clean, lint not runnable (no ESLint config).
- Position check: dev 99.3/99.3, heldout 90.3/90.3.
- Layout snapshot: 26 of 140 documents differ from the pre-T7 base (all reviewed by class).
- As Printed checks a-d: 140/140 pass; Salt Lake with OCR passes too.
- Template replay: 98.7 %, defect 0.0 %, 0 cache misses.
