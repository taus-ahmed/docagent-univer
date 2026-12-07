# test2 audit: 25 workbooks, jobs 216-228

Checked by: number conservation on all docs, the repo audit tool, cell-type scan, and viewing the sheet next to the source PDF for UNM, 1098, tcnj, garcia 1099, brokerage 1099, bancofcal, cfpb, vendor list and neobank (partly).
NOT checked by eye: flowparse_bank_us, flowparse_card, carson (only numbers checked), mammoth (data only), vendor list (partly).

## A. Wrong values (fix first)
1. Salt Lake (jobs 226/227): OCR garbage written as values (e.g. $2,032.15 became 52,032.15). Root cause: low-res circled scan, OCR only, nothing second-checked.
2. ISU: engine trusted a hidden bad text layer on a scanned page.
3. Garcia 1099-NEC (job 221, Organized F9): value 5000 for box 2. The form's box 2 is EMPTY; $5,000 is the words "$5,000 or more" in the label. The number was lifted out of the label and the label lost its "$5,000". Same check in As Printed keeps the label intact.
4. Garcia 1099 checkboxes: "Payment settlement entity (PSE) Electronic Payment Facilitator (EPF)/Other third party ✔" - one tick at the end, so you cannot tell which box is ticked. Source: third party network and EPF/other are ticked.
5. Years as numbers with a thousands comma: "2,026" (garcia D7, F27) and "2,024" (1098 B3). Organized only.
6. Text where numbers should be: tcnj "(500)" (dividends) stored as text in 4 cells; percentages stored as text (cfpb 1.65%, 19.80%, 0.54%, 6.48%; flowparse_card). Sums and sorting will skip them.
7. Neobank dates are text, not dates.
8. tcnj date row: printed "September 30, 2021", sheet shows "30 Sep 2021" (changed from print).

## B. False flags (correct values marked red/yellow) - this is the biggest "reviewer noise" problem
- tcnj Organized: 85 flagged cells on a correct file. 53 say "May contain more than one document" (the file is 4 statements, that is true and not a value problem), 32 say "Number format is ambiguous" on plain 2,750 style numbers. Reviewer cannot find a real problem in that.
- tcnj "For the Year Ended September 30, 2021" is red ("More than one piece of information"). Text is correct.
- UNM "Direct Deposit" red: "A check failed; this value is probably wrong." The check is the one that is wrong.
- Brokerage 1099 and Garcia: "Your City, YS, ZIP" yellow "Placeholder text printed on the form". True but useless for a client; it is the form's own sample text.
- bancofcal Total assets 341,997 red "Assets do not equal liabilities + equity". Value is correct. The source itself does not balance (L+E 300,370 plus a "Balance 41,627" line = 341,997). Flag is fair for the document, but the message should say "document does not balance, value matches print".

## C. Layout / formatting
- tcnj Organized: same kind of number lands in different columns (B, C, D, E) row to row, so columns are not usable. Balance sheet mixes the two sides: "Utilities payable" and "Total Current Liabilities" sit in the Assets columns; "Total equity" label and its 4,165 are one row apart. Print underlines (subtotal lines) are lost.
- tcnj As Printed: stray blue boxes around some cells (e.g. 1,200 rows, retained earnings values, 2,900). Not explained by the printed form. Row 75 shows $13,060 twice with the "Total liabilities and owners' equity" label one row above.
- Garcia Organized: long labels run into the next cell and print over each other (rows 5, 14, 23, 36); rows too short. 1099-K and 1099-NEC are stacked with no break line.
- 1098 Organized: overlapping and over-tall rows.
- UNM: As Printed has 0 bold cells (bold only detected from font name; the PDF has two fonts both named "Arial"). Organized bold only on header rows; section labels and Total not bold. Missing blank rows between side-by-side blocks. Earnings headers plain.
- Mammoth Organized: 197 of 208 cells underlined (gridlines read as underlines). As Printed has the same cells as bottom borders.
- cfpb: missing-glyph box in A1 (logo) and between the two dates in A24; header cells ("Account Summary", "Payment Information") bordered but not filled or bold; percentages left-aligned while money is right-aligned.
- bancofcal: numbers left-aligned in the Fixed assets block (rows 58-62) and right-aligned elsewhere; labels in A5/A6 right-aligned.
- Brokerage 1099: values correct. The paragraph under the summary ("This is important tax information...") and "Page 1 of 2" are not on the sheet. Check the Layout check sheet to see whether they were reported as dropped.
- Every Organized workbook: "Layout check" sheet notes are long boilerplate nobody reads.
- Wide Organized sheets (too many columns) on several docs.

## D. Verified OK
- Brokerage 1099: every box value matches (300.00, 225.00, 350.00, 48.00, 70.00, 5,100.00).
- bancofcal cash-flow: 379,949 / 9,968 / (296,438) / 93,479 add up and match print.
- cfpb: all money values match print.
- tcnj: every number matches print.
- carson "missing" 14365.21 and 18041.50 are chart-label duplicates dropped on purpose; the values are in the summary rows.

## E. Enhancements
1. One rule: a number found inside a label ("$5,000 or more") is never a value.
2. Years: never format as number with comma.
3. Parse "(500)", "1.65%", "-$350.42" and dates into real numbers/dates.
4. Flags: drop "may contain more than one document" and "ambiguous format" unless a real check fails; show a plain reason on red cells; placeholder text = note, not flag. Cap how many flags one sheet can show; if more than ~10% of cells are flagged, flag the document once, not every cell.
5. Bold from the rendered glyph weight (and size), not font name alone.
6. Blank row between blocks; consistent header style (bold, fill, centre).
7. Underline only from a rule drawn close to the text AND short; ignore rules that are part of a grid.
8. Checkboxes: write the option name next to the tick ("Third party network: checked").
9. Keep columns aligned by value type across a statement (tcnj).
10. Show side-by-side statements as two blocks, not mixed columns (tcnj balance sheet).
11. OCR second reader for scans, garbage never written (T16).
