# Run T17: report for the owner

Branch `t17/verify-and-close`. Nothing was pushed, merged or deployed. Gemini: USD 0.70 of 4.00.

## Safe for staging? Yes, on three conditions. For a paying client? Not yet.
1. **Top up Gemini** at https://ai.studio/projects. Since 2026-12-07 every call from the key used here answers "credits are depleted". If production uses the same Google project, **client jobs are failing now**.
2. Give the server **2 GB** of memory.
3. After the top-up, run the measurements below that this run could not. They decide about the client.

## The numbers on documents we did not tune on
39 new documents, read once. Details: docs/t17_scorecard_final.md.

| Download | All | Digital | Hard scans |
|---|---|---|---|
| Organized | **97.3%** | 99.4% | **87.7%** |
| As Printed | **97.4%** | 99.6% | **87.5%** |
| With a template (the main product) | **not measured** | | |
| Without a template | **not measured** | | |

Real public documents: 30 digital files with 1,912 figures, no invented figure without a flag (Organized, As Printed).
15 pictures with 828 figures: one wrong figure without a flag.

**"Never wrong without a flag" is still not met.** On the 39: on scans, 4 wrong cells in each download, three of them words
and one a small figure. In Organized, one digital file had two figures joined into a false date; that is fixed.
No money figure was found wrong without a flag on the 39.

## What would still embarrass us in front of a client
- **Bad scans.** A copy of a copy, a fax, a poor photo: a third of the values missing or wrong. Most are flagged, so the sheet is full of colour. Ask clients for digital files.
- **Right values flagged on scans**: about 85 on 12 scans. People stop reading flags.
- **Without a template**, statements lost rows: in one real case 37 of 48 transactions. It said "needs attention". Two causes are fixed, but the fix was never run live.
- A pay slip with a block of labels beside two tables, and a profit and loss sheet: headings or columns shifted in Organized. Not fixed.
- The ten labelled documents without a template: 95.4%, where the November report said 98.2%. The loss is older than T17; nobody has looked into it.

## Phases
| Phase | Commit | What changed | Result |
|---|---|---|---|
| 0-1 | c95f5e2, 816b7f1 | Model fixed to the measured one; scans use less memory (1.8 to 0.75 GB); plain message when Google is down | Done |
| 2 | 1b5050d | Real documents checked; a table described twice no longer loses rows | Layouts done; model paths **failed** (no credit) |
| 3 | 0b238ce | Scans: a second reader for every figure in Organized and As Printed | **Failed**: two of four downloads could not be run |
| 4 | ca96168 | Templates: one continuous table, boxed forms, long lists | Done on what could be run |
| 5 | 2e9a4d2 | New test set; layout comparison: ours stays (99.5%, Docling 89.3%) | Model methods **failed** (no credit) |
| 6 | - | gemini-3.8-flash comparison | **Failed**, not run (no credit) |
| 7 | 4c241d0, 8f4b32a | Real cost per document; state of each file in a batch; a quick Save in the template editor was refused | Layouts measured; model paths **failed** |

The commits depend on each other: deploy all of them together, backend first, then frontend.
Re-running one failed file alone was not built: failed files are not kept with what a re-run needs, and it is more than a small change.

## Not measured
- Both model paths on unseen documents; all scans through the model; gemini-3.8-flash.
- Live seconds per page. Cost, from 19 pages: USD 0.55 per 100 pages with a template.
- Real client documents. Tesseract's "best" model (download refused here).

Shapes under 90% on unseen documents: hard scans, both downloads. For the model paths: unknown.

## Tests
Backend: 391 files, 0 failed: 7,024 passed in the last full run, plus the 15 of `test_external_tools`, whose count that run lost to a message at exit (passed twice alone). 64 skipped, 19 known faults. The run before it had 3 failures (`test_dates`), from a change of ours; fixed.
Frontend: type-check clean, 117 of 117. Browser, fresh server: 19 of 19.

## Settings to check in Railway
`GEMINI_MODEL` (remove it or set `gemini-3.5-flash-lite`), `SCAN_READ_AT_EXTRACTION` (true), `OCR_ENGINE` (auto),
`OCR_WARMUP` (true), `OCR_THREADS` (0). No database change. **Never deploy while a job runs: it fails.**

## Check a client's documents first (PowerShell; needs the credit)
```powershell
Set-Location E:\docagent-integration
backend\.venv\Scripts\python.exe tools\precheck.py --folder "C:\client\samples" --max-usd 0.50
```

## Rollback
Before the deploy, write down the commit Railway and Vercel run now (our copy of `main` is at 066947a, 15 October); to go back, redeploy it. Nothing to undo in the database.

## Finish the measurement (after the top-up; under USD 1.50 by our estimate)
The sealed documents' answers with the model were never read, but their layouts were, and one fault of theirs was fixed. Say so next to the number.
```powershell
Set-Location E:\docagent-integration
backend\.venv\Scripts\python.exe tools\blindset\run.py --tag t17live --set blindset_v2 --paths template,notemplate
backend\.venv\Scripts\python.exe tools\blindset\score.py --tag t17live --set blindset_v2
```

## Decisions needed from you
1. Top up Gemini. Is it the same Google project as production?
2. Deploy to staging? We advise yes, once it is topped up.
3. 10-20 real client documents: still the only way to know the pilot's accuracy.
4. Tell the first clients "digital files only"? We advise yes.
