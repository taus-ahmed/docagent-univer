# RUN T21: Finish the layout and correctness work that T20 left open - general engine fixes only

You are working on DocAgent in this repo (E:\docagent-integration). Read this whole file, then work through the phases in order.
Resume rule: if docs\T21_PROGRESS.md exists, read it first and continue from the first phase not marked DONE. ONE SESSION OF WORK PER RUN: work on that phase, append to the progress file (phase, what changed, numbers before and after, minutes, commit hash, what is left), commit locally, then STOP. A phase stays PARTIAL across as many runs as it needs. Do not start the next phase while the current one is PARTIAL.
Finish rule: when every phase is DONE (or BLOCKED, see below), write docs\T21_REPORT.md, then create docs\T21_ALL_DONE.txt. Never create that file earlier.

## Why this run exists (owner, in plain words)
T20 fixed the easy classes (merged numbers, alignment, indent, widths, style, flags). It gave up on the classes the owner cares about most, because its prompt allowed 3 attempts and a 2-hour time box per phase. That was a mistake in the plan, not a limit of the problem. THIS RUN HAS NO ATTEMPT CAP AND NO TIME BOX. It keeps working on a phase until the gate is met.
The owner's words: "This is my startup. The entire company depends on this application. Stop dodging. If a value is in the document it must be in the Excel file, correctly placed. The user should look at the document for five minutes, compare it with the Excel file, see nothing wrong and save it. The user must be able to trust DocAgent blindly."
Faults are CLASSES in the engine's logic. Documents of any kind, from anywhere in the world, must come out right with no code change. The owner's documents are a yardstick, never a target.

## The rules of precedence (owner's order, read twice)
1. COMPLETENESS and CORRECTNESS are equal and sit above everything else (about 50/50, correctness a little ahead).
   - Completeness: every value the document prints (inside tables, key-value pairs, forms, any other printed information) is in the file. Not extracted by design: charts and graphs, logos and pictures, page numbers, and running paragraphs of prose (as today in Organized; As Printed keeps printed prose as plain text at its position).
   - Correctness: every value is in the right row, right column, right table, right structure, the way the page presents it. A value in the wrong place is as bad as a missing value.
   - Neither buys the other. A fix that gains one and loses the other is rejected.
2. ACCEPTANCE TEST for every phase: a person compares the Excel file with the document for about five minutes, finds nothing missing, nothing misplaced, nothing invented, nothing they would have to fix, and saves it. Write every gate against that standard and measure it with the checker.
3. STRUCTURE follows the page: real merges only where the page spans, no overlaps, no stray values, a clear difference between rows and between columns.
4. COLUMN COUNT comes last, as a LADDER, never a cut:
   - N = the number of columns the page itself supports (distinct column edges that at least 2 rows share).
   - First build everything in N columns, properly structured. If that breaks rules 1 to 3, use N+1. If that still breaks them, use up to N+2. More than N+2 only when the document truly needs it, and the run writes down why.
   - The engine NEVER drops, truncates or squeezes a value because of a column count. The count is an outcome of correct structure, not a limit on it.
   - NO-LOSS TEST, mandatory for every change that touches columns: the multiset of printed values in the workbook with the change equals the multiset without it (nothing lost, nothing added). A change that loses a value is rejected, whatever it does for the column count.
5. A document must NEVER get more columns than T20 gave it unless a value or a structure demands it; every document that got wider is listed with the reason. (T20 widened 8 As Printed documents, for example cfpb_poster 10 to 16 and a check-stub scan 10 to 16; these are faults.)

