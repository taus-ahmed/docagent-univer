# Real documents: are all figures there, and is any invented? (run T17, phase 2)

35 real public documents, and pictures made from 16 of them (150-200 dpi, noise, slight turn).
No hand labels: a figure printed in the file's text must be in the download, and a figure in the
download must be printed. "Missing, not said" = not in a cell and not on the Layout check.

**Not measured: template and no-template on most of these.** The Gemini credit ran out (HTTP 402).
No-template has 13 documents plus 2 that cannot be checked, the template path 6, no scan has either.
Some of those 13 were cut off half way by the 402, so their missing counts are too high.

## Result

| what | Organized | As Printed |
|---|---|---|
| digital files (30): figures printed | 1,912 | 1,912 |
| in a cell | 1,884 | 1,890 |
| on the Layout check | 17 | 11 |
| missing, not said | 11 | 11 |
| **invented, not flagged** | **0** | **0** |
| pictures (15): figures printed | 828 | 828 |
| in a cell | 795 | 799 |
| missing, not said | 28 | 27 |
| **invented, not flagged** | **1** (counted 4) | **1** (counted 4) |
| invented, flagged | 29 | 29 |

- The 11 "missing" on digital files that were looked at are all text drawn over text in the file itself, which the checker reads wrongly.
- Of the 4 "invented, not flagged" on pictures, 3 are the year in a logo: really printed, only not as text. **The one real fault: a phone photo where both OCR readers read 228.08 as 228.06.** With the model as a third reader it might be caught: not measured.
- 24 of the missing figures on pictures come from that one photo: most are in the sheet, misread and flagged.
- Three documents (6 rows "no truth") cannot be checked this way: their hidden text is not what the page shows.

## The worst findings

| # | found on | class | what happened | state |
|---|---|---|---|---|
| 1 | two-page bank statement, no template | one table described twice by the model | both copies had one name, so one page's rows overwrote the other's: **37 of 48 rows lost** (flagged NEEDS ATTENTION) | fixed, tested on invented data; the live re-run waits for credit |
| 2 | merchant statement, no template | dated table over two pages, ending in undated lines | the second page's 18 rows were left out (flagged) | fixed |
| 3 | financial statement, scan | comma read as a point | 1,360 written as 1.360, not flagged, in three cells | fixed: flagged |
| 4 | card statement, Organized | label column taken for a box | labels of 6 figures written below, away from their figures | fixed |
| 5 | phone photo of a statement | a wrong "repair" of a figure | $4,318.75 read as $4.318.75 was rewritten as $4.31875, not flagged (invented example) | fixed |
| 6 | phone photo of a statement | both readers agree on a wrong digit | 1 figure, not flagged | **open** |
| 7 | pay slip scan of poor quality | unreadable picture | the OCR gets 39 of 64 figures right; some wrong ones are not flagged, how many is unknown (no truth) | **open: this kind of scan needs a person** |
| 8 | long statements, no template | the model leaves out rows | flagged NEEDS ATTENTION, not corrected | open, needs credit to work on |
| 9 | brokerage statement, no template | "one region per table" | rows of a second list with the same headings left out (flagged) | by design |
| 10 | forms with text drawn over text | the file itself | figures cannot be separated; flagged | cannot be fixed here |

## All totals

| download | pages | documents | numbers printed | in the download | listed | missing, not said | GARBAGE silent | garbage flagged |
|---|---|---|---|---|---|---|---|---|
| as_printed | digital | 30 | 1912 | 1890 | 11 | 11 | 0 | 1 |
| as_printed | no truth | 6 | 166 | 74 | 10 | 82 | 165 | 88 |
| as_printed | scan | 15 | 828 | 799 | 2 | 27 | 4 | 29 |
| notemplate | digital | 13 | 1130 | 843 | 0 | 287 | 2 | 14 |
| notemplate | no truth | 2 | 77 | 27 | 0 | 50 | 86 | 12 |
| regular | digital | 30 | 1912 | 1884 | 17 | 11 | 0 | 1 |
| regular | no truth | 6 | 166 | 73 | 10 | 83 | 165 | 89 |
| regular | scan | 15 | 828 | 795 | 5 | 28 | 4 | 29 |
| template | digital | 6 | 519 | 447 | 0 | 72 | 1 | 0 |

## Every document

