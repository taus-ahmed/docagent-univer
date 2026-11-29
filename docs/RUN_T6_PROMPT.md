# RUN T6

First action: save this whole prompt as docs/RUN_T6_PROMPT.md and commit it. Then start with Stage A only.

## 5. Rules for Claude Code (both rounds)
- Model: Opus 5.5. One stage at a time. No background agents.
- First action: save this prompt as docs/RUN_T6_PROMPT.md (or RUN_T7_PROMPT.md) and commit it, so it survives a context reset. Keep a short progress file docs/RUN_T6_PROGRESS.md and update it after each stage.
- Branch fix/review-fixes. Commit per stage. No push to integration/ocr-hardening, no merge, no PR, no deploy without my go-ahead.
- Never read .env, never print keys, never touch the Vercel project fluent-z-check, never open key CSV files.
- All fixes general. No file names, vendor names or words from the test files in code.
- Report failures as failures. Say what you ran and what it printed. If something is not finished, say so.
- Gemini budget is nearly at its limit: use stored plans and stored perception for tests, no new model calls unless I say so.


# ROUND 1 – STAGES

Work on branch fix/review-fixes. One stage at a time. After each stage: run the tests, commit, update docs/RUN_T6_PROGRESS.md, then STOP and report (what changed, what you ran, results, what is not done). Wait for me to say continue.

Test files: mobile_vendor_list_8pg, carson_bank_6pg, mammoth_2pg, flowparse_bank_us, flowparse_neobank, utah_paystub_2, unm_paystub, plus the 74 in DocAgent_testdocs and the 13 answer keys in tools/position_check.py. Nothing that passes today may fail after a stage.

## Layout rules for REGULAR output (apply to every document)
R1. Rows follow the page, top to bottom. A line printed directly under another goes in the next row.
R2. Every label and its value are separate cells. "Routing 071000505", "Opening £4,312.88", "Number of Checks 8", "New Balance 913.01", "Your Payment Will Be Debited On 08/26/2019" each become two cells. A line with several pairs ("Routing 1 · Account 2") becomes one pair per two cells.
R3. A date range is two cells (start, end).
R4. One grid per page. The page is as wide as its widest table. Blocks on the left start at column A. Blocks on the right end on the last column of that grid. Label-over-value strips (Beginning balance / Withdrawals / Deposits / Ending balance) keep the label row over the value row, starting at A.
R5. Pairs: a label wrapped over two lines is one label ("Last Statement" + "Date"), and its value goes with it.
R6. A record printed on two lines stays on two rows, as printed. Each printed line is split into its parts, and parts that print one under the other stay in the same column. Example (neobank): line 1 = description in A, amount in B; line 2 = date in A, balance in B. A line with no second part leaves that cell empty. The table is as many columns as the printed parts need (here 2), not the width of the page grid.
R7. A wrapped cell (address, description) is one cell, not several rows.
R8. Numbers are numbers, dates are dates. Strip £ $ and the minus-sign variants into the value and the number format. ".00" is 0. Keep leading zeros as text.
R9. Text printed on the page is kept. Leave out only: furniture that repeats at the same place on 3 or more pages, and text the page itself marks as a watermark or annotation. Every exclusion is listed with its reason on Layout check. Section headings (Earnings, Deductions, TRANSACTIONS, ACCOUNT ACTIVITY SUMMARY) and identity lines (account holder, account number, sort code, statement period) are never furniture.
R10. Do not copy paragraph text, but never put a sentence inside a table.


## Stages
### Stage A – step 1 – group header lines (vendor list)
Problem: after page 2 the vendor lines ("298802 CAMPBELL OIL COMPANY") land as junk rows in the INVOICE column, and the rows below keep the previous vendor. 45 of 90 rows have the wrong vendor. Fix the general case: a line that heads a group (it sits above rows and carries the group key) must set the key for the rows below it on every page, and must be split into key and name cells the same way on every page. Done when all 90 rows carry the right vendor number and name, the 14 junk rows are gone, and totals stay at 237,183.08 / 90 invoices.

### Stage A – step 2 – glued cells and the one wrong value
Problems: "Total: 31 … 14.09" became 3114.09 (two cells merged into one number). "Opening £4,312.88 | Closing … | 12 transactions" are single cells. Fix: never merge words that are separated by a column gap into one cell; apply R2. Add a hard check: a numeric cell must equal one printed token. Done when carson Total shows 31 and 14.09 in separate cells and neobank row 1 is 6 cells.