## Owner decisions already made (apply as stated)
- YEARLESS DATES (`03/16`) stay exactly as printed, as text. Never invent a year. Everything is written as it is printed: a number as a number, text as text, a date as a date only if the page prints a full date.
- DERIVED HEADINGS (Organized) are OFF by default. A heading is derived only when a table of at least 2 rows and 2 columns has no printed header at all and the page gives no other label for its columns. Never for a single value. Never for key-value pairs (they stay key-value, never turned into a column). If derived, it must be a meaningful word the user would accept without irritation. When unsure, do not derive.
- SCAN FIGURES are NEVER blanked. Remove the T20 rule that leaves a disputed scan figure empty (`excel_organized._untrusted` and the rule-5 empty-and-amber logic in `mark_review_cells`). A value that is in the document must be in the file. Resolve disagreement by a better reading (Phase 4), not by dropping. Only when every reading below is exhausted and two readings still differ, write the best-supported reading and mark that cell amber with both readings in its note.
- LONG ONE-LINE PROSE in the last column keeps the wrap (T15 L6), as today.
- Do not "flag it for review" as a way out. A flag is the last step after the value has been read as well as the engine can read it.

## Which downloads change (Rules A and B, unchanged from T20)
- ORGANIZED and AS PRINTED (user-facing): change only where a phase names it. Every difference against the T20 golden snapshot is listed and explained (RULE B).
- TEMPLATE DOWNLOAD (user-facing "download with the template"): RULE A, byte-for-byte identical in every cell value, flag, comment, colour and sheet list. Do not add a sheet to it. Prove it with tools\golden_diff.py in every phase that touches the engine.
- DOWNLOAD EXCEL WITHOUT TEMPLATE (internal, for the owner's team, not offered to users): unchanged except what T20 already changed (widths, Layout check sheet).

## Standing rules (never break)
- Branch `t21/fidelity`. Start it from the HEAD of `t20/fidelity` (the commit on staging is 319a934; `git merge-base --is-ancestor 319a934 HEAD` must hold). One commit group per phase. NEVER push, merge, open PRs or deploy. NEVER touch main. Never change Railway or Vercel settings. The owner tests staging while this runs; do not touch `t20/fidelity` or `integration/ocr-hardening`.
- Never open or print .env or key files. Use the app's settings loader. Never write a key to a file or log.
- Do not commit tests/reports/latest*, docs\t17_gemini_ledger.csv changes, large binaries, line-ending-only changes.
- Gemini: this run uses NO model call. Organized and As Printed use none; every rebuild is a replay or local. If a class cannot be solved with the local readers after Phase 4's whole ladder, do not spend money: write the class, its count on the DEV set and the cost estimate of a vision re-read under NEEDS OWNER, and carry on.
- Old saved templates and old jobs keep working. A database change needs an alembic migration and a line in docs\DEPLOY_NOTES.md (none is expected).
- FRONTEND is touched ONLY in Phase 0 (page viewer) and for the unit tests of Phase 7. There the allowed checks are: the project's type-check, lint on the changed files, and vitest on the NAMED test files (never the whole vitest suite, never the browser e2e suite). No Docker, no browser, no npm install: if node_modules is missing, write it under NEEDS OWNER and go on. Every other phase touches no frontend. If a command is refused by the permission rules, do not retry variants: write it under NEEDS OWNER and go on. Write helper scripts as files under tools\ and run them by path; no inline `python -c`. PowerShell 5.1 is the owner's shell.
- `tools\no_probe_names.py` must pass before every commit. No document name, company, form number, label word list, column letter or row number in any rule.
- Never fake a pass. Never write "improved" or "100%" without a before/after and the size of the set.
- Follow CLAUDE.md and the docs it links. Update docs\HOW_DOCAGENT_WORKS.md, docs\HOW_LAYOUT_ENGINE_WORKS.md and docs\DEPLOY_NOTES.md for what you change.

## BLOCKED (the only escape from a phase, and it is hard to use)
A phase may be marked BLOCKED only after SIX runs on it with no improvement of its gate numbers between the last three, AND a written proof: what was tried (each approach with its measured result), why each failed, and what the next approach would be if there were more time. A BLOCKED phase goes first in NEEDS OWNER. "The checker is strict", "it is hard" and "three attempts" are not reasons. If the gate itself is wrong (like T20's I17 in a layout gate), correct the gate in the progress file with the reason and continue; a gate may be corrected, never dropped.

## How to run efficiently
- NEVER run the full backend suite per phase. Per phase: the tests that cover the files you changed, the ratchet, and tools\golden_diff.py on the touched documents. The FULL backend suite runs ONCE, in Phase 8.
- Reuse what T20 built: tools\fidelity_check.py, backend\engine\fidelity_invariants.py, tools\t20_dev_build.py, tools\t20_golden.py, tools\golden_diff.py, tools\coverage_check.py, docs\t20_golden, docs\t20_check (split.json, limits_dev.json, baseline files, p11_held.md). Do not rebuild what exists. The DEV / HELD-OUT split is fixed in docs\t20_check\split.json.
- HELD OUT documents: the T20 run opened them once. Do NOT use them as proof or to tune. They are used once more, in Phase 8 only, to compare against docs\t20_check\p11_held.md (the T20 numbers).
- Keep context small: grep before you read; read the part of a file you need; never print a workbook dump longer than 40 lines; print COUNTS and the few worst cases. Phase entries in the progress file fit in 15 lines.
- Per-run budget: the owner's plan has a 5-hour window. If you reach about 60 minutes of work in a run, commit, write the progress entry and stop so the loop starts a fresh run.

## Inputs
- docs\T20_REPORT.md ("Not fixed", "NEEDS OWNER", the before/after table), docs\T20_PROGRESS.md, docs\t20_input\T20_FINDINGS.md (F1 to F25; the "Seen in" examples are VERIFY-ONLY).
- docs\t21_input\OWNER_TEST_FINDINGS.md, IF IT EXISTS: the owner's findings from testing T20 on staging. Re-read it at the start of EVERY run. Each item is a class: reproduce it, write the cause, fix it generally in the matching phase, add it to the checker if no invariant detects it.
- The VERIFICATION SET (docs\t20_input\verify, docs\t19_input\Tests3) and every real document on disk, as in T20. Verify-only: no expected-output file for them, no test asserting their cell values. Tests assert PROPERTIES over every real DEV document.

## Gate honesty (the T20 prompt had an impossible gate; this one must not)
- Every gate means ZERO TRUE BREACHES, not zero reports from the checker. At the START of every phase, before changing the engine: take a sample of 20 breaches of each invariant in the phase's gate (or all, if fewer), print the page words and the cells with a script, and classify each as a TRUE fault or a CHECKER error. Fix the checker errors first, by a stated property, and unit-test the fix. Keep a list of confirmed true faults as checker tests so a relaxed checker still catches them. Write the classification counts in the progress file.
- If a gate in this prompt is impossible, contradicts a rule above, or contradicts an owner decision, write it under PROMPT FAULT in the progress file with the corrected gate and the reason, and continue with the corrected gate. Never close a phase because its gate was faulty. A gate may be corrected, never dropped.
- A relaxed checker rule is never counted as progress on the engine. Report engine progress and checker corrections separately.

## Gate corrections (apply from the first run, record them in the progress file)
- I17 (cross-download multisets) is NOT part of any layout gate. It is a Phase 8 correctness check only.
- I5 is measured with the CURRENT (T20 Phase 2) definition and its gate is 0 on DEV, with no document worse than at T20's head. Do not weaken the definition to pass.
- I4 and I18 are replaced for the gate by the LADDER check: per block, used columns <= N+2, per document the columns equal N unless a recorded reason says otherwise, plus the no-loss test. The old I4/I18 numbers stay in the report for comparison.
- Add to the checker: I20 NO-LOSS (value multiset equality between two builds), I21 ORPHAN VALUE (a value cell whose row has no label, or a column with a heading but no values; a column with values and no heading where the page prints none is fine), I22 JOINED FACT (a text cell that joins two separate facts with " | " or a similar separator, by the gap rule of Phase 3). Detect them as properties, set limits from the first run, never loosen.

---

## PHASE 0 - A larger page viewer on the upload screen (frontend; FIRST; deployable on its own)
Owner request: on the upload screen every PDF shows its pages as small pictures with a tick on each (built in T19, the same component with and without a template). Add a VIEW button (an eye icon with a text label for accessibility) so the user can see the pages clearly and choose pages from there.
1. Read the page-picker component and the endpoint that serves the small page pictures first (T19: frontend page picker, backend page-picture route). Reuse them. One component, one state, one server field; no second copy of the choice.
2. The VIEW button sits next to each PDF's picker (and in the template flow, the same component). Click opens a modal viewer over the whole screen. The application behind is not usable until it is closed (aria-modal, focus trapped inside, background scroll locked, focus returns to the View button on close). It closes with a Close button and with the Esc key.
3. The viewer shows the pages LARGE: one big page in the middle (fit to the window width by default; zoom in, zoom out and fit buttons), previous and next buttons and the left and right arrow keys, and a strip or column of small pictures to jump to any page. Page numbers are the document's original numbers. A 25-page document stays smooth: render only the page on screen and its two neighbours, on demand, never all pages large at once.
4. Select and deselect FROM the viewer: a tick on the big page (and the Space key), a tick on each small picture, and the same Select all, Select none and range box (`1-3,5`) as the picker. The shared state updates at once, so closing the viewer shows exactly the choice in the picker. The text "pages 1, 2, 5 of 6" shows in the viewer. At least one page must stay ticked: the last tick cannot be removed and one plain sentence says why.
5. Large page pictures come from the same route with a size parameter (width, capped at 1600 px, rounded to a few allowed sizes so the cache stays small). Rendering is local, uses no model and costs nothing; reuse the cache. If the route already supports a size, use it; if not, add the parameter with a backend test. Scans and photos are shown as uploaded (no OCR to view). A single-page image has no ticks; it may open in the viewer view-only.
6. Works on a phone-sized window (the viewer fills the screen; buttons are at least 44 px). Keep the project's existing styling and text style; no new library unless the project already uses one for this.
7. TESTS (vitest on the named files only, plus the project's type-check and lint on the changed files): open and close (button, Esc); focus returns; the choice made in the viewer shows in the picker and the reverse; the last page cannot be unticked; range box; keys; the same component is used with a template and without one; a 25-page list renders only the visible pages. Backend: a test for the size parameter (allowed sizes, cap, cache hit).
8. No browser run is possible here. Write a 10-line manual checklist for the owner at the end of the progress entry (upload a 6-page PDF, press View, tick page 2 off, close, check the picker, start, check the result has the ticked pages only).
9. Commit ONLY the viewer work (frontend plus the backend size parameter) in its own commit group and write its commit hash in the progress file as "UI COMMIT". The owner will deploy that commit alone, so no engine change may be in it or before it on this branch. Add a line to docs\DEPLOY_NOTES.md: frontend change (Vercel rebuild) plus a backend parameter (Railway rebuild), no database change.
Gate: type-check, lint and the named vitest files pass; backend test passes; with the viewer never opened, the picker and the downloads are identical to T20 (golden diff zero, picker tests unchanged and green); the manual checklist is written.

## PHASE 0B - Faster measuring (tools only; no engine or frontend change)
Owner request: development and testing must overlap, and a rebuild of the DEV documents must not take most of a run.
1. Measure first: time `tools\t20_dev_build.py` and `tools\fidelity_check.py` on the DEV set (documents per minute, CPU use). Write the numbers.
2. Make both run documents IN PARALLEL with a process pool: workers = logical cores minus 2 (never fewer than 1), each document in its own process, memory per worker capped so a 25-page scan cannot exhaust the machine; a failed document is reported and the others go on. Output is IDENTICAL to the serial build: prove it on a sample of at least 20 documents (workbook cell-by-cell equal, using tools\golden_diff.py) and keep a `--serial` switch.
3. Add a `--changed-only` mode: given a list of engine files that changed, rebuild first the documents whose earlier build touched those code paths (or, if that cannot be known, a fixed sample of 40 documents spread over every document family), and print the invariant counts for them; the FULL DEV set is rebuilt at the end of each phase and before its gate is declared.
4. Run long builds, checks and test files IN THE BACKGROUND (output to a file under docs\t21_check\), and use the waiting time for analysis, the progress notes and the next sub-step of the SAME phase. Never sit idle polling. Never start a build that a pending code change will make out of date.
5. Do not run two phases at once; phases depend on each other's grid.
Gate: serial and parallel outputs are identical on the sample; the full DEV rebuild time before and after is written in the progress file; no worker crash leaves a partial output unnoticed.

## PHASE 1 - Rows and order on pages with side-by-side panels (I5, findings F2, F7)
The largest open fault. Guides, posters, check stubs, closing disclosures and any page with two or more panels side by side come out with rows in the wrong order and values on the wrong row.
1. Write the cause in 5 lines before changing code (see T20 progress for what was learned: order across panels, and row offsets of 1 to 2).
2. PANEL DETECTION before the shared column grid: a panel is a region bounded by a vertical gap (white space through the full height of the block that is wider than the typical word gap of its lines, repeated on at least 3 lines), a vertical rule or a fill boundary. Each panel gets its own column run and its own row order (reading order inside a panel, top to bottom). Panels are then joined into the page grid with the fewest columns that keep each panel intact (the ladder).
3. A figure printed below its label, with no other label between them and aligned under the label's value column, belongs to that label (a total printed a line lower than its label). Stated as geometry: nearest label above within 1.5 line heights, in the same panel, that has no value of its own.
4. Several copies of one form on a page are a grid whose columns are the form's own columns repeated.
5. Tests as properties over every DEV document: within a panel, row order follows y; no value is further than one row from its label unless the page has a gap; the no-loss test; the jitter test from T20.
Gate: zero TRUE I5 breaches on DEV under the current definition (Gate honesty applies); no document worse than T20; ratchet green; no-loss test passes for every document; template and Download Excel golden diff zero.

## PHASE 2 - Columns: nothing wider, everything structured (the LADDER)
1. Find why T20 widened 8 As Printed documents (items on one row now need their own columns) and why forms still use many columns (label/value pairs and "ABA ... | Member FDIC" pieces get columns of their own). Write the cause.
2. Implement the LADDER of the precedence rules. N comes from the page's shared edges. Build in N; if rules 1 to 3 break, N+1; then N+2. Pieces that the page prints in one column band go in that column even when they are separate facts (two cells in the same band are separate rows or one cell by the gap rule, never new columns).
3. Table cells and form panels that hold several label/value pairs per line (side-by-side pairs) use the pairs' own columns repeated.
4. Proof: per document print N, columns before (T20), columns after, and the no-loss result. A document wider than N+2 is listed with the reason.
Gate: every DEV document at N, or at N+1/N+2 with a recorded structural reason, none wider than at T20 without a reason; no-loss passes everywhere; I11 = 0 still; ratchet green; golden diffs as above.

## PHASE 3 - Joined facts (F17, I22)
128 cells in Organized join facts with " | ". T20's split made new columns and was reverted; the fix is to place the pieces in the columns the page already has (the ladder), by the page's gap rule: separate boxes, separate x clusters, or a gap wider than the line's own typical gap are separate cells. A name stays apart from its address. Vertical or rotated text is one run.
Gate: I22 = 0 on DEV; the ladder holds (no column count rises without a reason); no-loss passes.

## PHASE 4 - Scans, photos and picture regions: read it, never blank it (F20, F23, F25, scan noise)
1. REMOVE the T20 emptying rule (see "Owner decisions"). Every figure and word the scan prints must reach the file.
2. A BETTER READING for a region where the readings disagree or confidence is low, local only, exhaust this ladder in order and record for each step how many disputed values it resolved on the DEV scans and photos:
   a. re-read the region's crop at 2x and 3x resolution with each OCR engine;
   b. deskew the crop, and try two or three binarisation / contrast variants;
   c. vote per character position across all readings (the character most readings agree on, weighted by confidence);
   d. use number shape (decimal places, thousands separators, a date's valid range) and arithmetic (a column that sums to its printed total, a row that equals its printed result) to choose between candidate readings;
   e. choose the candidate with the best combined support.
3. PER-REGION OCR OF PICTURE REGIONS on pages that have a text layer (the paycheck whose amounts are drawn, not text), with the same reader.
4. FURNITURE: badge and seal words ("FDIC", "MEMBER", "EST. 1886" class), letter-spaced words, repeated page furniture and logos are not content, decided by properties (repetition across pages, position at a page edge, a small isolated cluster beside a picture region, character spacing) and never by words. List them on Layout check with the reason.
5. DRAWN FILL-IN LINES (`VIN ______`, a run of underscores or a drawn rule after a label): the line is not a value; the label stays, the cell for its value stays empty.
6. A blanked scan cell no longer exists, so the "I4 counts a column again" side effect goes away; verify.
Gate: on the DEV scans and photos: I2, I7, I10, I19 at 0 or at the smallest number reached with the whole ladder, each remaining case listed with the readings tried; no cell blanked for being disputed; digital pages byte-identical to T20 (nothing changes on digital); template and Download Excel golden diff zero. If a class remains that only a vision model could solve, report its count and the cost estimate under NEEDS OWNER.

## PHASE 5 - Derived headings and invented words (I3 Organized)
Implement the derived-heading rule from "Owner decisions". Measure the effect: how many headings are derived on DEV before and after, each one listed with its table size. A derived heading for a single value, for a key-value pair or for a table that has a printed header is a breach.
Gate: I3 Organized = 0 on DEV; no derived heading outside the rule; table readability not worse (I21 not worse).

## PHASE 6 - Owner test findings
Read docs\t21_input\OWNER_TEST_FINDINGS.md. If it does not exist yet, record "no owner findings yet" and go to Phase 7. For each item: reproduce, write the class and cause, fix generally, extend the checker if no invariant detects it, add it to the verification table with before and after. If the file appears while this run is in another phase, take its items into the next run's work list immediately; do not wait for Phase 6.
Gate: every item fixed (with the property test that proves it) or reproduced and listed with its cause.

## PHASE 7 - Carry-overs from T19 and T20 (everything that was left open)
Each item is built and tested or reported with the exact reason; none is dropped.
1. TEMPLATE FOOTER AND IMPORT (T20 Phase 8 left): fill cells of footer labels sit in one consistent column where the page has them in one; the import check "property 1" counted a form's side-by-side label lists as heading rows (36 files): decide per sample whether it is a checker error or an import fault (Gate honesty), fix generally, and re-run tools\t19_import_check.py (the T20 result was 46 passes; it must not drop).
2. TEMPLATE JOB WITH SEVERAL DOCUMENTS AND THE SWITCH (T19 untested): through the service layer (no browser), run a job with a template and 3 documents, download the template download and the other downloads with sheets=combined and sheets=per_document. Assert: the register template stays one table; a template with several documents keeps one sheet per the T19 rule; per_document gives one sheet each; nothing is extracted twice (count the cache hits); RULE A holds for the template download of a single-document job.
3. LOAD (T19 untested): run tools\t18_load.py (ten scans at once) once if it runs without Docker, and a 25-page document with pages ticked; report time and memory against the T18 numbers. If it cannot run here, write why under NEEDS OWNER.
4. VITEST for lib\templateGrid.test.ts and the viewer tests (named files only).
5. The 14 receipt_photo outputs in Tests3 and the T17 outputs: run the checker on every workbook that exists on disk and list the breaches by class; anything that is a new class is added to the findings list and fixed in the matching phase (or reported).
6. docs\T17_OWNER_FINDINGS.md: add `T21:` lines for what this run fixed and what it did not.
7. The browser e2e suite cannot run on this laptop (Docker). Write under NEEDS OWNER the exact command and the cases that matter (picker, viewer, per-file choice, toggle) so it runs in CI or on another machine.
Gate: items 1 to 6 done with evidence or each exception written with its reason; the template download golden diff is zero.

## PHASE 8 - Verify everything, hold-out, full suite, report (no new features)
1. LAYOUT VERIFICATION: run every layout invariant (I1, I4 ladder, I5, I6, I11 to I14, I16, I18, I20, I21, I22) over EVERY DEV document; print before (T20) and after.
2. CORRECTNESS VERIFICATION: run I1 to I3, I7 to I10, I15, I17, I19 the same way; print the verification examples of T20_FINDINGS.md and of the owner's findings, each with its measured property before and after.
3. HOLD-OUT: build the held-out documents once on the final code and compare with docs\t20_check\p11_held.md. Any invariant worse than at T20's head is a gap in generality: report its cause, fix it generally, and do not use the held-out documents again as proof.
4. Golden diffs: template download zero differences; Download Excel only T20's named changes; list every Organized and As Printed difference against T20 by class and phase.
5. Run the FULL backend suite once. Fix failures; re-run only failing tests; a second full run only if you changed code outside those tests.
6. Write docs\T21_REPORT.md: per class the cause, the rule, before and after on DEV and HELD OUT, the ladder table (N, T20 columns, T21 columns per document), the verification table, what is not fixed and why, NEEDS OWNER, and what to test by eye next. Plain language, short.
Gate: all layout and correctness gates above met on DEV; held-out not worse than T20; golden diffs as stated; full suite passes except named pre-existing failures; report written.

## What to hand back to the owner
- The UI COMMIT hash (deployable alone) as soon as Phase 0 is DONE, in the progress file.
- docs\T21_REPORT.md in plain language, with a clear list of what is DONE and what is BLOCKED or open.
- The one-line check command for any new document: `python tools\fidelity_check.py <source file> <workbook>`.
- A by-eye checklist for staging: the View button on a 6-page and a 25-page PDF (with and without a template), a document with side-by-side panels, a bank statement, a payslip, a W-2, a scan and a phone photo, a fillable form, an invoice with a middle block of values, and the three downloads of one document (template download unchanged).

## OWNER DECISION UPDATE (10 Dec, overrides PF3 and the line "As Printed keeps printed prose")
Paragraphs of running prose stay OUT of BOTH Organized and As Printed, as T8 built it (INCLUDE_PARAGRAPHS off, listed on the Layout check). Do not change this. PF3 is withdrawn: if any PF3 change was started or committed, revert it. Tables, key-value pairs, forms and other printed information stay in. A heading and its body are kept together or both listed.

## OWNER DECISION UPDATE (10 Dec, overrides PF3 and the line "As Printed keeps printed prose")
Paragraphs of running prose stay OUT of BOTH Organized and As Printed, as T8 built it (INCLUDE_PARAGRAPHS off, listed on the Layout check). Do not change this. PF3 is withdrawn: if any PF3 change was started or committed, revert it. Tables, key-value pairs, forms and other printed information stay in. A heading and its body are kept together or both listed.

## CARRY-IN FAILURES FROM CI OF 319a934 (fix these FIRST, in the next run, before more Phase 1 work; commit them as their own group)
1. tests/test_engine_generality.py::test_engine_comments_and_docstrings_hold_no_document_text: the word "fidelity" (a company name in the test-document list) is in backend/engine/letter_spacing.py line 1 and backend/engine/fidelity_invariants.py line 35. Reword them, then grep ALL of backend/engine for any other test-document word and reword those too.
2. tests/test_t1_structure.py::TestTables::test_wrapped_description_joins_its_row: a description wrapped over two printed lines is split into two rows ("Wire transfer to" / "account holder") instead of one cell in one row. This is a REGRESSION from the T20 phases and a correctness fault (one fact in two rows). Find which T20 phase changed it (bisect with git over the T20 commits and this one test), state the cause, fix it with a general rule (a continuation line of a wrapped cell, with no value of its own and aligned to the wrapped column, belongs to the row above), and check no-loss and the DEV invariants. Do not edit the test to pass.
Run these two tests plus the files they touch; the full suite stays for Phase 8.

## PHASE 1 EXIT RULE (owner, 10 Dec night; overrides "zero true breaches" for Phase 1 ONLY)
Phase 1 is DONE when: (a) true I5 breaches are 25 or fewer per download on DEV; (b) E5 (a continuation page's repeated table headings dropped) is fixed; (c) the ratchet and red tests listed in the progress file are green, with no baseline raised; (d) the no-loss test passes on every rebuilt document; (e) golden diffs are as stated. Every remaining true I5 case is listed in the progress file by document and class and moved to a new PHASE 7B (the I5 tail), which runs after Phase 7 and before Phase 8, and has no attempt cap. Add no new invariant in Phase 1. After the exit, go straight to Phase 2 (the column ladder and the wider documents).

## OWNER DECISION N2 (10 Dec): HIDDEN TEXT IS NEVER EXTRACTED
Text that is hidden on the rendered page (covered, clipped, invisible) is not extracted by ANY download. Apply the same filter that Organized and As Printed use to the text sent to the model in the TEMPLATE DOWNLOAD and DOWNLOAD EXCEL. Rule A is relaxed for this one class only: the golden diff must list every file whose output changes (about 9 of 153 expected) with the hidden values removed, and nothing else may differ. If text is visible on the page, extract it as today.

## PHASE 1 EXIT RULE (owner, 10 Dec night; overrides "zero true breaches" for Phase 1 ONLY)
Phase 1 is DONE when: (a) true I5 breaches are 25 or fewer per download on DEV; (b) E5 (a continuation page's repeated table headings dropped) is fixed; (c) the ratchet and red tests listed in the progress file are green, with no baseline raised; (d) the no-loss test passes on every rebuilt document; (e) golden diffs are as stated. Every remaining true I5 case is listed in the progress file by document and class and moved to a new PHASE 7B (the I5 tail), which runs after Phase 7 and before Phase 8, and has no attempt cap. Add no new invariant in Phase 1. After the exit, go straight to Phase 2 (the column ladder and the wider documents). Priority order after Phase 1: Phase 2, then Phase 4, then 3, 5, 6, 7, 7B, 8.

## PHASE 7B ADDITIONS (owner, 11 Dec)
7B must include: (1) virtus at 27 columns (broken heading words, reason NOT confirmed) - find the cause and fix it generally; (2) the 5 bank letters and BS-Q2 in As Printed: a letterhead or a date line whose facts stand at different places should not take a column of its own for each place: try stacking them in their own rows or centring across the page's existing columns (centre-across-selection, no merge) before accepting extra columns, with the no-loss test.

## PHASE 7B ADDITIONS (owner, 11 Dec)
7B must include: (1) virtus at 27 columns (broken heading words, reason NOT confirmed) - find the cause and fix it generally; (2) the 5 bank letters and BS-Q2 in As Printed: a letterhead or a date line whose facts stand at different places should not take a column of its own for each place: try stacking them in their own rows or centring across the page's existing columns (centre-across-selection, no merge) before accepting extra columns, with the no-loss test.

OWNER DECISION - CLOSE PHASE 7B AND RUN PHASE 8 ONLY (Sat 12 Dec, 4 PM)
1. First, write one entry in docs/T21_PROGRESS.md: "PHASE 7B - CLOSED BY OWNER (not DONE by its gates)". List in it every Phase 7 and Phase 7B item that is not finished, and every remaining I5 breach (As Printed 14, Organized 4 as of run 109), each with its document and class (true fault, checker error, scans). No more I5 work. No more checker refinement. C31 stays OFF.
2. Then Phase 8: verification, hold-out compare with docs/t20_check/p11_held.md, the full backend suite ONCE, docs/T21_REPORT.md, docs/T21_ALL_DONE.txt. Phase 8 is at most 4 runs (the full suite takes about 2 hours).
3. KNOWN CI FAILURES: CI run 103 (commit d41e4ef) has 4 failures: two replay errors in tests/test_s3a_party_fit.py, tests/test_t21_p1_sentences.py::test_a_scanned_word_is_not_moved_to_the_line_beside_it, tests/test_t15_12_indent.py::test_label_and_value_side_by_side_stay_two_columns. Another run is fixing them on branch fix/ci-red2. Do NOT fix these four here. If the full suite shows them, list them as KNOWN. Any OTHER failure: fix it or list it.
4. Phase 8 makes no engine change unless a gate breach requires it; if one does, say so in the report.
5. Scan and OCR presentation problems (job 279: garbled labels, wrong digits, furniture and page numbers written as values, split labels, paragraph and blank-line junk) are NOT part of T21. List them in the report as the next work item (T22 scan parity). N3, N4, N6, N7, N8 are listed as NEEDS OWNER; line rules stay OFF.

PHASE 8 - NO LIVE MODEL CALLS: no Gemini key is set in this terminal. Do not make live model calls. Use the replay cache only. If a gate or the hold-out compare cannot be done without a live call, do not do it; list it in the report as NEEDS OWNER with a cost estimate.
