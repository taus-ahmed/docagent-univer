# RUN T16 progress

## PHASE 0 - setup
- Branch `t16/engine-templates`; HEAD at start 6cfe360 (6cfe360 is an ancestor of HEAD).
- `git status` at start: M backend/engine/page_model.py (line endings only), M tests/reports/latest*; untracked: docs/DOC_CATEGORIES.md, docs/RUN_T16_PROMPT.md, docs/T16_AUDIT_INPUT.md, t15_outputs/, t15_loop.ps1, one stray `t11_gate.py --ids ...` file. None is part of T16 commits except the three docs.
- Pre-flight: the two input docs and DOCAGENT_TESTDOCS exist.
- Statement in the prompt that is wrong: "sheets (existing multi-sheet model)". ADR_multisheet_templates says loading and analysis exist, SAVING a multi-sheet template is refused (422) and extraction/export per sheet do not exist.

- Backend suite at the start (tools/t16_suite.py, 376 files): 6836 passed, 63 skipped, 19 xfailed, 2 failed. One (`test_q10_spacing_and_money::test_real_job58_money_exports_as_numbers`) passes when run alone (flaky under load); the other (`test_s4_ocr_path_end_to_end`) failed because Phase 2 work had already started in the tree and passes since.
- **PHASE 0: DONE** (504f971).

## PHASE 1 - blind set, scorecard, pre-check
- tools/blindset: 75 documents (54 layouts + 21 scan variants), 41 dev / 34 sealed. Built documents only: no public real form was added (their values would have to be typed by hand). Marked "not measured".
- Note: the model answering is `gemini-3.5-flash-lite` (the API reports it in `model_version`) although `gemini-2.5-flash` is asked for. The ledger prices it as 2.5-flash.
- Baseline (docs/t16_scorecard_baseline.md + .json), dev / sealed: template 61.9% / 46.7%, no-template 81.4% / 65.3%, Organized 84.8% / 83.8%, As Printed 83.1% / 82.4%. WRONG-UNFLAGGED dev: template 0, Organized 132, As Printed 173. Cost about USD 1.15.
- The baseline counts template cells the old engine could not read at all (labels in A/C/E, two tables side by side, several sheets) as missing.
- tools/precheck.py run on a folder (2 documents); docs/PRECHECK.md.
- **PHASE 1: DONE** (commit: "run-t16 P1").

## PHASE 2 - trustworthy reading
- OCR bake-off, 23 blind-dev scan pages: RapidOCR 1019/1019 numbers right, 0 garbage, 5.4 s/page; Tesseract (fast model) 74.9%, 21 garbage numbers, 16.4 s/page (machine under load). Tesseract "best" model: not measured (downloads are blocked here). RapidOCR is the default when installed (`OCR_ENGINE=auto`).
- Two readers per value on scans (two_readers.py), page quality gate (hidden or wrong text layer -> OCR), plausibility and reasons in plain words, reconciliation for Organized / As Printed.
- Blind-dev scans (17 documents), after: template 99.9% (wrong-unflagged 0, garbage 0), no-template 100%, Organized 99.0% (1 invented heading), As Printed 94.8%. Gate not fully met: that one invented heading is taken up in Phase 6.
- Real bug fixed: `geometry_slots` kept a read file by PATH alone. A temporary name used again could put one document's rows in another's result, and two jobs at once could clear it under each other.
- Suite (378 files): 6854 passed, 63 skipped, 19 xfailed, 15 failed; all 15 traced: 11 from one T16 rule (moving a figure to "its" column on text with no columns; fixed), 2 tests stated old behaviour (updated), 1 test order bug (fixed), 1 passes alone (load).
- **PHASE 2: DONE** (commit "run-t16 P2").

## PHASE 3 - the template path
- Label check (`label_check.py`), completeness, flag budget (a document-wide reason is said once, not on every cell), second opinion (off by default, `SECOND_OPINION_SLOTS=0`).
- Blind-dev template, 41 documents: 61.9% -> 99.9% (3313 of 3316 cells); wrong-unflagged 0, wrong-flagged 3, missing 0, garbage 0; correct values flagged: 4. 3.1 s/page.
- Suite with P3 and P4 (381 files): 6925 passed, 64 skipped, 19 xfailed, 0 failed.
- **PHASE 3: DONE** (commit "run-t16 P3-P5").

