# RUN T14 progress

Gate: `python tools/t11_gate.py --ids M2,F5,R2,R4,N1,D1,A8b,S1,S3b,S5,P1,M1,G1,AUD,DEP,V2,V4`
(gate extended in T14: reads this file last; ids like AUD/DEP accepted.)

## Step 0 (session 1, 2026-12-02)
- key present; local_docs present (DocAgent_testdocs, job_records, t11, t5, t7b, templates xlsx).
- Base commit b5e46ae. Pre-existing uncommitted: backend/engine/page_model.py, tests/reports/latest.json/.md, tests/reports/latest-notemplate-incomplete.json (G1 looks at them; not touched).

## Spending (T14, all sessions)
- recording: 0 calls, $0.00 of 60 calls (running total 0)
- budget trials: $0.00 of $2.00 (running total $0.00)

## Items
- batch 1 (M2 plans, tools/t11_record.py --plans --no-skip, ledger local_docs/t11/spend_t14.json): 21 calls, $0.070 (carson 7, vendor list 12, saltlake 2); running total 21 calls, $0.070
- batch 2 (M2 harness no-template re-record, 3 documents): 6 calls, about $0.06 (estimate: the harness recorder stores no cost; ~1-page documents, 2 calls each like bank_us at $0.021); running total 27 calls, about $0.13

