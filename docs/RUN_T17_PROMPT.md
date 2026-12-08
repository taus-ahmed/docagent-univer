# RUN T17: make T16 safe to deploy, close the scan and silent-wrong gaps, measure on documents we did not tune on

You are working on DocAgent in this repo (E:\docagent-integration). Read this whole file, then work through the phases in order.
Resume rule: if docs\T17_PROGRESS.md exists, read it first and continue from the first phase not marked DONE. After every phase append: phase, what changed, numbers, commit hash, what is left.
Finish rule: when every phase is DONE or FAILED (with evidence), write docs\T17_REPORT.md, then create docs\T17_ALL_DONE.txt. Never create that file earlier.

## Why this run exists (owner, in plain words)
Run T16 made big gains, but the numbers on documents it had NOT been tuned on are lower than we need: template 72.3% (78.9% after a scoring fault), no template 91.5%, Organized 92.4%, As Printed 94.3%. Wrong-and-unflagged values are still there (1 template, 5 Organized, 5 As Printed), and garbage values (7 each in Organized and As Printed, 2 with a template) still appear on scanned pages. That is the failure that lost trust before (a scanned pay stub with numbers that are not on the page). A client will test with real documents next week. The first wrong, unflagged value can lose the client.
Priorities, in order: (1) T16 must be safe to deploy; (2) no garbage and no silent wrong value on scans, in any download; (3) measure on REAL documents; (4) the template path (main product) closes its remaining gaps; (5) a fresh, harder, unseen test set decides what is true; (6) small pilot-readiness fixes. Do not build new features that are not listed here. English only.

## Standing rules (never break)
- Branch `t17/verify-and-close` from the T16 branch HEAD (must be f17d71f or a descendant of it). One commit group per phase. NEVER push, merge, open PRs or deploy. NEVER touch main.
- Never open or print .env or key files. Use the app's settings loader for the key. Never write a key to a file or log.
- Do not commit backend/engine/page_model.py line-ending-only changes, tests/reports/latest*, large binaries.
- General fixes only. No special case for a named document, company, form number or vendor. tools\no_probe_names.py (from T16) must pass before every commit; extend its list with the names of the new probe files.
- Correct values are never flagged. Wrong values are never written silently. Garbage is never written as a value. A value that cannot be trusted is written with its best reading AND flagged with a plain reason (both readings in the cell comment). A blank is a last resort and must also be flagged.
- Old saved templates keep working unchanged. New template data is additive. A database change needs an alembic migration and a line in docs\DEPLOY_NOTES.md.
- Gemini spend for this whole run: hard cap USD 4.00. The T16 ledger priced every call as gemini-2.5-flash although the API answered as gemini-3.5-flash-lite. In this run: (a) write docs\t17_gemini_ledger.csv with the model name the API REPORTS in each answer (`model_version`), (b) price it from Google's current price page (WebFetch https://ai.google.dev/gemini-api/docs/pricing); if you cannot read prices, assume three times the 2.5-flash price and say so in the report. Use the response cache so no call is paid twice. At USD 3.20 stop live calls except the final measurement.
- Do not wait for GitHub CI. Run local tests and gates. Run the full backend suite at the end of every backend phase and record the failures by name.
- PowerShell 5.1 is the owner's shell; any command you write must work in it.
- If a phase fails its gate after 3 honest attempts, mark FAILED with evidence and move on. Never fake a pass. Never write "improved" or "100%" without a before/after from a measurement and the size of the set.
- The T16 sealed set (34 documents) is BURNED: it was read and fixed against. Never use it as proof. It stays as a regression set.
- Follow CLAUDE.md and the docs it links. Update docs\HOW_DOCAGENT_WORKS.md, docs\HOW_LAYOUT_ENGINE_WORKS.md, docs\DEPLOY_NOTES.md for what you change.

