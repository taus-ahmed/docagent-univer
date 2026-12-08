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

## PHASE 1B - template path accuracy: DONE
The audit, with a verdict for every cell: docs/t18_template_audit.md. Most of the bad numbers were the scorer's; three faults were ours.
- Scorer (tools/blindset/score.py), three faults fixed: only the first record of a file was read; two tables with the same headings were compared with one; a note about the whole document counted as a flag on every value. This is a correction of the count, not an improvement.
- Ours, fixed: (1) a list that goes on over the page was taken for a new document, or doubted on every value (`doc_boundaries._running_head`); (2) two tables with the same headings took each other's rows when a page was asked again; (3) **rows lost without a word**: none in these answers, but with 12 of 28 rows cut out of a stored answer the document still finished READY. New `engine/row_coverage.py` asks again, names and counts them. Also: "Dear X" no longer answers a label like Guarantor without a flag; "Payment due 11/08/2026" is a day, not a broken sum.

| with a template | right | wrong, no flag | missing, no flag | right but flagged |
|---|---|---|---|---|
| dev, as t17live reported | 90.5% | 1 | 280 | 413 |
| dev, same answers counted correctly | 2,962 of 2,962 | 1 | 0 | 4 |
| dev, now | 2,962 of 2,962 | 0 | 0 | 2 |
| sealed (burned), counted correctly | 99.2% | 73 | 3 | 47 |
| sealed (burned), now | 99.2% | 0 | 3 | 46 |

