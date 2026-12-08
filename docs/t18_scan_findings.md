# T18 phase 4: scans, what was wrong and what changed

## Why wrong cells had no colour
1. "The model read it too" was decided on the letters and digits alone, so `2.419.02` passed for 2,419.02 and was not looked at again.
2. Both OCR engines sometimes misread a word in the same way. Nothing on the page shows it. This is still so (see "Left").
3. The thousands rule took the 492 of `12.53 492` for a thousands group: two figures became one number.
4. Phase 1B's 23 silent cells on the sealed scans are mostly cause 1. T17 counted 4 because it laid the pages out without the model's answer; the product always has it.

## Why correct cells were coloured
1. The extraction's "two readings differ" was put on layout cells whose own reading agrees with the extraction.
2. Two tables side by side with the same headings: the second was judged against the first one's columns ("Sits under a different column").
3. A correct figure nobody else could read, although the page's own sums prove it.
4. Pen ticks read as part of a figure (`108.32√`).
5. "LABEL INFERRED": the label was looked for letter by letter in badly read text.
6. The Legend listed values that no cell of its sheet shows.
7. The routing number: the file is digital, and today's code puts no flag on it. The flag came from the version on staging. On a scan its check digit now proves it.

## What was done
- `engine/third_reader.py`: the job's own extraction is a third reading of every scanned page. No extra call. Two of three readings decide; the other one stays in the comment. If all three differ: the best one, coloured, with all readings.
- `engine/self_check.py`: check digits (routing, IBAN, card), real dates, running balances and sums. Exactly one reading passes: that one, no colour.
- Hard rules on machine-read pages (`excel_organized.scan_rules`): no date in a column of amounts; money as text is coloured; two figures are never one number.
- Same-headings tables are not judged by place; a label misread by a letter or two counts as printed; a bare TOTAL does not replace "Total Taxes Current"; the Legend counts what its sheet shows; explanations between the tables of a scan go to the Layout check.

## Every difference from the golden set (E:\t18\g_1h to E:\t18\g_4c)
452 workbooks compared; VP0 and VP1 (8 workbooks) are new.
- **Download Excel: all 226 workbooks were compared value by value (not the Legend); only the owner's pay slip differs, in 7 cells.** Without a template 1 (the label TOTAL is now Total Taxes Current, as asked). With a template 6: the template tested there is the one the program proposes, so it has the new label, which is a new question to the model (one live call). The new answer is right: 1,006.50 - 90.68 - 535.90 = 379.92, and a misread first name is right.
- Digital files: values unchanged. The Legend's list is shorter on 2 sheets per file; one false colour fewer on acu_how_to_read.
- Scans, Organized and As Printed: figures with a wrong point, misread dates and words, pen ticks (the classes above); colours fewer. `scan_carson_bank_6pg` and `photo_carson_bank_6pg`: the printed instructions are on the Layout check instead of in broken cells.

## Left
- Words both OCR engines misread alike, without colour: "payrolloffice"; "Crent", "YTO" on VP0; "Lo", "pts", "RD", "Amuunt" on sealed. No figure among them.
- Faxed pages (VX1, VX13): more correct cells are coloured than before, because more was rescued and rescued values are coloured. VX13's Organized table falls into two pieces.
- VX5's 18 "false" colours: the page is stamped as a copy, the colour says so.