## PHASE 4 - Excel import and write-back
- `POST /api/templates/import` (nothing stored), `/preview`; several sheets saved, read and written; formulas, number formats, hidden rows, widths, frozen panes kept. 12 of 12 test workbooks round-trip. docs/TEMPLATE_IMPORT_RESEARCH.md.
- **PHASE 4: DONE** (commit "run-t16 P3-P5").

## PHASE 5 - template editor
- Cards instead of dots, a legend, grey examples, preview, sheet tabs, paste from Excel, "Upload my Excel file / Start from a sample document / Start blank", rename, times used. docs/TEMPLATE_UX_RESEARCH.md holds the decision and what was rejected. No row/column insert was added.
- Browser checks (development build, stub model): 14 of 14 pass: the 8 accountant tasks, 200x30 typing at 60 ms a key, and the older editor specs.
- Found by them and fixed: three card buttons covered the template's name, so opening a template could duplicate it; "do not fill this in" moved the value to the cell below; a template made from a file opened empty.
- `npm run lint`: not measured. The project has no ESLint configuration; `next lint` only asks to create one.
- Suite after phase 5 (381 files): 6928 passed, 64 skipped, 19 xfailed, 0 failed. Frontend: type-check clean, 113 unit tests pass.
- **PHASE 5: DONE** (commit "run-t16 P3-P5").

## PHASE 6 - Organized and As Printed
- General mechanisms, each with a test on an invented page (tests/test_t16_layout.py, 18 tests): bold from the ink, checkboxes in words, underlines and subtotal borders, headings with figures, years over their own figures, one column of figures per statement, two statements side by side, a figure inside a label is label, heading fill and bold totals, unreadable symbols removed and named, plain reasons on the Layout check. List: docs/HOW_LAYOUT_ENGINE_WORKS.md, "Run T16".
- Blind-dev (41 documents), start of phase -> end: Organized 97.0% -> 99.9%, As Printed 94.4% -> 99.9%; correct values flagged 256 -> 1 in each; false underlines 36 -> 0; bold kept 236/287 -> 263/281 and 162/285 -> 241/285; cut text 0, short rows 0 (41 + 41 sheets).
- Wrong and not flagged: Organized 1 (one invented heading, "Amount", on one scan), As Printed 0. Was 132 and 173 in the baseline. So "garbage still 0" is NOT fully met: 1.
- The scorer now accepts `Option: checked / not checked` and checks the state against the truth page. On scans a ticked box is often not seen by OCR: the option is then written with no state.
- The scorer checks that a table's values share their row; it does not check columns for these two sheets.
- Suite (382 files): 6944 passed, 64 skipped, 19 xfailed, 2 failed: one real (a form's box number moved; fixed, passes), one speed test that passes alone (machine under load).
- **PHASE 6: DONE** (commit "run-t16 P6").

## PHASE 7 - layout bake-off
- docs/T16_BAKEOFF.md. Rules 99.9%; model-planned 99.9%; rules-then-model 99.9%; Docling 96.9%; img2table tables only. Nothing can beat the rules by 5 points on this set (lowest shape 99.2%): kept, no setting added. Gemini USD 0.157 for this phase (total 1.477).
- **PHASE 7: DONE** (commit "run-t16 P7-P8").

## PHASE 8 - application review
- docs/T16_APP_REVIEW.md: 15 ranked gaps. Bug fixed: two patterns held a backspace character where `\b` was meant, so they never matched (as_printed.py, page_types.py); tests/test_t16_source_text.py stops it coming back.
- **PHASE 8: DONE** (commit "run-t16 P7-P8").

## PHASE 9 - final measurement and report
- Suite before the sealed run (383 files): 6963 passed, 0 failed. Sealed set run ONCE (one configuration): template 72.3%, no template 91.5%, Organized 92.4%, As Printed 94.3%. docs/t16_scorecard_final.md.
- It found, and these were fixed after it (so no longer blind): a scorer fault on several-sheet templates, a crash in `_two_sides`, a list without amounts cut at page 1, box labels left of their figures, one note on every cell. One silent wrong value is left on one tax form. Tests: tests/test_t16_after_sealed.py.
- Suite after the fixes (384 files): 1 failed (a test tied to the order two threads finish in; fixed, 3 of 3). The summary shows 6950 passed; test_external_tools' 15 are missing from that count only because of a stray last line (15 passed alone).
- Harness 98.7% (templated), browser 14 of 14, frontend 113 tests. Gemini total USD 1.6268. docs/T16_REPORT.md.
- **PHASE 9: DONE**, with one gate not met: "wrong values never silent" (commit "run-t16 P9").