No workbook, because the model could not be asked: adp_w2_interactive, bancofcal_xyz, bancofcal_xyz.scan, cfpb_handout, fiserv_merchant_5pg.scan, flowparse_bank_us, flowparse_bank_us.scan, flowparse_cafe, flowparse_card_us, flowparse_card_us.scan, flowparse_invoice_tax, flowparse_invoice_tax.scan, flowparse_neobank, flowparse_po, flowparse_po.scan, idaho_travel_summary.scan, irs6744_1099NEC_1099K_garcia.scan, irs6744_w2_mcguire, irs6744_w2_mcguire.scan, irs_w2_2012, irs_w2_mod11, isu_paycheck.scan, mammoth_2pg.scan, mobile_vendor_list_8pg, ou_check_stub, ou_check_stub.scan, photo_carson_bank_6pg, saltlake_paycheck.scan, sc_read_pay_stub, scan_carson_bank_6pg, tcnj_financials.scan, unm_paystub, unm_paystub.scan, utah_paystub_2, utah_paystub_2.scan, wsu_invoice_2pg.

| document | download | numbers printed | in the download | only on the Layout check | missing, not said | GARBAGE silent | garbage flagged |
|---|---|---|---|---|---|---|---|
| irs6744_1099NEC_1099K_garcia | template | 33 | 27 | 0 | 6 | 0 | 0 |
| irs6744_1099NEC_1099K_garcia | notemplate | 33 | 27 | 0 | 6 | 0 | 0 |
| irs6744_1099NEC_1099K_garcia | regular | 33 | 33 | 0 | 0 | 0 | 0 |
| irs6744_1099NEC_1099K_garcia | as_printed | 33 | 33 | 0 | 0 | 0 | 0 |
| irs6744_brokerage_1099DIV_MISC_INT_B | template | 44 | 39 | 0 | 5 | 0 | 0 |
| irs6744_brokerage_1099DIV_MISC_INT_B | notemplate | 44 | 39 | 0 | 5 | 0 | 0 |
| irs6744_brokerage_1099DIV_MISC_INT_B | regular | 44 | 43 | 1 | 0 | 0 | 0 |
| irs6744_brokerage_1099DIV_MISC_INT_B | as_printed | 44 | 43 | 1 | 0 | 0 | 0 |
| irs_1098_joe_angela | template | 18 | 16 | 0 | 2 | 0 | 0 |
| irs_1098_joe_angela | notemplate | 18 | 16 | 0 | 2 | 0 | 0 |
| irs_1098_joe_angela | regular | 18 | 17 | 1 | 0 | 0 | 0 |
| irs_1098_joe_angela | as_printed | 18 | 18 | 0 | 0 | 0 | 0 |
| acu_how_to_read | template | 51 | 40 | 0 | 11 | 0 | 0 |
| acu_how_to_read | notemplate | 51 | 40 | 0 | 11 | 0 | 0 |
| acu_how_to_read | regular | 51 | 49 | 1 | 1 | 0 | 0 |
| acu_how_to_read | as_printed | 51 | 49 | 0 | 2 | 0 | 0 |
| carson_bank_6pg | template | 187 | 182 | 0 | 5 | 0 | 0 |
| carson_bank_6pg | notemplate | 187 | 180 | 0 | 7 | 0 | 0 |
| carson_bank_6pg | regular | 187 | 183 | 4 | 0 | 0 | 0 |
| carson_bank_6pg | as_printed | 187 | 187 | 0 | 0 | 0 | 0 |
| fidelity_brokerage | template | 186 | 143 | 0 | 43 | 1 | 0 |
| fidelity_brokerage | notemplate | 186 | 120 | 0 | 66 | 0 | 0 |
| fidelity_brokerage | regular | 186 | 181 | 0 | 5 | 0 | 0 |
| fidelity_brokerage | as_printed | 186 | 181 | 1 | 4 | 0 | 0 |
| fiserv_merchant_5pg | notemplate | 298 | 215 | 0 | 83 | 0 | 0 |
| fiserv_merchant_5pg | regular | 298 | 298 | 0 | 0 | 0 | 0 |
| fiserv_merchant_5pg | as_printed | 298 | 298 | 0 | 0 | 0 | 0 |
| flowparse_bank_us | regular | 48 | 48 | 0 | 0 | 0 | 0 |
| flowparse_bank_us | as_printed | 48 | 48 | 0 | 0 | 0 | 0 |
| flowparse_neobank | regular | 44 | 44 | 0 | 0 | 0 | 0 |
| flowparse_neobank | as_printed | 44 | 44 | 0 | 0 | 0 | 0 |
| mammoth_2pg | notemplate | 127 | 43 | 0 | 84 | 0 | 0 |
| mammoth_2pg | regular | 127 | 127 | 0 | 0 | 0 | 0 |
| mammoth_2pg | as_printed | 127 | 127 | 0 | 0 | 0 | 0 |
| cfpb_handout | regular | 27 | 27 | 0 | 0 | 0 | 0 |
| cfpb_handout | as_printed | 27 | 27 | 0 | 0 | 0 | 0 |
| flowparse_card_us | regular | 42 | 42 | 0 | 0 | 0 | 0 |
| flowparse_card_us | as_printed | 42 | 42 | 0 | 0 | 0 | 0 |
| bancofcal_xyz | regular | 79 | 78 | 1 | 0 | 0 | 0 |
| bancofcal_xyz | as_printed | 79 | 78 | 1 | 0 | 0 | 0 |
| tcnj_financials | notemplate | 32 | 31 | 0 | 1 | 0 | 14 |
| tcnj_financials | regular | 32 | 32 | 0 | 0 | 0 | 0 |
| tcnj_financials | as_printed | 32 | 32 | 0 | 0 | 0 | 0 |
| mobile_vendor_list_8pg | regular | 280 | 280 | 0 | 0 | 0 | 0 |
| mobile_vendor_list_8pg | as_printed | 280 | 280 | 0 | 0 | 0 | 0 |
| isu_paycheck | notemplate | 70 | 23 | 0 | 47 | 18 | 9 |
| isu_paycheck | regular | 70 | 29 | 0 | 41 | 19 | 14 |
| isu_paycheck | as_printed | 70 | 30 | 0 | 40 | 20 | 13 |
| ou_check_stub | regular | 9 | 2 | 7 | 0 | 0 | 0 |
| ou_check_stub | as_printed | 9 | 2 | 7 | 0 | 0 | 0 |
| saltlake_paycheck | notemplate | 7 | 4 | 0 | 3 | 68 | 3 |
| saltlake_paycheck | regular | 7 | 6 | 1 | 0 | 69 | 25 |
| saltlake_paycheck | as_printed | 7 | 6 | 1 | 0 | 69 | 25 |
| unm_paystub | regular | 38 | 38 | 0 | 0 | 0 | 0 |
| unm_paystub | as_printed | 38 | 38 | 0 | 0 | 0 | 0 |
| utah_paystub_2 | regular | 31 | 31 | 0 | 0 | 0 | 1 |
| utah_paystub_2 | as_printed | 31 | 31 | 0 | 0 | 0 | 1 |
| photo_carson_bank_6pg | regular | 187 | 162 | 1 | 24 | 2 | 24 |
| photo_carson_bank_6pg | as_printed | 187 | 163 | 1 | 23 | 2 | 24 |
| scan_carson_bank_6pg | regular | 187 | 184 | 3 | 0 | 2 | 3 |
| scan_carson_bank_6pg | as_printed | 187 | 187 | 0 | 0 | 2 | 3 |
| adp_w2_interactive | regular | 7 | 7 | 0 | 0 | 0 | 0 |
| adp_w2_interactive | as_printed | 7 | 7 | 0 | 0 | 0 | 0 |
| irs6744_w2_mcguire | regular | 35 | 34 | 1 | 0 | 0 | 0 |
| irs6744_w2_mcguire | as_printed | 35 | 34 | 1 | 0 | 0 | 0 |
| irs_w2_2012 | regular | 32 | 32 | 0 | 0 | 0 | 0 |
| irs_w2_2012 | as_printed | 32 | 32 | 0 | 0 | 0 | 0 |
| irs_w2_mod11 | regular | 34 | 34 | 0 | 0 | 0 | 0 |
| irs_w2_mod11 | as_printed | 34 | 34 | 0 | 0 | 0 | 0 |
| pitt_sample_w2 | notemplate | 65 | 53 | 0 | 12 | 0 | 0 |
| pitt_sample_w2 | regular | 65 | 61 | 1 | 3 | 0 | 0 |
| pitt_sample_w2 | as_printed | 65 | 62 | 0 | 3 | 0 | 0 |
| irs6744_1099R_ssa1099 | notemplate | 37 | 32 | 0 | 5 | 0 | 0 |
| irs6744_1099R_ssa1099 | regular | 37 | 34 | 1 | 2 | 0 | 0 |
| irs6744_1099R_ssa1099 | as_printed | 37 | 34 | 1 | 2 | 0 | 0 |
| idaho_travel_summary | notemplate | 0 | 0 | 0 | 0 | 2 | 0 |
| idaho_travel_summary | regular | 0 | 0 | 0 | 0 | 0 | 0 |
| idaho_travel_summary | as_printed | 0 | 0 | 0 | 0 | 0 | 0 |
| oregon_invoice | notemplate | 52 | 47 | 0 | 5 | 0 | 0 |
| oregon_invoice | regular | 52 | 47 | 5 | 0 | 0 | 0 |
| oregon_invoice | as_printed | 52 | 47 | 5 | 0 | 0 | 0 |
| flowparse_invoice_tax | regular | 31 | 31 | 0 | 0 | 0 | 0 |
| flowparse_invoice_tax | as_printed | 31 | 31 | 0 | 0 | 0 | 0 |
| wsu_invoice_2pg | regular | 9 | 9 | 0 | 0 | 0 | 0 |
| wsu_invoice_2pg | as_printed | 9 | 9 | 0 | 0 | 0 | 0 |
| sc_read_pay_stub | regular | 2 | 1 | 1 | 0 | 0 | 0 |
| sc_read_pay_stub | as_printed | 2 | 1 | 1 | 0 | 0 | 0 |
| flowparse_po | regular | 26 | 26 | 0 | 0 | 0 | 0 |
| flowparse_po | as_printed | 26 | 26 | 0 | 0 | 0 | 0 |
| flowparse_cafe | regular | 17 | 17 | 0 | 0 | 0 | 0 |
| flowparse_cafe | as_printed | 17 | 17 | 0 | 0 | 0 | 0 |
| saltlake_paycheck.scan | regular | 7 | 5 | 2 | 0 | 0 | 0 |
| saltlake_paycheck.scan | as_printed | 7 | 5 | 2 | 0 | 0 | 0 |
| isu_paycheck.scan | regular | 70 | 28 | 0 | 42 | 14 | 20 |
| isu_paycheck.scan | as_printed | 70 | 28 | 0 | 42 | 13 | 20 |
| unm_paystub.scan | regular | 38 | 38 | 0 | 0 | 0 | 0 |
| unm_paystub.scan | as_printed | 38 | 38 | 0 | 0 | 0 | 0 |
| utah_paystub_2.scan | regular | 31 | 31 | 0 | 0 | 0 | 1 |
| utah_paystub_2.scan | as_printed | 31 | 31 | 0 | 0 | 0 | 1 |
| ou_check_stub.scan | regular | 3 | 3 | 0 | 0 | 63 | 30 |
| ou_check_stub.scan | as_printed | 3 | 3 | 0 | 0 | 63 | 30 |
| flowparse_bank_us.scan | regular | 48 | 48 | 0 | 0 | 0 | 0 |
| flowparse_bank_us.scan | as_printed | 48 | 48 | 0 | 0 | 0 | 0 |
| mammoth_2pg.scan | regular | 103 | 103 | 0 | 0 | 0 | 0 |
| mammoth_2pg.scan | as_printed | 103 | 103 | 0 | 0 | 0 | 0 |
| flowparse_card_us.scan | regular | 42 | 42 | 0 | 0 | 0 | 0 |
| flowparse_card_us.scan | as_printed | 42 | 42 | 0 | 0 | 0 | 0 |
| bancofcal_xyz.scan | regular | 22 | 21 | 0 | 1 | 0 | 0 |
| bancofcal_xyz.scan | as_printed | 22 | 21 | 0 | 1 | 0 | 0 |
| tcnj_financials.scan | regular | 17 | 14 | 0 | 3 | 0 | 1 |
| tcnj_financials.scan | as_printed | 17 | 14 | 0 | 3 | 0 | 1 |
| flowparse_invoice_tax.scan | regular | 31 | 31 | 0 | 0 | 0 | 0 |
| flowparse_invoice_tax.scan | as_printed | 31 | 31 | 0 | 0 | 0 | 0 |
| irs6744_w2_mcguire.scan | regular | 35 | 34 | 1 | 0 | 0 | 0 |
| irs6744_w2_mcguire.scan | as_printed | 35 | 34 | 1 | 0 | 0 | 0 |
| irs6744_1099NEC_1099K_garcia.scan | regular | 33 | 33 | 0 | 0 | 0 | 0 |
| irs6744_1099NEC_1099K_garcia.scan | as_printed | 33 | 33 | 0 | 0 | 0 | 0 |
| flowparse_po.scan | regular | 26 | 26 | 0 | 0 | 0 | 0 |
| flowparse_po.scan | as_printed | 26 | 26 | 0 | 0 | 0 | 0 |
| idaho_travel_summary.scan | regular | 0 | 0 | 0 | 0 | 0 | 0 |
| idaho_travel_summary.scan | as_printed | 0 | 0 | 0 | 0 | 0 | 0 |
| fiserv_merchant_5pg.scan | regular | 28 | 28 | 0 | 0 | 0 | 0 |
| fiserv_merchant_5pg.scan | as_printed | 28 | 28 | 0 | 0 | 0 | 0 |
