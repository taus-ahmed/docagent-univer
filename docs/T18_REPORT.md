# Run T18: report for the owner

Branch `t18/import-and-safe-speed`. Nothing was pushed, merged or deployed. Gemini: USD 2.05 of 3.00.

## Ready? Staging: yes. A paying client: digital files with a template, with a person checking. Scans: not without checking every row.

## The numbers on documents we did not tune on
36 new invented documents (12 of them scans), read once, before any fix. Details: docs/t18_scorecard_final.md.

| Download | All | Digital | Scans | Figures wrong with no colour |
|---|---|---|---|---|
| With a template (the main product) | **99.5%** | 99.9% | 97.6% | **10, on one scan** |
| Without a template | **98.0%** | 98.3% | 97.0% | **10, in two files** |
| Organized | **98.5%** | 98.4% | 99.1% | 0 found |
| As Printed | **98.4%** | 98.3% | 98.9% | 0 found |

**"Never wrong without a flag" was not met at first look.** On one scanned cash flow the model slipped a line: amounts stood beside the wrong names, uncoloured. Such rows now turn red; the figures are not corrected. That is proved on two scans and by tests, not on new documents.
Our scorer cannot see a figure in the wrong column of the right row; what it listed was checked by hand, the rest was not.

## What you will see when you import a filled Excel file
- Labels, headings, formulas, formats and colours stay. Data is emptied. A repeating block becomes one grey example row, also when a record takes two to four rows.
- A banner: "Your file had data in it. I kept the labels and headings and emptied N cells that looked like data", with Show them, Undo, "Keep as typed" for one cell, and a switch for the whole file.
- A super-admin is asked which client. Warnings are in plain words, beside the cell.
- Test: import a filled file, save, run another document: 0 old values in the result.
- **On new files it is not perfect:** 226 of 231 labels kept (97.8%), 12 of 1,374 values left as typed. All 12 are line names ("Pension") and "Totals"; no figure, person or account. Small two-column tables (2 or 3 lines) are taken for labels with values: 7 of 28 tables. **Look at the sheet before saving.**

## What would still embarrass us in front of a client
1. **Scanned statements without a template.** Rows can slip or fall out. It is said, but the sheet is wrong.
2. **Cash flows and budgets without a template: 88.6%.** Two-column totals end up in one cell or half missing (flagged).
3. **Three small tables side by side without a template** (pay slips): two figures stood under the wrong heading, without colour. Not fixed.
4. **Too much yellow without a template**: 131 right cells coloured on 36 documents, mostly "label inferred" on pages with no labels.
5. Misread WORDS on scans when both readers misread alike. No colour. On one very bad scan, two misread labels lost their colour through a fix of this phase.
6. Dates under a heading like "Day" stay text; code numbers in lists become numbers.
7. A collage page with text over text (one brokerage statement): totals missing, no flag found.

With a template on digital files: no wrong figure found, and one company name missing without a flag.

## Phases

| Phase | Commit | What changed | Gate |
|---|---|---|---|
| 0 | fd46912 | Snapshot of 452 downloads to compare with; the sealed set | passed |
| 1 | 073be86 | A filled file is imported as its shape | passed on its own set; just missed on new files (above) |
| 1B | 2096a49 | The bad T17 template numbers were mostly the scorer's. Ours: lost rows with no word, lists over pages split | passed |
| 2 | e53bdaa | Nothing old stays in an imported template; what to check is said beside the cell | passed |
| 3 | 6989a09 | Scans are read in a process of their own; waits are shown; Google's refusals are waited out | passed |
| 4 | 7e3850f | The extraction checks the scans; numbers prove themselves; fewer false colours | passed |
| 5 | d7602e6 | Rows over page breaks, names, side-by-side layouts | passed; the ten documents are at 97.5%, not back at 98.2% |
| 6 | "run-t18 P6" | This measurement; three faults it showed | done |

Your 17 findings: all handled. On your own pay slip scan some misread words remain, coloured.

## Proof that phase 3 changed no output
All 452 downloads (90,449 cells: values, colours, comments, sheets) were made again after phase 3: **0 differences.** On Windows; the Linux image was not compared.
Ten 10-page scans at once: before 1.83 GB and 37 minutes, and in 1 GB the server was killed and all ten lost. Now 0.78 GB and 18 minutes in either, none failed. The first one is ready after 4.5 minutes, not 27. Two at once are 15% slower.

## Time and cost
With a template 6 seconds a page digital, 12 scan; without 7 and about 13; plus 5 for a scan's layouts. Measured on this PC, not on Railway.
USD 0.53 per 100 pages with a template, 0.73 without (gemini-3.5-flash-lite).

## Not measured
Real client documents; this code on Railway; large or long files under load; Download Excel of phase 6's fixes on new documents (v3 is used up); more than one server.

## Tests
Backend 7,168 passed, 0 failed. Frontend: type-check clean, 123 of 123. Browser, fresh server: 22 of 22.

## Railway: check before the deploy
- **`OCR_WORKERS`: remove it, or set 1.** It now says how many scans are read at once, about 0.6 GB each.
- Memory: 2 GB (1 GB held in the test, with little room). `GEMINI_MODEL`: remove it or `gemini-3.5-flash-lite`. Gemini credit.
- New, leave unset: `SCAN_PROCESS`, `SCAN_MEMORY_LIMIT_MB`, `OUTAGE_TRIES`. Emergency switch without a deploy: `SCAN_PROCESS=false`.
- No database change.

## Deploy and rollback
1. Write down the commits Railway and Vercel run now.
2. **Look at the admin page: no job may be running. A deploy or a restart fails every running job.**
3. Backend first, then frontend. All T18 commits together (they stand on T16 and T17).
4. Rollback: redeploy the commits you wrote down. Nothing to undo in the database. Templates imported from filled files under T18 may then fill fewer cells: import them again.

## Decisions needed from you
1. Deploy to staging? We advise yes.
2. First clients: digital files with a template only? We advise yes. It is the one path with no wrong figure found on new documents.
3. 10 to 20 real client documents. Every number here is from invented or public ones.
4. Start T19 (several servers)? One server reads about ten 10-page scans in 18 minutes, one page at a time. If you expect more at once, yes; otherwise wait.