## Inputs
- docs\T16_REPORT.md, docs\t16_scorecard_final.md, docs\T16_PROGRESS.md, docs\T16_APP_REVIEW.md: read them first. Verify each number you rely on by re-running, not by trusting.
- Probe documents: folder in env var DOCAGENT_TESTDOCS (about 30 real PDFs in subfolders; also contains cheque and receipt_photo folders). These are REAL documents. If the variable is missing, STOP and say so (this run depends on them).
- tools\blindset (generator and scorer from T16), tools\precheck.py, tools\no_probe_names.py.
- docs\T17_OWNER_FINDINGS.md (OPTIONAL, written by the owner after testing T16 on staging by hand): the owner trusts what he sees, not scores. The owner may add findings WHILE the run is going: re-read this file at the START OF EVERY PHASE and again before Phase 7, and note in the progress file how many findings you have seen and handled. Every finding in it is TOP PRIORITY: in Phase 0 reproduce each one locally (find the probe file or build an equivalent invented page), write the CLASS of the fault, and fix it in the matching phase before anything else in that phase. A finding you cannot reproduce is reported as such, with what you tried. Findings are written as: document name, which download (Download Excel / Organized / As Printed), with or without template, cell or area, what is wrong, what it should say.

---

## PHASE 0 - Pre-flight and stock-taking
1. Check env var DOCAGENT_TESTDOCS exists and the folder has files; check the Gemini key is available through the settings loader (do not print it). If either is missing, write it in docs\T17_PROGRESS.md and STOP (no T17_ALL_DONE.txt).
2. Check commit f17d71f is HEAD or an ancestor of HEAD; create or check out the branch; record `git status`.
3. Re-run the full backend suite once; record every failure and every flaky test by name. Fix a failing T16 test only if the failure is caused by T16 code; list the rest.
4. Re-run the T16 dev and sealed scoring from cached answers; confirm the numbers in docs\t16_scorecard_final.md reproduce. If not, say so first.

## PHASE 1 - Make T16 safe to deploy
Goal: the owner can deploy the whole branch to staging without a surprise.
1. Pin the model: make the model an explicit, documented setting; the default must be the model that was measured (gemini-3.5-flash-lite) unless Phase 6 proves another better; keep the 404-fallback list working. Record in docs\DEPLOY_NOTES.md which environment variable to check in Railway and why (the configured gemini-2.5-flash is listed by Google with a shutdown date of October 16, 2026 and was answered by flash-lite).
2. Docker: try `docker build` of the backend image (Dockerfile.backend). If Docker is not available on this machine, say so, and instead: create a clean virtual environment from backend\requirements.txt, install it, import the app, run the OCR path on a 10-page scan, and record peak memory (RSS), cold-start seconds (first OCR call loads models), install size, and install time. Report the expected image size change. If RapidOCR or its runtime cannot be imported, the app must fall back to Tesseract without crashing (test it by forcing the import to fail); the first OCR call must not make a request time out.
3. Memory and cost on the hosting plan: report peak memory of the OCR path for a 10-page scan and for two scans at once (jobs run in threads); state clearly whether that fits in 1 GB and in 2 GB.
4. Run the browser checks (the template editor e2e specs) against a freshly started server built from the final code, not an old one. Fix what breaks.
5. Front end: add the smallest ESLint configuration that lets `npm run lint` run, only if it does not change application behaviour; otherwise leave and say so.
6. Run the T16 pre-check tool on a folder of 10 probe documents end to end; fix what breaks.
Gate: clean-environment install and import works; OCR falls back when forced; peak memory reported; e2e passes on a fresh server; full backend suite clean except named flaky tests.

