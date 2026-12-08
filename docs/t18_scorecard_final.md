# Scorecard, run T18

**Believe the first table.** It is the first look at 36 invented documents nobody had tuned on (v3: 24 digital, 12 scans, 41 pages; 2026-12-08), before any fix.
Everything else was tuned on. No real client document was measured. Percentages are cut, not rounded up.

## First look at v3

| Download | All | Digital | Scans | Wrong, no colour | Garbage | Missing | Right but coloured |
|---|---|---|---|---|---|---|---|
| With a template | **99.5%** (2,672 of 2,684) | 99.9% | 97.6% | **10 figures, one scan** | 0 | 7 (1 not flagged) | 13 |
| Without a template | **98.0%** (2,662 of 2,714) | 98.3% | 97.0% | **10 figures, 2 files** | 0 | 45 (5 not flagged) | 131 |
| Organized | **98.5%** (2,664 of 2,702) | 98.4% | 99.1% | 0 figures | 3 | 9 | 20 |
| As Printed | **98.4%** (2,671 of 2,714) | 98.3% | 98.9% | 0 figures | 2 | 15 | 13 |

How to read it:
- **The wrong figures, with a template:** one scanned cash flow (WX5). The model slipped a line: five lines of amounts stood beside the wrong name, without colour. The file said "needs review".
- **Without a template:** the same scan (8 figures) and a pay slip with three small tables side by side (WS4-1, 2 figures under the wrong heading). Both files said NEEDS ATTENTION; the cells had no colour.
- The "wrong, no colour" column was put right by hand: the scorer said 13, 0, 1 and 0. Its 13 are the 5 names of WX5 and 4 total lines the page really prints as rows. Its 1 is a heading "Description" that Organized added (the Layout check says so). **It cannot see a figure in the wrong column of the right row**; only the faults it listed were looked at by hand, so there may be more.
- Two more cells each in Organized and As Printed: a right figure with its footnote letter, as text, no colour (`22,440.29 (b)`).
- Most of the 131 coloured cells without a template are names ("label inferred") on pages that print none.
- The scorer is wrong about 6 averages (63.8 counted missing, it is there; three downloads) and 28 cells of a two-line statement that the layouts copy as printed. Counted right: Organized 99.8%, As Printed 99.6%, without a template 98.3%.
- Of the 45 missing without a template, 6 are that scorer fault, 34 are announced (NEEDS ATTENTION, or two figures in one coloured cell) and 5 are silent: four row numbers and a company name. With a template the silent one is a company name.
- Dates under a heading like "Day" stay text in Download Excel (111 cells). 163 to 184 code numbers are numbers, not text (As Printed 91).

| Shape (3 documents each, S8: 12) | With template | Without | Organized | As Printed |
|---|---|---|---|---|
| S1 forms | 100% | 100% | 100% | 100% |
| S2 statements | 100% | 99.2% | 89.9% (counted right: 100%) | 89.9% (100%) |
| S3 financial statements | 98.9% | **88.6%** | 100% | 100% |
| S4 pay slips | 100% | 93.0% | 100% | 100% |
| S5 invoices, orders | 100% | 100% | 100% | 100% |
| S6 long lists | 100% | 99.9% | 100% | 100% |
| S7 letters | 100% | **57.6%** | 100% | **84.6%** (sentences are left out on purpose) |
| S8 scans | 97.6% | 97.0% | 99.1% | 98.9% |
| other | 100% | 96.2% (100%) | 96.2% (100%) | 96.2% (100%) |

Organized and As Printed as a job makes them, with its extraction attached. Without it: 98.5% and 98.4% too, but 92 right cells coloured instead of 20 and 13. So the third reader of phase 4 holds on unseen scans.

## The same documents after the fixes (v3 is burned now)

