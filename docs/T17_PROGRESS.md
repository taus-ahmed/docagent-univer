# RUN T17 progress

Owner findings (docs/T17_OWNER_FINDINGS.md): the file did not exist at the start of phase 0 (0 seen, 0 handled).

## PHASE 0 - pre-flight
- Branch `t17/verify-and-close`, HEAD f88b40a at the start (f17d71f is an ancestor). DOCAGENT_TESTDOCS present (105 files); Gemini key present.
- `git status` at the start: M tests/reports/latest*; untracked: docs/RUN_T17_PROMPT.md, t15_loop.ps1, t15_outputs/, a stray `t11_gate.py --ids ...` file, tests/reports/latest-notemplate-incomplete.json.
- Backend suite (384 files): 6966 passed, 64 skipped, 19 xfailed, 0 failed. No flaky test seen.
- T16 scores replayed from the cache (186 hits, 0 live): every number of the last column of docs/t16_scorecard_final.md reproduces (dev 99.9/99.5/99.9/99.9; sealed after the fixes 99.7/99.3/94.4/94.3).
- Prices: Google's page (read 2026-12-07) lists gemini-3.5-flash-lite at 0.30 / 2.50 USD per million, the same as 2.5-flash was; gemini-2.5-flash is routed to gemini-3.5-flash-lite since December 1, 2026 (the prompt said October 16). So T16's ledger was right by luck.
- **PHASE 0: DONE**

## !! BLOCKER found 2026-12-07 18:54: the Gemini account has no prepaid credit left
Every call answers HTTP 402 "prepayment credits are depleted" (all models). Spent by this run: USD 0.49 of 4.00.
**Owner: top up at https://ai.studio/projects. If production or staging uses the same Google project, client jobs fail too.**
Work that needs no model call goes on. NOT measured until it is topped up: live accuracy on v2, the rest of the real documents, the bake-off's model methods, the model check.
Failed stand-in results of the real-document run (local_docs/t17_real) must be run again with --force.

## PHASE 1 - safe to deploy
- The model is a setting with the measured default `gemini-3.5-flash-lite`; DEPLOY_NOTES says which Railway variable wins.
- Docker image builds (1.56 GB, site-packages 696 MB), tools/verify_image: all passed. RapidOCR forced to fail: Tesseract reads, nothing crashes. The models load at boot on a thread (6 s), so no request waits.
- 10-page scan in a container with 2 CPUs: T16 173 s reading + 83 s layout, peak 1.8 GB; now 112 s + 81 s, peak 0.75 GB. Two scans at once: 1.06 GB. **One scan fits in 1 GB; two at once need 2 GB.**
- Found: T16 ran the OCR inside the download request, or (with STRUCTURE_OCR_AT_EXTRACTION) never ran the second reading at all. The job now does both.
- `npm run lint` runs. Pre-check on 10 probes end to end: worked (USD 0.17). Editor e2e on a fresh stack: 19 of 19.
- Suite (385 files): 6975 passed, 1 failed (test_t1_perception_store: counted the cache's entries; the test was fixed). No flaky test.
- Owner findings: file does not exist (0 seen).
- **PHASE 1: DONE**

## PHASE 2 - real documents
- docs/t17_real_docs_report.md. 35 real documents and pictures of 16. Organized and As Printed, digital: invented and not flagged 0. Pictures: one wrong figure not flagged (both readers read it wrong).
- Found and fixed: rows lost when the model describes one table twice (37 of 48 rows of a bank statement); a dated table over two pages that ends in undated lines; a comma read as a point on a scan; labels torn from their figures in a ruled box.
- Template / no-template on most real documents: NOT MEASURED (Gemini 402).
- **PHASE 2: DONE for Organized and As Printed (the gate allows a listed cause). Model paths: FAILED, not measured.**

## PHASE 3 - scans
- Why T16's check let garbage through: the two-reader check ran on the template path; Organized and As Printed wrote the first reader's words, with a second reading only where that reader was unsure of itself. Now every figure of a machine-read page needs a second reader or is flagged, in those downloads too.
- T16's burned sealed scans: Organized 86.7% -> 99.5%, As Printed 91.7% -> 98.8%; wrong and not flagged 5 and 5 -> 0 and 0. Burned: regression only.
- v2 dev scans (12): Organized 98.0%, As Printed 97.7%; wrong and not flagged 0; garbage 8 each, all flagged; 62 right cells flagged.
- OCR options (figures right, of 662 v2 / 914 T16 / 523 real / 64 poor pay slip): today's 647/910/500/39; larger picture 645/907/502/36; contrast 647/908/508/38; sharpened 646/904/503/32; Tesseract 532/859/430/20. Today's kept. Seconds a page on this PC 8-14, under load. Tesseract "best": not measured (download refused). Model re-read of doubtful cells: not measured (402).
- **PHASE 3: FAILED. The gate wants all four downloads; two pass on silent wrong values (garbage is written but always flagged), template and no-template scans were never run on v2 (402).**

## PHASE 4 - templates
- Boxed forms: one printed value under two labels, box numbers, label under its line: flagged or placed right. Real forms: see phase 2.
- One-table templates write one continuous table with the source document beside each row. Said in the editor and the job summary.
- Long lists: room in the answer for every printed line, so it is not cut off and paid for twice. A 3-page list of 475 values: one call, all right.
- Summary shows asked / filled / empty because absent / flagged. Import: the 12 workbooks and 6 new ones round trip.
- v2 dev, template, the 16 digital documents answered: all 1,147 values right, wrong and not flagged 0. USD 0.55 per 100 pages (19 pages; T16: 0.64 over 45 pages, other documents).
- T16 burned sealed, template: 72.3% -> 99.7%. Wrong and not flagged 4 -> 0.
- **PHASE 4: DONE on what could be run. Boxed forms with the model on new real forms: not measured (402).**

## PHASE 5 - blind set v2 and the layout question
- 78 documents (72 invented with two renderers, 6 real public forms), half sealed, sealed half not opened. The six real forms were met by earlier runs: they are not unseen.
- Dev, rules only: Organized 92.3% -> 99.5%, As Printed 99.2% -> 99.2%. Docling 89.3%. docs/T16_BAKEOFF.md, section T17.
- **PHASE 5: DONE except the model-planned methods: FAILED, not measured (402).**

## PHASE 6 - model check
- gemini-3.8-flash: FAILED, not measured. Every call answers 402 (checked several times until 21:31).

Owner findings: the file did not exist at the start of any of these phases (0 seen).
Suite before the last fixes (390 files): 7,016 passed, 0 failed. It runs again in phase 7.

## PHASE 7 - final measurement and pilot fixes
- Cost per document by the model that answered; state of each file of a batch; deploy freeze in DEPLOY_NOTES. Re-run of one failed file: not built (not small), described in the report.
- v2 sealed, read once: Organized 97.3%, As Printed 97.4% (digital 99.4 / 99.6, hard scans 87.7 / 87.5). docs/t17_scorecard_final.md.
- Fixed after it: two neighbouring figures read as a date; a total's label that joined two columns. Fixed from the browser tests: a quick Save refused.
- Suite: 391 files, 0 failed. Frontend type-check clean, 117 unit tests, browser 19 of 19 on a fresh server.
- Owner findings: no file (0 seen) at the start of phase 7 and at its end.
- **PHASE 7: DONE for Organized and As Printed. Template and no-template on the sealed half: FAILED, not measured (Gemini 402, last tried at the end of phase 7).**

## PHASE 8 - report
- docs/T17_REPORT.md, docs/DEPLOY_NOTES.md. **PHASE 8: DONE**
