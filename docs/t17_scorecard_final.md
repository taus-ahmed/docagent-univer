# Scorecard, run T17

**Believe the v2 sealed numbers and the real documents. The rest was tuned on.**
**With a template and without: there is no unseen number.** The Gemini credit ran out (HTTP 402).

## Documents we had not seen (v2 sealed, read once, 2026-12-07)

| Download | All 39 | Digital (27) | Hard scans (12) | Values |
|---|---|---|---|---|
| Organized | **97.3%** | 99.4% | **87.7%** | 2,255 |
| As Printed | **97.4%** | 99.6% | **87.5%** | 2,267 |
| With a template | not measured | not measured | not measured | |
| Without a template | not measured | not measured | not measured | |

T16's unseen set gave Organized 92.4% (scans 86.7%) and As Printed 94.3% (scans 91.7%). The sets differ: v2's scans are harder.

Not flagged but wrong, as counted: Organized 13, As Printed 16. Looked at afterwards:
- 8 and 10 are on one real tax form: names and addresses really printed there. The answer file did not list them. 1 and 2 more on that form are tick marks, one of them written twice: ours.
- **4 in each, on scans, are ours:** words misread ("Amuunt", "4om"), a heading, and one figure: "10 pts" written as "Lo pts".
- **1 more, which the scorer does not see:** in Organized, "30" and "1.0907" from neighbouring columns became a date. A bad one. Fixed afterwards.
- No figure in a money column was found wrong without a flag.

Of the 45 and 47 wrong but flagged and the 41 and 43 missing scan values, nearly all come from two documents that are scans of a scan.
84 and 85 right cells on scans are flagged for nothing. 75 ID numbers of one kind are written as numbers, not text.
Six values counted missing on one digital file (percentages) are in the sheet; the scorer does not see them. On the same file the column headings stand one column left of their figures: a real fault, not fixed.
The three real forms in this half were met by earlier runs; they are not unseen.

Once the date fault was fixed, the same documents give Organized 97.5% and As Printed 97.4%: no longer a fair test.

| split | output | shape | docs | values | accuracy | WRONG-UNFLAGGED | WRONG-FLAGGED | MISSING (unflagged) | GARBAGE | misplaced | FALSE-FLAG | amb. date flags | formatting | s/page |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sealed | as_printed | ALL | 39 | 2267 | 97.4% | 16 | 47 | 49 (0) | 63 | 9 | 85 | 0 | date_text 2, id_number 75; bold 194/237 | 1.9 |
| sealed | as_printed | ALL native | 27 | 1867 | 99.6% | 12 | 0 | 6 (0) | 12 | 2 | 0 | 0 | date_text 1, id_number 75; bold 159/160 | 0.3 |
| sealed | as_printed | ALL scan | 12 | 400 | 87.5% | 4 | 47 | 43 (0) | 51 | 7 | 85 | 0 | date_text 1; bold 35/77 | 6.2 |
| sealed | as_printed | S1 | 3 | 26 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 4/4 | 0.2 |
| sealed | as_printed | S2 | 3 | 238 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 20/20 | 0.4 |
| sealed | as_printed | S3 | 3 | 91 | 93.4% | 0 | 0 | 6 (0) | 0 | 0 | 0 | 0 | ; bold 20/20 | 0.2 |
| sealed | as_printed | S4 | 3 | 78 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 24/24 | 0.1 |
| sealed | as_printed | S5 | 3 | 113 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 24/25 | 0.2 |
| sealed | as_printed | S6 | 3 | 1121 | 99.9% | 0 | 0 | 0 (0) | 0 | 1 | 0 | 0 | id_number 75; bold 42/42 | 0.5 |
| sealed | as_printed | S7 | 3 | 23 | 95.7% | 0 | 0 | 0 (0) | 0 | 1 | 0 | 0 | date_text 1; bold 6/6 | 0.1 |
| sealed | as_printed | S8 | 12 | 400 | 87.5% | 4 | 47 | 43 (0) | 51 | 7 | 85 | 0 | date_text 1; bold 35/77 | 6.2 |
| sealed | as_printed | other | 3 | 106 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 19/19 | 0.1 |
| sealed | as_printed | real | 3 | 71 | 100.0% | 12 | 0 | 0 (0) | 12 | 0 | 0 | 0 |  | 0.5 |
| sealed | regular | ALL | 39 | 2255 | 97.3% | 13 | 45 | 50 (0) | 58 | 10 | 84 | 0 | id_number 75; bold 210/233 | 2.7 |
| sealed | regular | ALL native | 27 | 1858 | 99.4% | 9 | 0 | 9 (0) | 9 | 2 | 0 | 0 | id_number 75; bold 153/153 | 0.3 |
| sealed | regular | ALL scan | 12 | 397 | 87.7% | 4 | 45 | 41 (0) | 49 | 8 | 84 | 0 | ; bold 57/80 | 9.0 |
| sealed | regular | S1 | 3 | 26 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 4/4 | 0.3 |
| sealed | regular | S2 | 3 | 238 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 23/23 | 0.5 |
| sealed | regular | S3 | 3 | 91 | 93.4% | 0 | 0 | 6 (0) | 0 | 0 | 0 | 0 | ; bold 20/20 | 0.2 |
| sealed | regular | S4 | 3 | 78 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 24/24 | 0.1 |
| sealed | regular | S5 | 3 | 113 | 96.5% | 0 | 0 | 3 (0) | 0 | 1 | 0 | 0 | ; bold 23/23 | 0.2 |
| sealed | regular | S6 | 3 | 1121 | 99.9% | 0 | 0 | 0 (0) | 0 | 1 | 0 | 0 | id_number 75; bold 38/38 | 0.5 |
| sealed | regular | S7 | 3 | 14 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 6/6 | 0.1 |
| sealed | regular | S8 | 12 | 397 | 87.7% | 4 | 45 | 41 (0) | 49 | 8 | 84 | 0 | ; bold 57/80 | 9.0 |
| sealed | regular | other | 3 | 106 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 15/15 | 0.1 |
| sealed | regular | real | 3 | 71 | 100.0% | 9 | 0 | 0 (0) | 9 | 0 | 0 | 0 |  | 0.4 |