### Stage A – step 3 – label/value pairing
Problem: carson closing-date block pairs dates with the wrong labels and splits "Last Statement Date". Fix with R5 and nearest-label-on-same-baseline pairing, using geometry not order. Done when Closing Date = 07/31/2019, Statement Date = 07/31/2019, Last Closing Date = 06/30/2019, Last Statement Date = 06/28/2019.

### Stage B – step 4 – grid, row order, right edge
Apply R1, R3, R4 (flowparse_bank_us: row 2 is the SAMPLE line; "Statement period" | 09/01/2026 | 09/30/2026 in C, D, E; "Routing" | number | "Account" | number in B to E; "Account number" | 7301558842 as two cells; summary strip in A to D with labels over values). Fix utah_paystub_2 so Gross, deductions and Net Pay values sit under Current Total and YTD, and "Employer Name:" starts in the same column as "Employee Name:". Neobank (flowparse_neobank), same rules: row 1 'lumo' in A and 'Statement' in the last column; the period as two cells (01 Oct 2026 | 31 Oct 2026) on the right edge; the SAMPLE DOCUMENT line in A under 'lumo', and 'Kite Creative Ltd' on the right edge in the same row; 'Account' | 28174463 | 'Sort code' | 04-00-72 on the right edge. Then the strip: Opening | £4,312.88 | Closing | £8,469.03 | '12 transactions' (one cell, because the number comes before the word). Then the transactions (Step 6). Nothing is allowed to start at 'Opening'.
Done when those three files match this description and the 4 other files do not get worse.

### Stage B – step 5 – what is dropped
Apply R9. Stop dropping "Earnings / Gross Pay / Deductions / Net Pay" and the neobank identity lines. Stop dropping a line as "page header/footer" unless it repeats on 3 or more pages. Keep "UtahTax" as printed ("Utah Tax"); check that no label has a space removed or added. Done when Layout check lists only furniture, watermarks and annotations.

### Stage B – step 6 – two-line records and wrapped cells
Apply R6 and R7. neobank: 24 rows x 2 columns for the transactions. Row 1 of a pair: 'Card payment — Fernwood Coffee' | -4.60. Row 2 of the pair: 02 Oct 2026 | 4308.28. Payments from others: 'Payment from Aster Studio Ltd' | 1850.00. Dates real dates, amounts real numbers with sign. unm_paystub: "1 University of New Mexico" is one cell. carson: the principal and interest lines of one payment keep their labels.

### Stage B – step 7 – types
Apply R8 to every file. neobank amounts become numbers (with sign), dates become dates; unm ".00" becomes 0.

### Stage C – step 8 – flags and checks
- Put the mark and the comment on each cell the Legend counts (Legend says 108 / 67 / 38 values need review today; no cell carries a mark). If a count and the marked cells differ, fail the export.
- A reprinted table header on a continuation page is not "printed words not placed". Remove that false completeness reason (mammoth, carson).
- A column-sum check must only run on a real table column, not on a summary block (carson "total service charge" vs 5,065.20).
- A value cut off by something drawn over it (utah Total Deduction "12", true YTD 712; Other current hidden) must be flagged, never kept silently as 12.
- A file whose cells are glued or unsplit must not say "Nothing needs review".


### Stage D – template audit (templated path)
Syed's rule: if the template has a slot and the value is printed in the document, it must be extracted. Red marking is not enough. Work from the two exports I audited (attached by Tauseef; I list my findings below, you must confirm each one on the real run and add what I missed). The PDFs are irs6744_1099NEC_1099K_garcia.pdf (job 187, text PDF) and saltlake_paycheck.pdf (job 186, a SCAN: page 1 is instructions, page 2 is the stub, no text layer).

**Findings, job 187 (1099-NEC + 1099-K, template used, text PDF):**
1. "City or town, state or province, country, and ZIP" is printed twice (printed value "YOUR CITY, YOUR STATE, ZIP", once in the recipient block, once in the payee block). Both slots came back EMPTY and were not flagged. The same text also sits at the end of the payer address cell. Suspect: engine/ownership.py rule 3 (same value in two slots, only one witnessed, the embedded copy is cleared) or the duplicate-text handling. Prove it, then fix in general: a value that is printed once per block belongs to each block by position.
2. Fields that are blank on the form (box 2 direct-sales checkbox, box 2 merchant category code) were flagged "Empty, flagged: something says a value was expected", and the completeness note says "about 6 line items but 0 extracted" for the state boxes. They are blank on the page, so nothing is missing. An empty slot over a printed blank box must be accepted as blank, not flagged.
3. The two check marks (1099-K "Electronic Payment Facilitator" and "Third party network") were read correctly as X but marked Low "not found on the page as quoted". The check mark is printed as a symbol-font character (it reads as "4" in the text layer). Correct values must not be marked Low. Accept a check mark by its printed glyph and position.