| | before | after |
|---|---|---|
| With a template: figures beside a wrong name with no colour | 10 | 0 (coloured red, not corrected) |
| Without a template, all | 98.0%, 45 missing | 98.6%, 31 missing |
| S7 without a template | 57.6% | 96.1% |
| Figures wrong without colour, without a template | 10 | 2 |

Fixed: (1) a scanned row whose figures the page prints beside another row's name is coloured; (2) without a template, a two-column table at the end of the document was never filled in; (3) a figure with a footnote mark in one cell of a scan is coloured.
(1) also found a slip in a v2 scan (VX17); (2) brought back lost tables in six v2 and probe documents.

## Against T17 (v2 set, tag t17live; another set, so only a rough comparison)

| v2, 39 sealed documents | T17 as reported | T17 counted right | now (burned) |
|---|---|---|---|
| With a template, right | 98.3% | 99.2% | 99.2% |
| ... wrong without a flag | 113 | 73 | 0 |
| ... right but flagged | 865 | 47 | 46 |
| Without a template, right | 97.4% | - | 98.6% |
| Organized / As Printed, right | 97.3% / 97.4% | - | 99.0% / 98.8% |

v2 dev with a template: 90.5% as reported; the scorer was wrong. Now 2,962 of 2,962.
The ten labelled documents: 98.7% with a template, 97.5% without (T17: 95.4%, November: 98.2%); 0 invented.

## Importing a filled file as a template

| set | labels kept | values left as typed | tables right / wrong / missing |
|---|---|---|---|
| v2, 54 files (tuned on) | 494 of 495, 99.8% | 0 of 2,944 | 43 / 1 / 0 |
| **v3, 24 files, first look** | **226 of 231, 97.8%** | **12 of 1,374** | **20 / 0 / 7** |

- The 12 are 11 line names ("Pension", "Federal levy") and "Totals". No figure, name of a person or bank, or account number.
- The 7 missing are tables of two columns with two or three lines (a fee and its amount). They are read as labels with values: lines the next document has under other names are not filled in.
- Other downloads as the import, v3: Download Excel without a template 89.1% of labels, 11 values kept; Organized 97.3%, 9; As Printed 93.6%, 5. Two person's names were among them.
- **So phase 1's gate (98%, 0 values) is passed on the set it was tuned on, and just missed on new files.**

## Speed and memory (phase 3; Docker, 2 CPUs, 10-page scans, stub model)

| test | before: time, peak memory | now: time, peak memory |
|---|---|---|
| 1 scan, 2 GB | 119 s, 620 MB | 119 s, 680 MB |
| 2 scans, 2 GB | 211 s, 785 MB | 242 s, 694 MB |
| 10 scans, 2 GB: all done | 2,250 s, 1,834 MB | 1,105 s, 778 MB |
| 10 scans, 2 GB: first job done | 1,619 s | 272 s |
| 10 scans, 1 GB | server killed, all 10 lost | 1,112 s, 776 MB, none failed |

Seconds a page with the live model, on this PC (v3), without the 5.0 s a scan page takes for Organized / As Printed: with a template 5.9 digital, 11.6 scan; without 7.1 digital, about 13 scan (8.3 measured, with the page already read for the run before it).
Cost (gemini-3.5-flash-lite, the model the API reports): **USD 0.53 per 100 pages with a template, 0.73 without** (41 pages).

## Golden comparison (does anything change that should not?)

| phase | workbooks that differ | why |
|---|---|---|
| 1, 2 | 0 of 452 | import and editor only |
| 1B | 36 of 452 | named in docs/t18_template_audit.md |
| **3 (speed, memory)** | **0 of 452** | rule A holds (on Windows; the Linux image was not compared) |
| 4 | scans, and the Legend of digital files | docs/t18_scan_findings.md |
| 5 | 31 of 460 | docs/T18_PROGRESS.md |
| 6 | 23 of 460, 7 documents | the fixes above; listed in docs/T18_PROGRESS.md |

## Raw score of the first look (the scorer rounds)