## Real documents (docs/t17_real_docs_report.md)
30 digital files, 1,912 figures: none invented without a flag, in either download. 15 pictures, 828 figures: one wrong without a flag.

## v2 development half (tuned on)
Template: 16 of the 39 documents, all digital: 1,147 of 1,147 values right, none silently wrong.
Without a template: 15 of them, 674 of 700 right (96.3%), none silently wrong. No scans. The table counts a 16th, which was never answered.

| split | output | shape | docs | values | accuracy | WRONG-UNFLAGGED | WRONG-FLAGGED | MISSING (unflagged) | GARBAGE | misplaced | FALSE-FLAG | amb. date flags | formatting | s/page |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dev | notemplate | ALL | 16 | 1176 | 57.3% | 0 | 0 | 491 (0) | 0 | 11 | 54 | 0 | date_text 3 | 1.0 |
| dev | notemplate | ALL native | 16 | 1176 | 57.3% | 0 | 0 | 491 (0) | 0 | 11 | 54 | 0 | date_text 3 | 1.0 |
| dev | template | ALL | 16 | 1147 | 100.0% | 0 | 9 | 0 (0) | 0 | 0 | 0 | 2 |  | 1.1 |
| dev | template | ALL native | 16 | 1147 | 100.0% | 0 | 9 | 0 (0) | 0 | 0 | 0 | 2 |  | 1.1 |
| dev | as_printed | ALL | 39 | 3013 | 99.3% | 0 | 8 | 11 (0) | 8 | 11 | 62 | 0 | ; bold 195/228 | 1.9 |
| dev | as_printed | ALL native | 27 | 2396 | 99.6% | 0 | 0 | 2 (0) | 0 | 7 | 0 | 0 | ; bold 152/156 | 0.4 |
| dev | as_printed | ALL scan | 12 | 617 | 97.9% | 0 | 8 | 9 (0) | 8 | 4 | 62 | 0 | ; bold 43/72 | 5.6 |
| dev | as_printed | S1 | 3 | 30 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 9/9 | 0.1 |
| dev | as_printed | S2 | 3 | 451 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 19/21 | 0.7 |
| dev | as_printed | S3 | 3 | 78 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 23/23 | 0.2 |
| dev | as_printed | S4 | 3 | 65 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 18/19 | 0.2 |
| dev | as_printed | S5 | 3 | 76 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 16/17 | 0.2 |
| dev | as_printed | S6 | 3 | 1478 | 99.9% | 0 | 0 | 0 (0) | 0 | 2 | 0 | 0 | ; bold 40/40 | 0.9 |
| dev | as_printed | S7 | 3 | 43 | 95.3% | 0 | 0 | 2 (0) | 0 | 0 | 0 | 0 | ; bold 9/9 | 0.2 |
| dev | as_printed | S8 | 12 | 617 | 97.9% | 0 | 8 | 9 (0) | 8 | 4 | 62 | 0 | ; bold 43/72 | 5.6 |
| dev | as_printed | other | 3 | 100 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 18/18 | 0.1 |
| dev | as_printed | real | 3 | 75 | 93.3% | 0 | 0 | 0 (0) | 0 | 5 | 0 | 0 |  | 0.7 |
| dev | regular | ALL | 39 | 3001 | 99.5% | 1 | 8 | 10 (0) | 9 | 5 | 62 | 0 | underline 1; bold 209/221 | 2.7 |
| dev | regular | ALL native | 27 | 2387 | 99.9% | 1 | 0 | 1 (0) | 1 | 2 | 0 | 0 | underline 1; bold 147/149 | 0.4 |
| dev | regular | ALL scan | 12 | 614 | 98.0% | 0 | 8 | 9 (0) | 8 | 3 | 62 | 0 | ; bold 62/72 | 8.4 |
| dev | regular | S1 | 3 | 30 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 3/3 | 0.3 |
| dev | regular | S2 | 3 | 451 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 18/20 | 0.8 |
| dev | regular | S3 | 3 | 78 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 23/23 | 0.1 |
| dev | regular | S4 | 3 | 65 | 98.5% | 1 | 0 | 1 (0) | 1 | 0 | 0 | 0 | ; bold 19/19 | 0.2 |
| dev | regular | S5 | 3 | 76 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 17/17 | 0.2 |
| dev | regular | S6 | 3 | 1478 | 99.9% | 0 | 0 | 0 (0) | 0 | 2 | 0 | 0 | ; bold 40/40 | 0.8 |
| dev | regular | S7 | 3 | 34 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 9/9 | 0.1 |
| dev | regular | S8 | 12 | 614 | 98.0% | 0 | 8 | 9 (0) | 8 | 3 | 62 | 0 | ; bold 62/72 | 8.4 |
| dev | regular | other | 3 | 100 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 18/18 | 0.1 |
| dev | regular | real | 3 | 75 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | underline 1 | 0.6 |