**Findings, job 186 (Salt Lake County stub, scan):**
4. Earnings table: every number is empty (Rate, Current Hours, Current Earnings, YTD Hours, YTD Earnings), and the row labels are wrong ("Uniform - Travel", "Scheduled Overtime", "Admin/Mgr's Holiday", "Income Tax Refund", "Overtime Smaug Pub Safety"). The page prints "Uniform - Taxed", "Salaried Regular Earnings", "Admin Mayor's Holiday", "Federal Tax Refund", "Overtime Straight Pub Safety". Labels that are not on the page were produced by the model.
5. The Taxes table beside it (Fed Withholding, Fed MED/EE, Fed OASDI/EE, UT Withholding) is not extracted at all. Its columns are filled with a copy of the earnings labels instead.
6. The three deduction tables get each other's labels and wrong numbers. After-tax shows "SelectHealth / EMI / Basic Life" labels over after-tax values; the 27.03 / 137.84 of 401(k) sits on the "Contributory Long-Term Disability" label; the employer-paid 401(k) row holds 12.19 / 50.73 which belong to Long-Term Disability; EMI employer-paid shows 2.44 / 12.2 where the page prints 29.20 / 146.00.
7. TOTALS row is shifted one column: Current shows 2069.65 | 421.03 | 134.25 | 1514.37 | 1514.37. The page prints Total Gross 2,069.65 | Fed Taxable Gross 1,937.92 | Total Taxes 421.03 | Total Deductions 134.25 | Net Pay 1,514.37. The YTD row is shifted the same way and has misread digits.
8. Pay Rate reads 32,032.15, the page prints $2,032.15. Pay Group is blank on the page but holds "Business Unit. SLCO1". Employer cell is the whole header block run together.
9. Correct values (Total Gross 2,069.65, Net Pay 1,514.37, the PTO zeros) are marked Low only because there is no text layer to quote from. And the note "prints only 16 of the 67 labels, wrong template?" is a false alarm for the same reason: the labels cannot be found in a page with no text.
Cause for 4 to 9 (to prove): the scan has no text layer, so everything is read by the model from the picture, and a model that sees a template with slots invents or shifts values. There are no printed words with positions to anchor to.

**What to build (general, no document names):**
a. A scan or image page gets an OCR word layer first (engine/ocr_source.py; check what is installed: Tesseract or the existing OCR route; if nothing usable is installed, say so and stop). Words keep their positions and a confidence.
b. Slots are filled from the page words by geometry (label position, then the value right of it or below it, in its own column). A table slot is filled by column position of its own table, side-by-side tables are separated by the gap between them. The model only confirms or fills what geometry cannot, and any text it returns that is not on the page words is rejected, never written.
c. Row labels in a table come from the page words only. A label never comes from the model's memory or from the template.
d. A scanned page is checked against OCR words (not "no text layer, cannot verify"). A value found in the OCR words at the right place is accepted; where OCR confidence is low it is flagged Unverified, not Low.
e. "prints only X of Y labels, maybe the wrong template" only runs when a text layer or OCR layer exists.
f. Repeated headers (Description | Current | YTD, three times across): each repeat is mapped to its own slot group, with a test.
g. The 401 error: find where it comes from (login expiry, token refresh, a route, or the browser), fix it or say exactly what is needed. I will paste the exact text if I have it.
h. Run every 2.0 template against its matching test PDF. Report, per template, slots filled / slots total / slots wrong / slots flagged although correct. Nothing hard-coded for a document.
Done when: job 187 has no printed value missing and no blank flagged; job 186 has the earnings and taxes tables filled from the page with correct labels, the three deduction tables and the totals in the right columns, and no value is invented; the per-template table is in the report.

## Final report for Round 1
For each of the 7 files: cell-by-cell result against the PDF, rows checked, differences left. For jobs 186 and 187: slots filled / total before and after. What could not be fixed. Commit hash. Then stop and wait for my go-ahead.

---
