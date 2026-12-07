# Final scorecard (run T16)

75 built documents: 41 "dev" (worked on), 34 "sealed" (kept aside). Shapes S1-S8 and "other" are
document kinds (tools/blindset/shapes.py). Accuracy = right values / printed values.

## The result
| Output | Dev before | Dev after | Sealed before | **Sealed after (run once)** | Sealed, after the fixes below (NOT blind) |
|---|---|---|---|---|---|
| Template | 61.9% | 99.9% | 46.7% | **72.3%** (78.9% counted right, see 1) | 99.7% |
| No template | 81.4% | 99.5% | 65.3% | **91.5%** | 99.3% |
| Organized | 84.8% | 99.9% | 83.8% | **92.4%** | 94.4% |
| As Printed | 83.1% | 99.9% | 82.4% | **94.3%** | 94.3% |

**The bold column is the honest number for documents we have never seen.** The last column shows that
the faults found were fixed, on the same documents; it says nothing about new ones.

| Sealed, all outputs | Wrong and not flagged | Garbage | Right but flagged |
|---|---|---|---|
| Template, before -> run once (-> after the fixes) | 4 -> 4 (-> 1) | 26 -> 2 (-> 2) | 496 -> 17 (-> 17) |
| No template | 0 -> 0 (-> 0) | 1 -> 1 (-> 1) | 287 -> 76 (-> 76) |
| Organized | 49 -> 5 (-> 5) | 73 -> 7 (-> 7) | 339 -> 152 (-> 6) |
| As Printed | 47 -> 5 (-> 5) | 69 -> 7 (-> 7) | 357 -> 146 (-> 6) |

## What the sealed run found
1. **The scorer, not the engine:** two templates with several sheets were read right but counted as 0%.
   The scorer looked for the answers in the wrong place. Counted right, the same run is 78.9%.
2. **A 4-page list without any amounts** (names, addresses, phones) kept page 1 only: 65 rows left out,
   and said so on the sheet. Two documents (one is the scan of the other) and 650 values. Fixed.
3. **A crash in the new Organized code** (phase 6): one balance sheet, and its scan, were not laid out. Fixed.
4. **A tax form with the figures at the right of each box:** 4 values under the wrong label, not flagged.
   Now 3 of the 4 are flagged. **One is still wrong and silent.**
5. **"Statement balances could not be checked" on every cell** of correct statements. Now said once.

Not fixed: Organized and As Printed lose about 5% of values, most of them in long lists (S6) and
statements (S2).

## Cost and time
- About USD 0.64 per 100 pages with a template, 0.74 without (live calls only: 45 and 7 pages; priced as
  gemini-2.5-flash). Before: 0.62 and 0.75.
- Seconds per page in the table below are with the model's answers already stored, so they are our own
  code only. They CANNOT be compared with the baseline's, which waited for the model. Live time after
  T16: not measured. The scan pages were read by RapidOCR, some from its cache.

## Limits of this measure
- Built documents, no real client documents. For Organized and As Printed the row of a value is checked,
  not its column; and "missing" is not split into flagged and not flagged.

## Full table (dev after, and sealed run once, exactly as scored that day)