| split | output | shape | docs | values | accuracy | WRONG-UNFLAGGED | WRONG-FLAGGED | MISSING (unflagged) | GARBAGE | misplaced | FALSE-FLAG | amb. date flags | formatting | s/page |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sealed | as_printed | ALL | 36 | 2714 | 98.4% | 0 | 2 | 15 (0) | 2 | 28 | 13 | 0 | id_number 91; bold 205/236 | 1.7 |
| sealed | as_printed | ALL native | 24 | 2246 | 98.3% | 0 | 0 | 10 (0) | 0 | 28 | 3 | 0 | id_number 90; bold 153/153 | 0.3 |
| sealed | as_printed | ALL scan | 12 | 468 | 98.9% | 0 | 2 | 5 (0) | 2 | 0 | 10 | 0 | id_number 1; bold 52/83 | 5.0 |
| sealed | as_printed | S1 | 3 | 26 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 7/7 | 0.3 |
| sealed | as_printed | S2 | 3 | 279 | 90.0% | 0 | 0 | 0 (0) | 0 | 28 | 2 | 0 | ; bold 19/19 | 0.4 |
| sealed | as_printed | S3 | 3 | 106 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 1 | 0 | ; bold 24/24 | 0.2 |
| sealed | as_printed | S4 | 3 | 86 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | id_number 2; bold 29/29 | 0.2 |
| sealed | as_printed | S5 | 3 | 100 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 21/21 | 0.2 |
| sealed | as_printed | S6 | 3 | 1464 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | id_number 88; bold 26/26 | 0.6 |
| sealed | as_printed | S7 | 3 | 26 | 84.6% | 0 | 0 | 4 (0) | 0 | 0 | 0 | 0 | ; bold 7/7 | 0.1 |
| sealed | as_printed | S8 | 12 | 468 | 98.9% | 0 | 2 | 5 (0) | 2 | 0 | 10 | 0 | id_number 1; bold 52/83 | 5.0 |
| sealed | as_printed | other | 3 | 159 | 96.2% | 0 | 0 | 6 (0) | 0 | 0 | 0 | 0 | ; bold 20/20 | 0.2 |
| sealed | notemplate | ALL | 36 | 2714 | 98.1% | 0 | 0 | 45 (0) | 0 | 7 | 131 | 0 | date_text 111, id_number 184 | 7.5 |
| sealed | notemplate | ALL native | 24 | 2246 | 98.3% | 0 | 0 | 37 (0) | 0 | 1 | 84 | 0 | date_text 63, id_number 182 | 7.1 |
| sealed | notemplate | ALL scan | 12 | 468 | 97.0% | 0 | 0 | 8 (0) | 0 | 6 | 47 | 0 | date_text 48, id_number 2 | 8.3 |
| sealed | notemplate | S1 | 3 | 26 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 16 | 0 |  | 4.7 |
| sealed | notemplate | S2 | 3 | 279 | 99.3% | 0 | 0 | 2 (0) | 0 | 0 | 7 | 0 | date_text 44 | 8.7 |
| sealed | notemplate | S3 | 3 | 106 | 88.7% | 0 | 0 | 12 (0) | 0 | 0 | 18 | 0 |  | 5.7 |
| sealed | notemplate | S4 | 3 | 86 | 93.0% | 0 | 0 | 6 (0) | 0 | 0 | 7 | 0 | date_text 1, id_number 2 | 5.3 |
| sealed | notemplate | S5 | 3 | 100 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 12 | 0 | date_text 3 | 5.6 |
| sealed | notemplate | S6 | 3 | 1464 | 99.9% | 0 | 0 | 1 (0) | 0 | 0 | 3 | 0 | id_number 180 | 11.2 |
| sealed | notemplate | S7 | 3 | 26 | 57.7% | 0 | 0 | 10 (0) | 0 | 1 | 21 | 0 |  | 4.1 |
| sealed | notemplate | S8 | 12 | 468 | 97.0% | 0 | 0 | 8 (0) | 0 | 6 | 47 | 0 | date_text 48, id_number 2 | 8.3 |
| sealed | notemplate | other | 3 | 159 | 96.2% | 0 | 0 | 6 (0) | 0 | 0 | 0 | 0 | date_text 15 | 5.1 |
| sealed | regular | ALL | 36 | 2702 | 98.6% | 1 | 2 | 9 (0) | 3 | 29 | 20 | 0 | id_number 163; bold 233/238 | 1.7 |
| sealed | regular | ALL native | 24 | 2237 | 98.5% | 1 | 0 | 6 (0) | 1 | 28 | 9 | 0 | id_number 162; bold 157/157 | 0.3 |
| sealed | regular | ALL scan | 12 | 465 | 99.1% | 0 | 2 | 3 (0) | 2 | 1 | 11 | 0 | id_number 1; bold 76/81 | 5.0 |
| sealed | regular | S1 | 3 | 26 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 7/7 | 0.3 |
| sealed | regular | S2 | 3 | 279 | 90.0% | 0 | 0 | 0 (0) | 0 | 28 | 2 | 0 | ; bold 19/19 | 0.4 |
| sealed | regular | S3 | 3 | 106 | 100.0% | 1 | 0 | 0 (0) | 1 | 0 | 1 | 0 | ; bold 24/24 | 0.2 |
| sealed | regular | S4 | 3 | 86 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | id_number 2; bold 29/29 | 0.2 |
| sealed | regular | S5 | 3 | 100 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 6 | 0 | ; bold 19/19 | 0.2 |
| sealed | regular | S6 | 3 | 1464 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | id_number 160; bold 32/32 | 0.7 |
| sealed | regular | S7 | 3 | 17 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 7/7 | 0.1 |
| sealed | regular | S8 | 12 | 465 | 99.1% | 0 | 2 | 3 (0) | 2 | 1 | 11 | 0 | id_number 1; bold 76/81 | 5.0 |
| sealed | regular | other | 3 | 159 | 96.2% | 0 | 0 | 6 (0) | 0 | 0 | 0 | 0 | ; bold 20/20 | 0.2 |
| sealed | template | ALL | 36 | 2684 | 99.6% | 13 | 0 | 7 (1) | 0 | 0 | 13 | 0 |  | 7.6 |
| sealed | template | ALL native | 24 | 2224 | 100.0% | 8 | 0 | 1 (1) | 0 | 0 | 5 | 0 |  | 5.9 |
| sealed | template | ALL scan | 12 | 460 | 97.6% | 5 | 0 | 6 (0) | 0 | 0 | 8 | 0 |  | 11.6 |
| sealed | template | S1 | 3 | 26 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 3 | 0 |  | 4.1 |
| sealed | template | S2 | 3 | 279 | 100.0% | 2 | 0 | 0 (0) | 0 | 0 | 2 | 0 |  | 7.4 |
| sealed | template | S3 | 3 | 95 | 98.9% | 0 | 0 | 1 (1) | 0 | 0 | 0 | 0 |  | 4.7 |
| sealed | template | S4 | 3 | 86 | 100.0% | 6 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 4.6 |
| sealed | template | S5 | 3 | 93 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 4.4 |
| sealed | template | S6 | 3 | 1462 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 9.2 |
| sealed | template | S7 | 3 | 26 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 3.0 |
| sealed | template | S8 | 12 | 460 | 97.6% | 5 | 0 | 6 (0) | 0 | 0 | 8 | 0 |  | 11.6 |
| sealed | template | other | 3 | 157 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 4.3 |

## Tests
Backend: 400 files, 7,168 passed, 0 failed, 64 skipped, 19 known faults (the suite tool prints 7,153; `test_external_tools`, 15, was run alone). No flaky test in this run; in phase 5 two of `test_multi_cheque` timed out on a busy machine.
Frontend: type-check clean, 123 of 123. Browser on a fresh server: 22 of 22.