## T16's documents (burned: they only show that nothing broke)

| Download | T16, when it was unseen | Now |
|---|---|---|
| With a template | 72.3% | 99.7% |
| Without a template | 91.5% | not run again |
| Organized | 92.4% | 98.8% |
| As Printed | 94.3% | 99.3% |

| split | output | shape | docs | values | accuracy | WRONG-UNFLAGGED | WRONG-FLAGGED | MISSING (unflagged) | GARBAGE | misplaced | FALSE-FLAG | amb. date flags | formatting | s/page |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dev | template | ALL | 41 | 3316 | 99.9% | 0 | 3 | 0 (0) | 0 | 0 | 4 | 36 |  | 4.1 |
| dev | template | ALL native | 24 | 2053 | 99.9% | 0 | 2 | 0 (0) | 0 | 0 | 4 | 34 |  | 1.0 |
| dev | template | ALL scan | 17 | 1263 | 99.9% | 0 | 1 | 0 (0) | 0 | 0 | 0 | 2 |  | 8.6 |
| dev | template | S1 | 5 | 70 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 5.2 |
| dev | template | S2 | 5 | 354 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 5.6 |
| dev | template | S3 | 5 | 150 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 3.9 |
| dev | template | S4 | 5 | 118 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 4.2 |
| dev | template | S5 | 5 | 111 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 4 |  | 3.8 |
| dev | template | S6 | 5 | 2210 | 99.9% | 0 | 3 | 0 (0) | 0 | 0 | 4 | 0 |  | 3.7 |
| dev | template | S7 | 5 | 90 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 3.6 |
| dev | template | S8 | 3 | 110 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 8.4 |
| dev | template | other | 3 | 103 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 32 |  | 0.9 |
| sealed | template | ALL | 34 | 3127 | 99.7% | 0 | 8 | 3 (3) | 2 | 0 | 14 | 0 |  | 3.2 |
| sealed | template | ALL native | 24 | 2281 | 99.7% | 0 | 5 | 3 (3) | 0 | 0 | 6 | 0 |  | 0.9 |
| sealed | template | ALL scan | 10 | 846 | 99.6% | 0 | 3 | 0 (0) | 2 | 0 | 8 | 0 |  | 9.4 |
| sealed | template | S1 | 4 | 56 | 94.6% | 0 | 4 | 1 (1) | 0 | 0 | 0 | 0 |  | 4.7 |
| sealed | template | S2 | 4 | 472 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 2.6 |
| sealed | template | S3 | 4 | 123 | 99.2% | 0 | 1 | 0 (0) | 0 | 0 | 11 | 0 |  | 3.1 |
| sealed | template | S4 | 4 | 95 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 3.0 |
| sealed | template | S5 | 4 | 185 | 99.5% | 0 | 1 | 0 (0) | 0 | 0 | 0 | 0 |  | 2.4 |
| sealed | template | S6 | 4 | 1938 | 99.9% | 0 | 0 | 2 (2) | 0 | 0 | 0 | 0 |  | 2.4 |
| sealed | template | S7 | 4 | 48 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 2.8 |
| sealed | template | S8 | 3 | 162 | 98.8% | 0 | 2 | 0 (0) | 2 | 0 | 3 | 0 |  | 10.3 |
| sealed | template | other | 3 | 48 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 0.9 |
| dev | as_printed | ALL | 41 | 3407 | 99.9% | 0 | 0 | 1 (0) | 0 | 2 | 15 | 0 | ; bold 241/284 | 2.6 |
| dev | as_printed | ALL native | 24 | 2102 | 100.0% | 0 | 0 | 0 (0) | 0 | 1 | 0 | 0 | ; bold 154/154 | 0.3 |
| dev | as_printed | ALL scan | 17 | 1305 | 99.8% | 0 | 0 | 1 (0) | 0 | 1 | 15 | 0 | ; bold 87/130 | 6.0 |
| dev | as_printed | S1 | 5 | 70 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 2 | 0 | ; bold 6/9 | 2.4 |
| dev | as_printed | S2 | 5 | 378 | 99.7% | 0 | 0 | 1 (0) | 0 | 0 | 1 | 0 | ; bold 39/41 | 2.7 |
| dev | as_printed | S3 | 5 | 176 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 3 | 0 | ; bold 32/37 | 2.4 |
| dev | as_printed | S4 | 5 | 125 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 1 | 0 | ; bold 36/46 | 2.3 |
| dev | as_printed | S5 | 5 | 127 | 99.2% | 0 | 0 | 0 (0) | 0 | 1 | 1 | 0 | ; bold 40/41 | 2.7 |
| dev | as_printed | S6 | 5 | 2218 | 100.0% | 0 | 0 | 0 (0) | 0 | 1 | 2 | 0 | ; bold 39/48 | 2.6 |
| dev | as_printed | S7 | 5 | 90 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 18/20 | 2.4 |
| dev | as_printed | S8 | 3 | 119 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 5 | 0 | ; bold 16/27 | 6.3 |
| dev | as_printed | other | 3 | 104 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 15/15 | 0.2 |
| dev | regular | ALL | 41 | 3392 | 99.9% | 1 | 0 | 0 (0) | 1 | 3 | 15 | 0 | ; bold 263/280 | 4.0 |
| dev | regular | ALL native | 24 | 2093 | 100.0% | 0 | 0 | 0 (0) | 0 | 1 | 0 | 0 | ; bold 151/151 | 0.3 |
| dev | regular | ALL scan | 17 | 1299 | 99.8% | 1 | 0 | 0 (0) | 1 | 2 | 15 | 0 | ; bold 112/129 | 9.2 |
| dev | regular | S1 | 5 | 70 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 2 | 0 | ; bold 6/9 | 3.8 |
| dev | regular | S2 | 5 | 378 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 1 | 0 | ; bold 39/41 | 4.3 |
| dev | regular | S3 | 5 | 176 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 3 | 0 | ; bold 36/37 | 3.3 |
| dev | regular | S4 | 5 | 125 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 1 | 0 | ; bold 43/46 | 3.6 |
| dev | regular | S5 | 5 | 127 | 99.2% | 0 | 0 | 0 (0) | 0 | 1 | 1 | 0 | ; bold 41/41 | 3.7 |
| dev | regular | S6 | 5 | 2218 | 99.9% | 1 | 0 | 0 (0) | 1 | 2 | 2 | 0 | ; bold 42/43 | 4.2 |
| dev | regular | S7 | 5 | 75 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 20/20 | 3.5 |
| dev | regular | S8 | 3 | 119 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 5 | 0 | ; bold 21/28 | 9.0 |
| dev | regular | other | 3 | 104 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 15/15 | 0.2 |
| sealed | as_printed | ALL | 34 | 3172 | 99.3% | 0 | 6 | 19 (0) | 6 | 4 | 13 | 0 | ; bold 201/219 | 1.9 |
| sealed | as_printed | ALL native | 24 | 2317 | 99.4% | 0 | 0 | 9 (0) | 0 | 4 | 0 | 0 | ; bold 150/151 | 0.3 |
| sealed | as_printed | ALL scan | 10 | 855 | 98.8% | 0 | 6 | 10 (0) | 6 | 0 | 13 | 0 | ; bold 51/68 | 6.1 |
| sealed | as_printed | S1 | 4 | 56 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 2 | 0 | ; bold 5/5 | 1.7 |
| sealed | as_printed | S2 | 4 | 472 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 1 | 0 | ; bold 36/36 | 1.5 |
| sealed | as_printed | S3 | 4 | 135 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 2 | 0 | ; bold 28/39 | 1.7 |
| sealed | as_printed | S4 | 4 | 111 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 32/33 | 1.8 |
| sealed | as_printed | S5 | 4 | 191 | 99.5% | 0 | 0 | 0 (0) | 0 | 1 | 1 | 0 | ; bold 35/36 | 1.3 |
| sealed | as_printed | S6 | 4 | 1940 | 99.2% | 0 | 1 | 12 (0) | 1 | 3 | 5 | 0 | ; bold 34/35 | 1.8 |
| sealed | as_printed | S7 | 4 | 48 | 95.8% | 0 | 0 | 2 (0) | 0 | 0 | 1 | 0 | ; bold 10/10 | 1.8 |
| sealed | as_printed | S8 | 3 | 170 | 97.1% | 0 | 5 | 5 (0) | 5 | 0 | 1 | 0 | ; bold 11/15 | 6.2 |
| sealed | as_printed | other | 3 | 49 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 10/10 | 0.1 |
| sealed | regular | ALL | 34 | 3157 | 98.8% | 0 | 6 | 36 (0) | 6 | 1 | 13 | 0 | ; bold 199/211 | 2.7 |
| sealed | regular | ALL native | 24 | 2308 | 98.6% | 0 | 0 | 32 (0) | 0 | 1 | 0 | 0 | ; bold 143/144 | 0.3 |
| sealed | regular | ALL scan | 10 | 849 | 99.5% | 0 | 6 | 4 (0) | 6 | 0 | 13 | 0 | ; bold 56/67 | 9.2 |
| sealed | regular | S1 | 4 | 56 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 2 | 0 | ; bold 5/5 | 2.2 |
| sealed | regular | S2 | 4 | 472 | 93.2% | 0 | 0 | 32 (0) | 0 | 0 | 1 | 0 | ; bold 29/29 | 2.1 |
| sealed | regular | S3 | 4 | 135 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 2 | 0 | ; bold 32/39 | 2.2 |
| sealed | regular | S4 | 4 | 111 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 33/33 | 2.4 |
| sealed | regular | S5 | 4 | 191 | 99.5% | 0 | 0 | 0 (0) | 0 | 1 | 1 | 0 | ; bold 35/36 | 2.0 |
| sealed | regular | S6 | 4 | 1940 | 100.0% | 0 | 1 | 0 (0) | 1 | 0 | 5 | 0 | ; bold 34/34 | 2.6 |
| sealed | regular | S7 | 4 | 36 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 1 | 0 | ; bold 10/10 | 2.6 |
| sealed | regular | S8 | 3 | 167 | 97.6% | 0 | 5 | 4 (0) | 5 | 0 | 1 | 0 | ; bold 11/15 | 9.8 |
| sealed | regular | other | 3 | 49 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 10/10 | 0.1 |

The ten labelled documents: 98.7% with a template, 95.4% without; 0 invented. The code before T17 gives the same 95.4%;
the committed report of 26 November said 98.2%. So 2.8 points were lost between then and the end of T16: 10 more values under a different field name, 2 missed.
Not looked into.

## Cost and time
- Model gemini-3.5-flash-lite. USD 0.55 per 100 pages with a template (19 pages), 0.51 without (21 pages, some cut off). T16: 0.64 and 0.74.
- Seconds a page above: our own code on this PC, stored answers. **Live seconds a page with the model: not measured.**
- In the Docker image with 2 CPUs, a scan takes about 11 s a page to read and 8 s to lay out (phase 1).

## Tests
Backend: 391 files, 0 failed: 7,024 passed in the last full run, plus the 15 of `test_external_tools`, whose count that run lost to a message at exit (passed twice alone). 64 skipped, 19 known faults. The run before it had 3 failures (`test_dates`), from a change of ours; fixed.
Frontend: type-check clean, 117 unit tests. Browser on a fresh server: 18 of 19, then 19 of 19 after a real fault was fixed
(a quick Save in the template editor was refused). No flaky test seen.