| split | output | shape | docs | values | accuracy | WRONG-UNFLAGGED | WRONG-FLAGGED | MISSING (unflagged) | GARBAGE | misplaced | FALSE-FLAG | amb. date flags | formatting | s/page |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dev | as_printed | ALL | 41 | 3407 | 99.9% | 0 | 0 | 1 (0) | 0 | 2 | 14 | 0 | ; bold 241/285 | 1.6 |
| dev | as_printed | ALL native | 24 | 2102 | 100.0% | 0 | 0 | 0 (0) | 0 | 1 | 12 | 0 | ; bold 154/154 | 0.2 |
| dev | as_printed | ALL scan | 17 | 1305 | 99.8% | 0 | 0 | 1 (0) | 0 | 1 | 2 | 0 | ; bold 87/131 | 3.5 |
| dev | as_printed | S1 | 5 | 70 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 6/9 | 1.5 |
| dev | as_printed | S2 | 5 | 378 | 99.7% | 0 | 0 | 1 (0) | 0 | 0 | 1 | 0 | ; bold 39/41 | 1.9 |
| dev | as_printed | S3 | 5 | 176 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 32/37 | 1.5 |
| dev | as_printed | S4 | 5 | 125 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 36/46 | 0.6 |
| dev | as_printed | S5 | 5 | 127 | 99.2% | 0 | 0 | 0 (0) | 0 | 1 | 12 | 0 | ; bold 40/41 | 1.7 |
| dev | as_printed | S6 | 5 | 2218 | 100.0% | 0 | 0 | 0 (0) | 0 | 1 | 1 | 0 | ; bold 39/49 | 1.7 |
| dev | as_printed | S7 | 5 | 90 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 18/20 | 1.5 |
| dev | as_printed | S8 | 3 | 119 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 16/27 | 3.0 |
| dev | as_printed | other | 3 | 104 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 15/15 | 0.1 |
| dev | notemplate | ALL | 27 | 2221 | 99.5% | 0 | 0 | 5 (0) | 0 | 6 | 98 | 0 | date_text 58 | 0.9 |
| dev | notemplate | ALL native | 24 | 2102 | 99.5% | 0 | 0 | 5 (0) | 0 | 6 | 85 | 0 | date_text 58 | 0.8 |
| dev | notemplate | ALL scan | 3 | 119 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 13 | 0 |  | 2.4 |
| dev | notemplate | S1 | 3 | 42 | 97.6% | 0 | 0 | 0 (0) | 0 | 1 | 4 | 0 |  | 1.1 |
| dev | notemplate | S2 | 3 | 258 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 4 | 0 | date_text 52 | 1.0 |
| dev | notemplate | S3 | 3 | 105 | 94.3% | 0 | 0 | 4 (0) | 0 | 2 | 24 | 0 |  | 0.8 |
| dev | notemplate | S4 | 3 | 72 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 0.8 |
| dev | notemplate | S5 | 3 | 81 | 96.3% | 0 | 0 | 0 (0) | 0 | 3 | 31 | 0 |  | 0.8 |
| dev | notemplate | S6 | 3 | 1386 | 99.9% | 0 | 0 | 1 (0) | 0 | 0 | 2 | 0 |  | 0.6 |
| dev | notemplate | S7 | 3 | 54 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 20 | 0 |  | 0.8 |
| dev | notemplate | S8 | 3 | 119 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 13 | 0 |  | 2.4 |
| dev | notemplate | other | 3 | 104 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | date_text 6 | 0.8 |
| dev | regular | ALL | 41 | 3392 | 99.9% | 1 | 0 | 0 (0) | 1 | 4 | 14 | 0 | ; bold 263/281 | 1.6 |
| dev | regular | ALL native | 24 | 2093 | 100.0% | 0 | 0 | 0 (0) | 0 | 1 | 12 | 0 | ; bold 151/151 | 0.2 |
| dev | regular | ALL scan | 17 | 1299 | 99.8% | 1 | 0 | 0 (0) | 1 | 3 | 2 | 0 | ; bold 112/130 | 3.5 |
| dev | regular | S1 | 5 | 70 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 6/9 | 1.6 |
| dev | regular | S2 | 5 | 378 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 1 | 0 | ; bold 39/41 | 1.8 |
| dev | regular | S3 | 5 | 176 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 36/37 | 1.5 |
| dev | regular | S4 | 5 | 125 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 43/46 | 0.6 |
| dev | regular | S5 | 5 | 127 | 99.2% | 0 | 0 | 0 (0) | 0 | 1 | 12 | 0 | ; bold 41/41 | 1.6 |
| dev | regular | S6 | 5 | 2218 | 99.9% | 1 | 0 | 0 (0) | 1 | 2 | 1 | 0 | ; bold 42/44 | 1.8 |
| dev | regular | S7 | 5 | 75 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 20/20 | 1.5 |
| dev | regular | S8 | 3 | 119 | 99.2% | 0 | 0 | 0 (0) | 0 | 1 | 0 | 0 | ; bold 21/28 | 3.0 |
| dev | regular | other | 3 | 104 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 15/15 | 0.1 |
| dev | template | ALL | 41 | 3316 | 99.9% | 0 | 3 | 0 (0) | 0 | 0 | 4 | 36 |  | 3.1 |
| dev | template | ALL native | 24 | 2053 | 99.9% | 0 | 2 | 0 (0) | 0 | 0 | 4 | 34 |  | 0.8 |
| dev | template | ALL scan | 17 | 1263 | 99.9% | 0 | 1 | 0 (0) | 0 | 0 | 0 | 2 |  | 6.5 |
| dev | template | S1 | 5 | 70 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 3.5 |
| dev | template | S2 | 5 | 354 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 3.2 |
| dev | template | S3 | 5 | 150 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 3.0 |
| dev | template | S4 | 5 | 118 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 2.9 |
| dev | template | S5 | 5 | 111 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 4 |  | 3.0 |
| dev | template | S6 | 5 | 2210 | 99.9% | 0 | 3 | 0 (0) | 0 | 0 | 4 | 0 |  | 2.9 |
| dev | template | S7 | 5 | 90 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 2.9 |
| dev | template | S8 | 3 | 110 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 6.7 |
| dev | template | other | 3 | 103 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 32 |  | 0.8 |
| sealed | as_printed | ALL | 34 | 3172 | 94.3% | 5 | 2 | 179 (0) | 7 | 3 | 146 | 0 | ; bold 206/239 | 1.0 |
| sealed | as_printed | ALL native | 24 | 2317 | 95.2% | 0 | 0 | 110 (0) | 0 | 1 | 138 | 0 | ; bold 150/158 | 0.2 |
| sealed | as_printed | ALL scan | 10 | 855 | 91.7% | 5 | 2 | 69 (0) | 7 | 2 | 8 | 0 | ; bold 56/81 | 3.2 |
| sealed | as_printed | S1 | 4 | 56 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 5/5 | 1.1 |
| sealed | as_printed | S2 | 4 | 472 | 95.8% | 0 | 0 | 20 (0) | 0 | 0 | 138 | 0 | ; bold 36/36 | 0.5 |
| sealed | as_printed | S3 | 4 | 135 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 5 | 0 | ; bold 28/39 | 0.9 |
| sealed | as_printed | S4 | 4 | 111 | 99.1% | 0 | 0 | 0 (0) | 0 | 1 | 0 | 0 | ; bold 32/33 | 0.5 |
| sealed | as_printed | S5 | 4 | 191 | 99.5% | 0 | 0 | 0 (0) | 0 | 1 | 0 | 0 | ; bold 35/36 | 1.1 |
| sealed | as_printed | S6 | 4 | 1940 | 92.1% | 1 | 0 | 153 (0) | 1 | 1 | 3 | 0 | ; bold 39/55 | 1.1 |
| sealed | as_printed | S7 | 4 | 48 | 97.9% | 0 | 0 | 1 (0) | 0 | 0 | 0 | 0 | ; bold 10/10 | 0.9 |
| sealed | as_printed | S8 | 3 | 170 | 97.1% | 4 | 2 | 5 (0) | 6 | 0 | 0 | 0 | ; bold 11/15 | 3.3 |
| sealed | as_printed | other | 3 | 49 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 10/10 | 0.1 |
| sealed | notemplate | ALL | 27 | 2487 | 91.5% | 0 | 1 | 206 (0) | 1 | 6 | 76 | 0 | date_text 52 | 1.5 |
| sealed | notemplate | ALL native | 24 | 2317 | 91.0% | 0 | 0 | 203 (0) | 0 | 6 | 62 | 0 |  | 0.7 |
| sealed | notemplate | ALL scan | 3 | 170 | 98.2% | 0 | 1 | 3 (0) | 1 | 0 | 14 | 0 | date_text 52 | 10.9 |
| sealed | notemplate | S1 | 3 | 42 | 90.5% | 0 | 0 | 0 (0) | 0 | 4 | 1 | 0 |  | 1.0 |
| sealed | notemplate | S2 | 3 | 392 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 1 | 0 |  | 0.7 |
| sealed | notemplate | S3 | 3 | 104 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 20 | 0 |  | 0.9 |
| sealed | notemplate | S4 | 3 | 82 | 90.2% | 0 | 0 | 8 (0) | 0 | 0 | 3 | 0 |  | 0.8 |
| sealed | notemplate | S5 | 3 | 140 | 98.6% | 0 | 0 | 0 (0) | 0 | 2 | 13 | 0 |  | 0.9 |
| sealed | notemplate | S6 | 3 | 1478 | 86.8% | 0 | 0 | 195 (0) | 0 | 0 | 2 | 0 |  | 0.5 |
| sealed | notemplate | S7 | 3 | 30 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 22 | 0 |  | 0.9 |
| sealed | notemplate | S8 | 3 | 170 | 98.2% | 0 | 1 | 3 (0) | 1 | 0 | 14 | 0 | date_text 52 | 10.9 |
| sealed | notemplate | other | 3 | 49 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 0.8 |
| sealed | regular | ALL | 34 | 3157 | 92.4% | 5 | 2 | 221 (0) | 7 | 19 | 152 | 0 | ; bold 187/208 | 1.0 |
| sealed | regular | ALL native | 24 | 2308 | 94.5% | 0 | 0 | 124 (0) | 0 | 3 | 149 | 0 | ; bold 131/139 | 0.2 |
| sealed | regular | ALL scan | 10 | 849 | 86.7% | 5 | 2 | 97 (0) | 7 | 16 | 3 | 0 | ; bold 56/69 | 3.2 |
| sealed | regular | S1 | 4 | 56 | 96.4% | 0 | 0 | 0 (0) | 0 | 2 | 0 | 0 | ; bold 5/5 | 1.0 |
| sealed | regular | S2 | 4 | 472 | 93.0% | 0 | 0 | 32 (0) | 0 | 1 | 149 | 0 | ; bold 29/29 | 0.6 |
| sealed | regular | S3 | 4 | 135 | 54.1% | 0 | 0 | 62 (0) | 0 | 0 | 0 | 0 | ; bold 15/15 | 0.9 |
| sealed | regular | S4 | 4 | 111 | 99.1% | 0 | 0 | 0 (0) | 0 | 1 | 0 | 0 | ; bold 33/33 | 0.5 |
| sealed | regular | S5 | 4 | 191 | 99.0% | 0 | 0 | 0 (0) | 0 | 2 | 0 | 0 | ; bold 35/36 | 1.1 |
| sealed | regular | S6 | 4 | 1940 | 93.0% | 1 | 0 | 123 (0) | 1 | 13 | 3 | 0 | ; bold 39/55 | 1.1 |
| sealed | regular | S7 | 4 | 36 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 10/10 | 0.9 |
| sealed | regular | S8 | 3 | 167 | 97.6% | 4 | 2 | 4 (0) | 6 | 0 | 0 | 0 | ; bold 11/15 | 3.3 |
| sealed | regular | other | 3 | 49 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | ; bold 10/10 | 0.1 |
| sealed | template | ALL | 34 | 3127 | 72.3% | 4 | 3 | 862 (212) | 2 | 0 | 17 | 0 |  | 4.6 |
| sealed | template | ALL native | 24 | 2281 | 76.4% | 4 | 0 | 537 (212) | 0 | 0 | 7 | 0 |  | 1.3 |
| sealed | template | ALL scan | 10 | 846 | 61.2% | 0 | 3 | 325 (0) | 2 | 0 | 10 | 0 |  | 13.7 |
| sealed | template | S1 | 4 | 56 | 94.6% | 4 | 0 | 1 (1) | 0 | 0 | 0 | 0 |  | 3.7 |
| sealed | template | S2 | 4 | 472 | 69.5% | 0 | 0 | 144 (144) | 0 | 0 | 1 | 0 |  | 4.6 |
| sealed | template | S3 | 4 | 123 | 99.2% | 0 | 1 | 0 (0) | 0 | 0 | 11 | 0 |  | 3.0 |
| sealed | template | S4 | 4 | 95 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 3.2 |
| sealed | template | S5 | 4 | 185 | 64.9% | 0 | 0 | 65 (65) | 0 | 0 | 0 | 0 |  | 5.0 |
| sealed | template | S6 | 4 | 1938 | 66.4% | 0 | 0 | 652 (2) | 0 | 0 | 2 | 0 |  | 5.0 |
| sealed | template | S7 | 4 | 48 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 3.0 |
| sealed | template | S8 | 3 | 162 | 98.8% | 0 | 2 | 0 (0) | 2 | 0 | 3 | 0 |  | 13.7 |
| sealed | template | other | 3 | 48 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 0.8 |