## PHASE 2 - Real-document check (no hand labels needed)
The probes are real documents; we have no hand-labelled truth, so use two checks that need none.
1. NUMBER CONSERVATION on text-layer pages: every number printed on a page (from pdfplumber text) must appear in the output of each download (Template via a template made from the document's own fields where possible, No-template, Organized, As Printed), and every number in the output must appear in the text layer (GARBAGE check). Dropped numbers must be listed on the Layout check sheet. Print per document per download: printed, found, missing (flagged / unflagged), garbage.
2. SCAN CHECK on scanned probes and on probes rendered to images (render each text-layer probe page to a 150-200 DPI image with noise and slight rotation, and run it as a scan): the numbers read from the scan must equal the numbers in the text layer of the original. That gives scan ground truth from real documents. Report per download: wrong, garbage, missing, and whether each was flagged.
3. Write docs\t17_real_docs_report.md with the table and the 10 worst findings, each with its cause class.
4. Fix CLASSES of failure found (not documents). Add tests on invented pages.
Gate: report written; for every probe, GARBAGE = 0 in all downloads or the exact cause is listed.

## PHASE 3 - Scans: no garbage, no silent wrong (Organized, As Printed, Template, No-template)
T16 result on sealed scans: Organized 86.7% (5 wrong-unflagged, 7 garbage, 16 misplaced), As Printed 91.7% (5 and 7), Template scans 61.2% (mostly the long-list bug), No-template 98.2% (1 garbage).
1. Reproduce on the burned sealed scans (S8 and S6 scans) and find why the T16 reconciliation did not stop the garbage: which readings disagreed, which path wrote the cell, what the flag state was. Write the findings first.
2. Close the path for every download: a numeric cell from a machine-read page is written only if two independent readings agree, or it is written flagged with both readings. No download may write an OCR token that the second reader did not confirm without a flag. Check also: tokens that are not words, symbols read as digits ("$" read as "5"), digits read as letters, columns shifted by one, a ticked box.
3. Build a NEW scan set v2 (at least 24 pages, from at least 8 different generated documents plus the real probes) that is harder than T16's: phone-photo look (perspective, shadows, uneven light), fold lines and creases, stamps and handwriting-like ink over numbers, circled values, 100-150 DPI, JPEG compression, rotated 1-5 degrees, a hidden wrong text layer, a scan of a scan. Keep 12 of them sealed (read only in Phase 7).
4. Engine options to measure on the dev half (accuracy of numbers, garbage, seconds per page): the T16 default; the same with image pre-processing (deskew, contrast, upscaling) before RapidOCR; Tesseract best model if it can be downloaded (the sandbox could not); a model re-read of ONLY the cells where two readers disagree. Choose by numbers and keep speed in view; report seconds per page live (not cached).
Gate: on the dev half of v2: GARBAGE = 0 and WRONG-UNFLAGGED = 0 in all four downloads; accuracy reported per download; sealed half untouched.

## PHASE 4 - Template path: close the remaining gaps (main product)
1. The one remaining silent wrong value: a boxed tax form with the figures to the right of each box label (4 values under the wrong label, 3 now flagged). Find the CLASS (label to the right of or below its figure, box numbers) and fix it so the label check flags or corrects all; add tests on invented forms. Report on real boxed forms among the probes (W-2s, 1099s, 1098).
2. The header-only table template with several documents writes one block per document. Decide the behaviour with the rules: a template that is one table and has no fixed fields, run on several documents in one job, writes ONE continuous table with a "source document" column (and a page/line column) in the Download Excel. Keep the old behaviour for templates with fixed fields or several tables. State the rule in the editor in plain words and in the job summary. Add tests.
3. Long lists on several pages (names, addresses, no amounts), and tables that continue over pages: no rows lost; when a gate drops a row it must be flagged and counted. Check the max_tokens retry path (it doubled cost on long tables): choose page-at-a-time extraction for long lists so no answer is cut off, and measure cost per 100 pages before and after.
4. Template cells the document does not contain stay empty and are not flagged as errors; template labels that differ from the document's labels (synonyms) are matched; show the count "asked / filled / empty because absent / flagged" in the job summary (check that T16 did this; fix gaps).
5. Import check: re-run the 12 generated workbooks and add 6 more that look like real accountant files (multi-sheet with a summary sheet, formulas over a table, dates in DD/MM/YYYY, AED and USD formats, merged title rows, an Excel Table object). Round trip each.
Gate: boxed-form silent wrong = 0 on the v2 and real-form checks; template dev accuracy and cost per 100 pages reported before/after; import round trips pass.

## PHASE 5 - Fresh blind set v2 and the layout question
1. Build blind set v2: at least 48 documents, 6 per shape plus 6 other, generated with at least TWO different rendering methods (for example reportlab plus another PDF library or HTML-to-PDF) and layouts different from T16's, with real-world messiness: stray text, watermarks, footers, repeated headers, a total that does not add up on the printed page, empty fields, a field printed twice, numbers with unusual separators, negative formats, percentages, dates in several formats, currencies AED/USD/GBP/EUR. Include 6 real public forms with truth taken from their text layer and checked by hand-readable fields. Split once into dev and sealed (half and half); the scan set from Phase 3 is part of it.
2. Re-run the layout bake-off on v2 DEV (T16's bake-off was inconclusive: every method scored 99.9% on a set the rules were tuned on): rules only, model-planned layout, rules-then-model, and the best open-source parser from T16. Same scorer, live calls, ledger. Adopt a method for a shape only if it beats rules by 5 points on that shape without raising garbage and stays within 2x seconds per page. Write the result in docs\T16_BAKEOFF.md (new section "T17").
Gate: v2 built and split; bake-off table reported with live seconds per page and USD per 100 pages.

## PHASE 6 - Model check (small)
Compare the pinned model against `gemini-3.8-flash` (Google lists it among the models recommended for new projects) on the v2 DEV template and no-template paths only: accuracy, wrong-unflagged, seconds per page, USD per 100 pages (real prices from the pricing page). Do not switch the default unless it is better on accuracy by 3 points or more AND the cost stays within 2x; report either way. Do not use more than USD 1.00 on this phase.

## PHASE 7 - Final measurement and pilot-readiness fixes
1. Small fixes from docs\T16_APP_REVIEW.md, each with a test: (a) the cost page uses one fixed price for another model: use a per-model price table and the actual model name; show small sums correctly (not "$0.500¢"); (b) batch progress shows per-file state and how many are done; (c) a failed or locked file in a batch can be re-run alone without re-reading the whole job (only if it is small; if it is larger than about a day of work, describe it and stop); (d) add the "deploy freeze" warning in docs\DEPLOY_NOTES.md: running jobs live in one process and a deploy fails every running job.
2. Run the sealed half of v2 and the sealed scans of v2 ONCE. Write docs\t17_scorecard_final.md: T16-sealed (burned, regression only), v2 dev, v2 sealed (run once), real-document conservation report; per shape, per download, template vs no-template; WRONG-UNFLAGGED, GARBAGE, MISSING (flagged / unflagged), FALSE-FLAG, seconds per page (live), USD per 100 pages with the model actually used.
3. Full backend suite, frontend type-check, unit tests, e2e on a fresh server. Record results and flaky tests by name.

## PHASE 8 - Report
Write docs\T17_REPORT.md for the owner in plain, short language: what changed per phase and commit; what can be deployed and in what order; whether the branch is safe to deploy to staging (yes or no, and the exact conditions); the numbers on documents we did NOT tune on (v2 sealed and real-document conservation), stated without rounding up; the shapes still under 90%; what is not measured (live speed on a real server, real client documents, Tesseract best if still blocked); the settings and the Railway variables to check; the commands (PowerShell 5.1) to run the pre-check on a client folder; the rollback; and the decisions needed from the owner. Be blunt: say what would still embarrass us in front of a client. Update docs\DEPLOY_NOTES.md. Do not push. Create docs\T17_ALL_DONE.txt with the final commit hash and total Gemini cost from the ledger.
