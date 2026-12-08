# Template path: what the t17live numbers really were (run T18, phase 1B)

The live run `t17live` was scored again from its stored answers. No new calls.
Both halves of v2 were read for this, so neither half is a fair test any more.

## Old and corrected numbers (same answers, scorer put right)

| | accuracy | wrong, no flag | wrong, flagged | missing (no flag) | right but flagged |
|---|---|---|---|---|---|
| dev, as reported | 90.5% | 1 | 15 | 280 (280) | 413 |
| dev, corrected | 2,962 of 2,962 | 1 | 15 | 0 (0) | 4 |
| sealed, as reported | 98.3% | 113 | 46 | 11 (3) | 865 |
| sealed, corrected | 99.2% | 73 | 28 | 11 (3) | 47 |

Nothing was repaired by this table. It only counts correctly.

## Faults of the scorer (fixed in tools/blindset/score.py)

1. **Only the first record of a file was read.** VS6-2 was cut into two records (a real fault, below). Its other 28 rows were in the second record and in the download. 280 values "missing" were not missing.
2. **Two tables with the same headings were both compared with the first one.** VS2-1, VS4-5, VX1, VX5.
3. **A note about the whole document was counted as a flag on every value.** The download gives such a value no colour, only a note. 1,231 of the 1,278 "false flags".

## Every cell counted wrong with no flag

| document | cell | truth | written | flag | verdict |
|---|---|---|---|---|---|
| VS2-1 (S2) | first table, rows 8 to 22: 15 rows, 45 cells | not in this table | the 15 rows of the second table, also written there | none on the cells; a sum warning on the document | **real**: the same rows twice. Fixed |
| VS2-1 (S2) | second table, rows 1 to 7: 21 cells | right in the sheet | right | none | scorer (2) |
| VS4-5 (S4) | second table, rows 1 to 3: 9 cells | PAYE 654.14 5,887.26; Pension fund 85.20 766.80; Cycle scheme 58.19 523.71 | the same | none | scorer (2) |
| VX1 (S8, scan of a scan) | first table, rows 7 to 22: 16 rows | not in this table | the rows of the second table, also written there | 7 rows flagged, 9 rows (27 cells) not | **real**: the same fault as VS2-1. Fixed |
| VX1 | second table compared with the first: 10 cells with no flag, 9 flagged | right in the sheet | right | some | scorer (2) |
| VX1 | first table, row 2, Amount | 446.16 | 440.16 | none | **real**: one figure misread on a very poor scan, in the answer to the second request. That answer is not used any more |
| VS7-2 (S7, dev) | B5 Guarantor | empty: the letter names no guarantor | Sunita Bhel, from "Dear Sunita Bhel" | none | **real**. Flagged now |

Missing with no flag, sealed: VX1 B7 and B8 (two totals of that scan) and one figure of VX17, also a scan. Real. Phase 4.
Missing and flagged, sealed: the four subtotal lines of VS6-1 (8 values). Named on the Legend.

## What was repaired in the program

1. **A list that goes on over the page was taken for a new document.** VS6-2 was cut in two; VS6-3, VS6-4 and VS6-5 said "may hold more than one document" on every value. A page that opens with the table's headings again (under the running head, or "continued"), without the title, goes on with the list.
2. **Two tables with the same headings took each other's rows.** The check that asks a page again for lost rows counted all rows of the page against each table alone.
3. **Rows lost without a word.** None was lost in these answers, but nothing would have said so. Rows were cut out of the stored answers as a test: with 12 of 28 card transactions gone the document finished READY. The old checks only knew rows with two amounts, or a short date and an amount, and no row of 12 words or more. New: a printed line that stands in a table's columns and is in no cell is asked for once more, then named on the Legend and counted in the job's summary (`backend/engine/row_coverage.py`). A table of fewer than 4 rows, or of two plain columns, is not covered by this.
4. "Payment due 11/08/2026" was flagged as a broken sum. It is a day.

## Seconds per page (t17live, live calls)

The dev half was partly answered from the cache, so its model seconds are too low. Use the sealed line.

| | all | reading the file | OCR | model | second reading and checks | 
|---|---|---|---|---|---|
| with template, scan (sealed, 12 pages) | 19.0 | 1.0 | 4.1 | 3.9 | 9.8 |
| with template, digital (sealed, 32 pages) | 5.5 | 0.8 | 0 | 4.5 | 0.0 |
| no template, scan (sealed, 12 pages) | 14.9 | 0.9 | 1.9 | 4.9 | 7.1 |
| no template, digital (sealed, 32 pages) | 8.1 | 0.8 | 0 | 7.1 | 0.0 |
| one scan, VX4, 2 pages, with template | 39.5 in all | 1.2 | 11.5 | 16.7 | 9.3 |
| one long report, VS6-5, 3 pages, with template | 20.1 in all | 1.7 | 0 | 18.0 | 0.0 |

On a scan our own second reading costs more than Google. On a digital file nearly all of the time is Google's. The template run comes first and pays for the OCR, which the run without a template then partly reuses: that is why it looks slower.

## After the repairs (v2, stored answers, 78 documents)

| with a template | values right | wrong, no flag | wrong, flagged | missing (no flag) | right but flagged |
|---|---|---|---|---|---|
| dev, before (corrected count) | 2,962 of 2,962 | 1 | 15 | 0 (0) | 4 |
| dev, after | 2,962 of 2,962 | **0** | 16 | 0 (0) | **2** |
| sealed, before (corrected count) | 99.2% | 73 | 28 | 11 (3) | 47 |
| sealed, after (burned: no proof) | 99.2% | **0** | 8 | 11 (3) | 46 |

The 15 and 16 "wrong, flagged" on dev are values written into cells the truth file wants empty.
Long reports (S6): notes of doubt on 1,222 values before, 0 after.

## Every difference from the golden snapshot

36 of 452 workbooks differ.

| workbooks | why | better? |
|---|---|---|
| VS6-2 (4) | one document instead of two. Two new model calls, 0.07 USD | yes |
| VS6-3, VS6-4, VS6-5 (12) | the "may contain more than one document" note is gone from every value. VS6-3 without a template also no longer lists all 80 rows twice | yes |
| VS2-1, VX1 with a template (2) | the rows of the second table are no longer in the first as well. On VX1 the misread 440.16 went with them: the first answer had it right | yes |
| VS7-2 with a template (1) | the guarantor is flagged | yes |
| VR4, VS7-4 with a template (2) | a payment day is no longer flagged as a sum | yes |
| VS8-0 (3) | "Due: 14/05/2025", the same false flag on a scan | yes |
| a real merchant statement, 5 pages (4) | the Legend now names 23 printed batch lines that are in no cell. They really are missing | yes |
| a real pay stub, a poor scan (4) | the Legend names one line of two figures that is in no cell | probably |
| a real brokerage statement (4) | the Legend names one or two lines; at least one is a heading | **no**, a false alarm on the Legend. No cell is coloured |