## Stage A - M2
- Plans recorded with the S4 skip OFF (every page asked): carson 6 pages (7 calls), vendor list 8 pages (12 calls, p3's model plan failed validation -> fallback), saltlake 1 page planned (p2 has no text lines, never asked).
- S4 judged (tools/t11_plans_compare.py, T11_PLANS_TAGS=_t14m2; out E:\docagent_t14\m2_plans_compare.json): on ALL 15 planned pages the layout from the model plan is IDENTICAL to the geometry layout (the layout overrides the model plan: 'model_plan_disagreed_geometry_used', +1 flag each); the skip fires on 8 pages (carson p1,p5; vendor p3-p6,p8; saltlake p1) and is right on all 8. On the 7 pages where geometry does not validate (carson p2,p3,p4,p6; vendor p1,p2,p7) the model plan ALSO changes nothing - noted for S5 (those calls buy nothing today).
- No-template harness: EXP-2024-0081, PAYSLIP-EMP-0007-APR2024, PAYSLIP-EMP-0012-APR2024 re-recorded (6 new cache entries in tests/llm_cache). Full no-template replay now: all 10 scored, cache 20 hits / 0 misses, extraction 95.4%, invented 0.0%, defect rate 0.0%.
ITEM M2: DONE - plans recorded for carson (6 pages), vendor list (8), saltlake (1 of 2; p2 has no text lines) with the skip off, 21 live calls $0.070; S4 skip judged: model-plan layout identical to geometry on all 15 pages, skip fires on 8 and is right on all 8; the 3 unscored no-template documents re-recorded (6 calls), no-template replay 10/10 scored, 0 misses, 95.4%, invented 0.

## Stage B - F5 work log (session 1)
Base: replay of the T11 real answers at 975fc16 (tag replay_t14base; flags per probe carson 11, saltlake 28, bancofcal 19, W-2 19, UNM 9, vendor 3, garcia 2, utah 1, neobank 1, 1098 1, bank_us 0, mammoth 0 = 94; same as T11).
Commits 497253e + next. Values identical after every step (tools/t11_valdiff.py: 2,783 compared, 0 changed/added/removed).
False causes found and fixed by class (flag, probe evidence):
- column bands read from a heading line printed AFTER the table's first row (another table's heading): carson ACCOUNT ACTIVITY SUMMARY x4 + Credits x2 judged against p4's 'Tran Date Post Date Amount Description'; W-2 Box 12 x14 judged against a later line. Now bands only from a heading line above the first row.
- a linked account's own table flagged 'read from the section of account 3216': carson p4 READY RESERVE loan (account 3216 inside statement 6547), both rows of TRANSACTIONS_2 from that section, account 6547's rows in other tables. Now a table every row of which is one other account's section is that section's table (note), when another table holds the statement's own rows.
- 'Your Payment Will Be DebitedOn' 08/26/2019 typed money ('payment'): a label ending '<verb>ed on' / 'until' / 'since' names a date.
- year totals compared with a period's rows: carson 'Late Charges Due 0.54' vs 'Total Fees Charged In 2019 $0.54'.
- a band's own printed total line held as a row summed into itself: bancofcal 8 (Total fixed assets / other assets / long-term liabilities / owner's equity rows), carson 'Total: 31 14.09' (9.59 + 4.50 = 14.09). First judged true for carson, re-judged: the rows reproduce what the page prints and the arithmetic is consistent.
- form box label runs: garcia FILER'S TIN - the quote's line also prints the next box's 'OMB No. 1545-2205', taken as one label stretching over both boxes. Each run of adjacent label words is its own box.
- a value wrapped in its own column beside its label block: garcia 1099-K title 'Payment Card and Third Party Network Transactions' (4 lines).
- checkbox state: 1098 'CORRECTED (if checked)' = 'unchecked' grounded by the '[ ]' marker before the label.
- 'template columns' flag on NO-template runs (vendor 'Vendor Name', utah 'Description', neobank 4, bancofcal 'Description','Amount'): the model named the columns; each such heading now carries the existing 'page prints no heading - please check it' mark.
- one printed line split by the text layer: W-2 year '202'+'6' (last digit in another font, glyphs touching), W-2 box 14 '14C' printed 4 pt above 'Executive Misc'.
- a figure printed in the slot's own label: W-2 'Note: ... Not to Exceed $176,100' empty_flagged.
- nil '-' printed under both year columns: bancofcal 8 - the placement check took the first dash for both cells; then a centred nil mark is in its column between the previous column's figures and its own figures' end.
Kept as TRUE: vendor 2 (model read the NEXT group's vendor for invoice 562900 at the top of p4; the page's group line - bottom of p3 - was written; the code's design keeps the discarded model reading visible); bancofcal 2 (the page's own totals do not balance: 341,997 vs 300,370, the page prints 'Balance 41,627'); W-2 1 ('*Additional 0.9% for compensation exceeding $200,000' in an amount slot - the label sentence, not an amount).
Utah cut-off '12': not in this recording (utah base flag was only the 'template columns' one; Federal Tax $12 is read whole here) - staging only.
After (replay_t14f5b): carson 0, bancofcal 2, W-2 1, vendor 2, garcia 0, 1098 0, utah 0, neobank 0, bank_us 0, mammoth 0, UNM 9 and saltlake 27 not yet reviewed.
Session 1, continued (commits bb67647, and the F5 tests commit):
- UNM: Leave table headings centred over wide columns ('Annual Leave' left of 'Leave Type', '127.24' right of 'Balance') - outer columns are open on their outer side (a swapped value still crosses the inner bound); 'Document Type' = 'Direct Deposit' printed stacked at one left edge ('Direct' / 'Deposit') - grounded by that spelling. Kept TRUE: 4 'column cleared' (the model copied Current into YTD columns the page does not print; the drop is recorded, never silent).
- saltlake (OCR'd, annotated scan: yellow boxes over rows, coloured circles over totals - page looked at, E:\docagent_t14\f5\salt_p2.png, OCR text E:\docagent_t14\f5\salt_ocr.txt): FALSE fixed: net pay check ignored the printed TOTAL TAXES (2,069.65 - 421.03 - 134.25 = 1,514.37; taxes total read '(421.03)' through the circle, compared by absolute value); 'Net Pay Distribution Advice #' typed money ('#' names a number); 5 'columns not in template' flags from side-by-side bands sharing one heading line (HOURS AND EARNINGS | TAXES; three deduction bands each 'Description Current YTD'). FALSE NOT fixed: 'City, State Zip Code' empty_flagged (the quote runs on into the next box's 'Pay Rate: ...'; the fix changes which slots are re-asked, the recorded retry prompt no longer matches (2 retry misses, 3 values moved) - needs a live re-record, reverted); '+ Earned' x2 (OCR reads 'Eamed', rn->m; a fix would WRITE a value now rejected - a value change, owner decision); NET PAY 1,514.37 (OCR '1,514.37)' - the circle's edge; an unbalanced bracket is deliberately not a number). TRUE kept: Pay Rate x3 ('52,032.15' - the page prints '$2,032.15'); circled/boxed values OCR cannot read (661.25 '66125(', 2.52, 10,958.56 'U,FS8.56', 2,332.58, 685.94 '685-94' x2); H&E row cells under the yellow box edges x5 (Uniform - Taxed, 187.50, Federal Tax Refund x2, 54.25); BEFORE-TAX rows sum 131.82 vs printed 131.73 (a wrong row); H&E Total Current 538.75 (the hours YTD figure in the wrong slot).
- Tests: tests/test_t14_f5_flags.py 34 synthetic (3 per rule where the rule is a pure function); tests importing the changed modules 1,427 passed 0 failed (one regression found on the way and fixed: a value printed ONCE claimed by two cells is judged on that copy - test_q_phase2_fixes); harness replay templated 98.7% (= before), no-template 95.4% (= before), invented 0.
Flags before -> after (replay of the same recorded answers, values 2,783 identical): carson 11 -> 0, saltlake 28 -> 20, bancofcal 19 -> 2, W-2 19 -> 1, UNM 9 -> 4, vendor 3 -> 2, garcia 2 -> 0, utah 1 -> 0, neobank 1 -> 0, 1098 1 -> 0, bank_us 0, mammoth 0. Total 94 -> 29.
Staging flags NOT reproduced by the recordings (not touched; owner re-upload): '$3,005.93 in no cell', bank_us account number 'more than one piece', 9 'A check failed' on zero values, DRAFT on bank_us / neobank / 1098, utah cut-off '12'.
ITEM F5: DONE - all 94 flags on the 12 probes reviewed (reason, rule, evidence, true/false in the log above); false causes fixed by class in 497253e, edd7794, bb67647 + tests commit (16 rules, 34 synthetic tests); flags 94 -> 29, every remaining one TRUE except 4 saltlake false flags left with the reason (retry re-record needed / fix would change a value / OCR bracket); values identical (2,783 compared, 0 changed); harness 98.7% / 95.4% unchanged; staging-only flags listed.
NEXT: R2