- Dev was tuned on: not proof for new files. S6 doubt notes: 1,222 values before, 0 now.
- Left for phase 4 (scans): the 3 missing with no flag (VX1 B7 and B8, VX17), the 46 false flags (VX1, VX5, VX13), and **Organized and As Printed on the sealed scans hold 23 wrong cells with no flag when the model's answer is attached, as in the golden set** (T17 reported 4; it laid them out from no answer). Find out why first.
- One false alarm on the Legend of a real brokerage statement (a heading taken for a lost row). No cell is coloured.
- Seconds per page (live, sealed): with a template, scan 19.0 (OCR 4.1, model 3.9, second reading and checks 9.8), digital 5.5 (model 4.5). Without: scan 14.9, digital 8.1.
- Golden: 36 of 452 workbooks differ; every one is explained in the audit. **NEW BASELINE for the next phases: E:\t18\g_1h** (hashes: docs/t18_golden/manifest_p1b.json). Phase 3 must give 0 differences against the latest baseline, not against phase 0.
- To score a golden folder: `E:\t18\mktag.py <folder> <tag>` (run from the project), then `tools\blindset\score.py --tag <tag> --set blindset_v2`.
- Ten gold documents, replay: no cache miss, both modes. Not scored against November here (phase 5).
- Suite: 394 files, 7,085 passed, 0 failed, 64 skipped, 19 xfailed (the suite tool prints 7,070: it cannot read test_external_tools' log; that file passes alone, 15). No frontend change.
- Spent: USD 0.93 of 3.00 (0.09 here).
- Gate: passed. Owner findings: 17 seen, 6 handled; none belongs to this phase. Left: 11.
- Commit: "run-t18 P1B".
- Left: phases 2 to 6. **Next: PHASE 2.**

## PHASE 2 - template editor, small fixes: DONE
Failure classes: (a) an imported file's TAB NAME, and a "formula" that only holds its figures or names (`="Acme LLC"`, `=1254+100`), were kept and written into every later download; phase 1 measured cells only. (b) The save message was a toast on the NEXT page, far from the cell, and it called a label unfilled when its cell is under it. (c) The legend listed colours the sheet does not have and called a table of columns "a new row"; the preview left such a table empty; a card could offer something that would not be filled in.

What changed
- Import (`template_structure.py`: `figures_not_formulas`, `old_words`, `tab_names`): such formulas become cells to fill in, a tab or table named after the document gets a plain name (formulas follow it), a title that repeats an emptied name is emptied. `structureOnly` is stored with the template. A tab of a FILLED file keeps its name only if it is made of ordinary words (Summary, Bank, 2025); any other becomes Sheet1; "Keep my cell contents as typed" keeps it.
- Save message: the server names the cell (`cell_notes`; `notes` on POST /api/templates/shape). After a save that leaves something to check the editor STAYS OPEN, with one sentence beside the cell, "Show the next one" and "It is fine as it is". With nothing to check it goes to the list as before. A title is no longer reported.
- Cards only for tables that would be filled in; the legend lists what this sheet has.

Numbers
- The gate test (tests/http/test_t18_old_values.py: import, save, run another document, three downloads): **0 old values** in cells, comments, tab names, headers, properties, and 0 in the prompt. It fails on the phase 1 code.
- Wider check, tools/t18_old_values.py, 54 filled v2 files of each kind, run on another document: template download 0 old values (the tool prints 1 for each kind in a comment: a false hit, "Payment", on a word of the new document); the others 18 cells, the typed words phase 1 already listed (a street, names with no label beside them, VS4-0, "Accounts subtotal"). One more rule was tried on these; it changed nothing and was taken out. v2 was tuned on.
- Phase 1's import table: unchanged.
- After the suite and the golden run one import rule was made stricter (tab names); the 82 import tests were run again and pass, nothing else reads it.
- Golden: 452 workbooks against E:\t18\g_1h, **0 differences**. The baseline stays E:\t18\g_1h.
- Suite: 395 files, 7,094 passed, 0 failed, 64 skipped, 19 xfailed (the tool prints 7,079, as in phase 1B; test_external_tools, 15, was run alone and passes). Frontend: type-check clean, unit 123 of 123, template e2e on a fresh server 16 of 16 (one is new).
- No live call. Spent: USD 0.93 of 3.00.
- Gate: passed. Owner findings: 17 seen, 6 handled; none of the 11 left belongs to this phase (phase 4: scans; the routing number).
- Commit: "run-t18 P2" (e53bdaa).
- Left: phases 3 to 6. **Next: PHASE 3.** Start by measuring with the current code.

## PHASE 3 - safe speed and memory: DONE
What the old code did: every job read its scan at once inside the server. Ten at once fought over two CPUs, and probably pushed each other's pages out of the OCR cache (48 pages), so that pages were read twice; in 1 GB the server was killed.

What changed
- `engine/scan_worker.py` (new): drawing, OCR and the second reading run in a process of their own, one page at a time, the oldest job first. If it runs out of memory the PAGE is read again once in a new process, then that file fails in plain words; the server and the other files go on. (The page is retried, not the whole job: no model call is paid twice.) How many: `OCR_WORKERS`, else from the container's memory (1 below 4 GB). Limit for each: `SCAN_MEMORY_LIMIT_MB`. Off: `SCAN_PROCESS=false`. Only where RapidOCR reads (the default).
- Page pictures are kept in temporary files, deleted with the document; the pictures sent to the model are drawn one page at a time.
- The job list and the job page say "Waiting (2 ahead of you), about 4 minutes left", "Reading page 3 of 10". The time is an estimate.
- Rate limits: 8 tries instead of 5 (about 2 minutes). New: HTTP 500, 502, 503, 504 are asked again after 10, 20 and 40 s. The job says "Waiting for the reader, retrying". Nothing sent to the model changed.

Numbers (tools/t18_load.py: the real image in Docker, 2 CPUs, stub model, invented 10-page scans, one job each, uploaded together; the job reads each page for all downloads)

| test | before: time, peak memory | now: time, peak memory |
|---|---|---|
| 1 scan, 2 GB | 119 s, 620 MB | 119 s, 680 MB |
| 2 scans, 2 GB | 211 s, 785 MB | 242 s, 694 MB |
| 10 scans, 2 GB: all done | 2,250 s, 1,834 MB | 1,105 s, 778 MB |
| 10 scans, 2 GB: first job done | 1,619 s | 272 s |
| 10 scans, 1 GB | **server killed after 27 s, all 10 lost** | 1,112 s, 776 MB, none failed |

- So: ten scans fit in 1 GB and in 2 GB. Two at once are 15% slower than before. The model's own time is not in these numbers. Each was run once; larger pages and long digital files were not load-tested. 2 GB is still the advice.
- Memory limit forced to 300 MB in Docker: both jobs failed with the plain reason, the server stayed up.
- RULE A: golden, 452 workbooks, 90,449 cells against E:\t18\g_1h: **0 differences** (the reading process was on: checked). The baseline stays E:\t18\g_1h. Run on Windows, not in the Linux image.
- Suite: 397 files, 7,107 passed, 0 failed, 64 skipped, 19 xfailed (the tool prints 7,092; test_external_tools, 15, was run alone and passes). Frontend: type-check clean, unit 123 of 123, template e2e on a fresh server 16 of 16.
- No live call. Spent: USD 0.93 of 3.00.
- Not covered: a deploy (it still ends running jobs), several servers (T19).
- Gate: passed. Owner findings: 17 seen, 6 handled; none of the 11 left belongs to this phase.
- Commit: "run-t18 P3" (6989a09).
- Left: phases 4 to 6. **Next: PHASE 4.** Start by finding out why Organized and As Printed hold 23 wrong cells with no flag on the sealed v2 scans when the model's answer is attached (phase 1B).

## PHASE 4 - scans: DONE
Findings, causes and every golden difference: docs/t18_scan_findings.md.

What changed
- The job's own extraction is a third reading of every scanned page in Organized and As Printed, with no extra model call (`engine/third_reader.py`). Two of three readings decide and the comment says so; all three differ: coloured, with all readings.
- Numbers that prove themselves (`engine/self_check.py`): routing, IBAN and card check digits, dates, balances, sums.
- Hard rules on scans: no date in a column of amounts, no two figures in one number, no money as text without colour.
- Fewer false colours (tables side by side, labels misread by a letter, pen ticks); a bare TOTAL does not replace "Total Taxes Current"; the Legend counts what its sheet shows.
- New v2 dev scans: VP0 (a bad pay slip scan like the owner's) and VP1 (a statement with routing, IBAN and card numbers), made by tools/blindset/v2/pay_scan.py.

Numbers (wrong without colour / garbage / correct but coloured)

| set | As Printed before | now | Organized before | now |
|---|---|---|---|---|
| 12 v2 dev scans | 97.6%; 2 / 9 / 9 | 98.7%; 1 / 5 / **4** | 97.7%; 2 / 9 / 9 | 98.9%; 1 / 5 / **4** |
| VP0 | 81.0%; 4 / 19 / 40 | 89.9%; 2 / 11 / 5 | 81.0%; 4 / 18 / 37 | 89.9%; 2 / 10 / 5 |
| 12 v2 sealed scans (burned) | 86.5%; 23 / 57 / 30 | 95.2%; 4 / 20 / **37** | 86.6%; 23 / 55 / 30 | 94.5%; 4 / 19 / **37** |

- On the sealed scans MORE correct cells are coloured (30 to 37), 18 of them on a page stamped as a copy.
- VP0 was made in this phase and tuned on; VP1 now: 64 of 64, no false colour (not measured before).
- Download Excel, correct but coloured: VP0 with a template 31 to 5, without 43 to 8; 12 dev scans without a template 48 to 46 (nearly all are labels the page really does not print).
- The wrong cells without colour that are left are words (both OCR engines misread them alike). None is a figure.
- All numbers are with the model's answer attached, as in the product. T17's way (without it: 62 false colours) was not measured again.

Golden: Download Excel VALUES unchanged in 226 workbooks but for the owner's pay slip: 1 label (asked for), and 6 cells in its proposed template, which has that new label and was asked anew; the new figures tie. 0 cache misses. **NEW BASELINE: E:\t18\g_4c** (hashes: docs/t18_golden/manifest_p4.json, 460 workbooks).
- Suite: 398 files, 7,131 passed, 0 failed, 64 skipped, 19 xfailed. In the full run one test failed, test_t6_stage_c::test_a_counted_value_no_cell_shows_is_named: it asked for the Legend list the owner wanted gone. It was rewritten; its file and the new tests were run again, not the whole suite. (test_external_tools, 15, was run alone.) No frontend change.
- Spent: USD 1.02 of 3.00 (0.08 here).
- Gate: passed. Owner findings: 17 seen, 17 handled. On the owner's own scan some misread words remain, coloured.
- E:\t18\wt is a git worktree used for old-code measurements. Its local_docs is a LINK to the project's: never delete it recursively.
- Commit: "run-t18 P4" (7e3850f).
- Left: phases 5 and 6. **Next: PHASE 5.** Layouts of VX13 (table in two pieces) and VX0 (three figures missing in Organized) belong to its point 3.

## PHASE 5 - the no-template path: DONE
What changed
- A table whose next page repeats the whole top of the page before (letterhead, title, headings) is the same table going on.
- A printed label is only the words beside its value, never the neighbouring column's. A bare "Date" or "No" does not replace a fuller name. Two tables with a bare "Total" each keep both figures.
- Sum checks: averages are not summed, and a page that prints no total is no longer reported as "prints a total of ."
- Organized: blocks side by side with uneven lines, labels beside ruled tables, ruled tables kept in one piece, worded headings ("Note") beside years set over their own figures.
- No setting, migration or frontend change.

1. Statements (live, three runs each)

| document | before | now |
|---|---|---|
| bank statement, 2 pages, 48 rows (the one that lost 37) | 48 of 48 in 1 run (phase 0) | 48 of 48 in 3 of 3 |
| merchant statement, 5 pages, 56 batch rows | 33 in 3 of 3 (23 lost, flagged) | 56 in 3 of 3 (in one, the Total line came as a 57th row) |
| small statement, 12 rows | not run before | 12 in 3 of 3 |

- The two T17 fixes: the model did not describe the table twice in any of these runs, so that fix is proved by its test only, not live.
- NOT FIXED: on fidelity_brokerage (a collage page with text over text) several totals are missing with no flag found.

2. Ten labelled documents without a template: 95.4% to **97.5%** (376 to 384 correct of 394; renamed 13 to 6, missed 2 to 1). With a template 98.7%, unchanged. 0 invented.
- Ours, fixed: from Run T (26 Nov) a label took the next column's words; a bare name replaced a fuller one; one of two "Total"s was lost.
- Not ours: three documents were recorded again with a newer model on 2 Dec. The pay slip was asked once more here (its request changed).
- Not restored to 98.2%. Left: 6 renamed (5 the page's own word against the label file's, 1 company name split in two), 3 near, 1 missed.

3. Layouts in Organized: the pay slip with labels beside two tables (VS4-0), its scan (VX0), the P&L (VS3-1), the order in two pieces (VX13): all right by eye.
- Blind set v2, Organized: dev 99.4% to 99.6%, sealed (burned) 98.7% to 99.0%; scans 98.0% to 98.4% and 94.5% to 96.0%. No line of the score is worse.

Golden against E:\t18\g_4c: 460 workbooks, 88,876 cells, 3,606 differences in 31 workbooks, 0 cache misses. All of them:
- fiserv (4): 23 rows back, so everything below moves; fewer false sum flags. 2,689 of the differences.
- fidelity (4), photo_carson (4), scan_carson (4), VS6-1 (3): Legend only, sum notes that quoted no total removed or put together (and one false "label inferred" mark less in fidelity). Some of the notes left are still noise.
- mammoth (2), VS5-3, VX3: one label cleaned. VS5-0: one label cleaned; its due date is now a real date, shown as 07/18/2025 (the fixed format of Download Excel) where the page prints 18/07/2025. flowparse_cafe: one false "label inferred" mark less.
- VS3-0, VS3-1, VS4-0, VX0, VX13 (Organized): point 3. VX13 (As Printed): the Value heading and its first figure now stand over the other figures.
- **NEW BASELINE: E:\t18\g_5b** (hashes: docs/t18_golden/manifest_p5.json).

- Tests: tests/test_t18_no_template.py, 21. Suite: 399 files, 7,152 tests pass, 64 skipped, 19 xfailed. In the full run 2 failed, both in test_multi_cheque (test_ten_cheques_give_ten_records_with_their_own_values, test_a_record_spanning_pages_is_flagged_and_values_are_its_own): drawing page 1 took over 120 s on the busy machine. The file run alone: 28 of 28. (test_external_tools, 15, was run alone.)
- Spent: USD 1.49 of 3.00 (0.47 here).
- Gate: passed for the statements and the golden list; the ten-document set is explained, and what was ours is restored. Owner findings: 17 seen, 17 handled.
- Commit: "run-t18 P5" (d7602e6).
- Left: **PHASE 6.**

## PHASE 6 - final measurement and report: DONE
- docs/t18_scorecard_final.md, docs/T18_REPORT.md. v3 run once, live (119 calls, USD 0.52); its hashes matched before the run.
- First look: template 99.5%, without 98.0%, Organized 98.5%, As Printed 98.4%. Wrong figures with no colour: 10 with a template (scan WX5, rows slipped a line), 10 without (WX5, WS4-1).
- Import, first look at v3's 24 filled files: 97.8% of labels, 12 of 1,374 values kept (line names), 7 of 28 tables missing.
- Fixed after the first look (v3 is burned now): `two_readers.mixed_rows` (reason `other_row`); a two-column table at the end of an inferred template (`shape_inference.build_grid`); a figure with a footnote mark in one cell of a scan (`excel_organized.scan_rules`). Tests: tests/test_t18_first_look.py, 16.
- Golden against E:\t18\g_5b: 460 workbooks, 89,162 cells, 1,884 differences in 23 workbooks (7 documents):
  - irs6744_1099R_ssa1099 (4; its proposed template too), VR2 (3, the same form), VS1-3, VS8-3, VX9, Vother-1 (3 each): the two-column table is filled in, so what follows moves. 6 live calls: the request changed. On the IRS form the new answer also puts a $0.00 in box 4 instead of box 6, and with the proposed template joins the address with its placeholder line (coloured red).
  - VS8-3, Organized and As Printed: two misread label words lost their colour, because the extraction now confirms more of that page.
  - VX17 (4): rows that had slipped a line are red now (a true fault).
  - v2 score: without a template, sealed 97.4% to 98.6%; no accuracy line is worse. Wrong without colour on sealed scans, Organized and As Printed: 4 to 5 (the words above).
  - **NEW BASELINE: E:\t18\g_6** (docs/t18_golden/manifest_p6.json).
- Ten labelled documents: 98.7% and 97.5%, unchanged, no cache miss.
- Suite: 400 files, 7,168 passed, 0 failed, 64 skipped, 19 xfailed (the tool prints 7,153; test_external_tools, 15, alone). Frontend: type-check clean, unit 123, browser 22 of 22 on a fresh server.
- Spent: USD 2.05 of 3.00. Owner findings: 17 seen, 17 handled.
- Commit: "run-t18 P6" (f96361c).
- Left: nothing. **ALL PHASES DONE.**
