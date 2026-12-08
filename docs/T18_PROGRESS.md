# RUN T18 progress

Branch `t18/import-and-safe-speed`, from cf1ec8e (8f4b32a is an ancestor). Read docs/RUN_T18_PROMPT.md. Scratch: E:\t18. The guard refuses deletes outside the project folder.

## PHASE 0 - pre-flight and golden snapshot: DONE
- Gemini key works and has credit (one tiny call). Spent so far: **USD 0.84 of 3.00** (the step's limit was 1.00). All calls answered by gemini-3.5-flash-lite. New ledger: docs/t18_gemini_ledger.csv (tools/t18_ledger.py; soft stop 2.40).
- Suite at cf1ec8e: 391 files, 7,024 passed, 0 failed, 64 skipped, 19 xfailed. No flaky test seen (one run).
- git status at the start: changed but not ours to commit: docs/t17_gemini_ledger.csv (the owner's t17live run), tests/reports/latest*.
- GOLDEN: docs/t18_golden (not committed; manifest.json with a hash of each workbook is). 113 documents (78 of v2, 35 probes) x 4 downloads = 452 workbooks, 94,779 cells. A probe has no template of its own: the one the program proposes is used.
- tools/golden_diff.py: against itself 0 differences; a planted value, fill, comment, number format and sheet are all found. **A second full run from the cache: 0 differences, 0 cache misses**, so the engine repeats itself and rule A can be tested.
  - Make a set to compare (about 20 minutes, 2 processes at once; do not run it beside the suite, OCR has time limits):
    `backend\.venv\Scripts\python.exe tools\t18_golden.py --out E:\t18\NEW --part 0/2` and the same with `1/2`; then `backend\.venv\Scripts\python.exe tools\golden_diff.py docs\t18_golden E:\t18\NEW`
  - Use a NEW folder each time: workbooks that exist are kept. Default mode is replay (no live call); a changed prompt shows as a cache miss.
- SEALED SET v3: local_docs/blindset_v3, 36 documents (24 digital, 12 scans), 41 pages, new random seed, new layouts (tools/blindset/v3). Hashes: docs/t18_v3_hashes.json (sha256 6f8f9ce1...). NOT opened, not run. Do not open before phase 6. (The generator was tested on a throw-away set, E:\t18\v3try, same layouts: do not run the engine on that either.)
- Owner findings: 17 seen, 0 handled (phases 1, 1B, 4).
- Left: phases 1 to 6. **Next: PHASE 1.**

## PHASE 1 - template import = structure only: DONE
Failure classes, seen first on invented files: (a) values kept as typed words and copied into every document; (b) label/value rows taken for tables; (c) a table's records kept as fixed rows; (d) a record on two rows not seen; (e) a warning about a table that was never there, in jargon; (f) "client_id is required" for a super-admin.

What changed
- `backend/app/services/template_structure.py` (new): says what each cell of a FILLED sheet is (label, heading, formula, value). `is_filled` decides for the whole workbook; a file without data goes the old way.
- Additive grid keys: `fill` (cell -> its label), `structureOnly`; a table may hold `recordRows`, `headRows`, `heads` (a record of 2 to 4 rows). The shape, prompt, writer and formats know them. Old grids have none of them.
- Banner, Show them, Keep as typed per cell, Undo, and the switch (`NewTemplate.tsx`; `keep` on POST /api/templates/import). The emptied words are for the preview only and are never saved.
- A sample document: a figure, date or reference offered as a label, or a business name offered as a table's name, is left out (`words_only`). Column headings are not touched.
- The editor shows 1254 as 1,254.00 when the cell has that format. Every template warning is in plain words (a test forbids the old words). A super-admin chooses the client in the page.

Numbers (`backend\.venv\Scripts\python.exe tools	18_import.py --split all`; 54 native v2 documents, each with a download of each kind)

| imported file | labels kept | values kept as typed | tables right / wrong / missing | pairs as tables |
|---|---|---|---|---|
| template round trip (the gate) | 494 of 495, 99.8% | 0 of 2,944 | 43 / 1 / 0 | 0 |
| Download Excel, no template | 378 of 395, 95.7% | 3 | 36 / 4 / 2 | 0 |
| Organized | 366 of 386, 94.8% | 11 | 37 / 1 / 2 | 0 |
| As Printed | 385 of 390, 98.7% | 5 | 40 / 1 / 0 | 0 |

- **These are tuned numbers.** The rules were written against the first half of v2. The second half, seen for the first time, gave 95.2% of labels, 2 values kept, 1 pair as a table and 5 tables missing on the round trip; its faults were then fixed too. Expect something nearer the first-look numbers on new files. v3 was not opened.
- Two P&L tables count apart ("statement lines kept as labels"): the line names stay and the years are filled in. One stacked table of a single record is read as labels.
- The wrong table (VS4-2): two tables side by side that the template held as one. The lost label (VR2): "PAYER'S name".
- Values still kept as typed, all outside the gate: a street address with one digit (VS1-0); a person's or firm's name with nothing beside it to call it a value (VS1-5, VS5-1, VS5-5, VR2); VS4-0 Organized, whose own layout is scrambled (6); "Accounts subtotal" (VS6-1), which reads as a label. Labels lost are mostly box names on forms that the download holds as rows of a table (VS1-1, VS1-5) and empty boxes (VR1).
- Records of two rows: found in the owner's own file and in the invented one, imported and written back. The round-trip set holds none.

Checks
- Golden: 452 workbooks, 94,779 cells, **0 differences**, 0 cache misses. No live call; spent still USD 0.84.
- Suite: 7,063 passed, 4 failed, 64 skipped, 19 xfailed. The 4 asserted the old wording; they were changed and pass (not a second full run): test_upload_tenancy `test_a_super_admin_with_no_client_id_is_asked_for_one`, test_run_d_template_check `test_an_empty_merged_box_no_label_points_at` and `test_a_merge_over_several_table_rows_still_warns`, test_save_gate `test_the_message_says_what_to_do_about_it`. test_upload_missing_client_id was changed for the same reason before the run.
- Frontend: type-check clean, unit 120 of 120, template e2e on a fresh server 15 of 15 (two are new). Run e2e: start `scripts\e2e\stack.py --workdir E:	18\stackN` (a NEW folder), Playwright is in E:	18\pw (1.57.0), then `sh frontend/e2e/run.sh template` with E2E_PW, E2E_CREDS, E2E_PY.
- Gate: passed.
- Owner findings: 17 seen, 6 handled (the first 5 and the editor's number format). Left: 11.
- Commit: "run-t18 P1".
- Left: phases 1B to 6. **Next: PHASE 1B.**
