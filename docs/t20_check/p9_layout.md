# T20 Phase 9 - layout verification

## Part 1 - DEV set (153 documents), Phase 0 baseline -> now

invariant | what | AP before | AP now | Org before | Org now | gate (0)
I4 | columns vs page edges | 220 | 39 | 91 | 28 | NOT met
I5 | same line same row / order | 655 | 826 | 612 | 644 | NOT met
I6 | style vs page | 2792 | 137 | 2972 | 115 | NOT met
I11 | merged numbers | 2145 | 0 | 0 | 0 | met
I12 | alignment per column | 2605 | 0 | 1527 | 2 | NOT met
I13 | shallowest label indented | 119 | 0 | 17 | 0 | met
I14 | one-line text wrapped | 502 | 4 | 220 | 18 | NOT met
I16 | widths / cut text | 1610 | 0 | 1619 | 0 | met
I17 | Organized vs As Printed | 4993 | 4964 | - | - | NOT met
I18 | column ceiling | 126 | 120 | 97 | 70 | NOT met

property | AP before | AP now | Org before | Org now
documents | 153 | | 153 |
columns used (all sheets) | 1326 | 1191 | 1116 | 973
merged ranges holding a figure | 2145 | 0 | 0 | 0
sheets without any column width | 0 | 0 | 0 | 0
AP documents with MORE columns than Phase 0: 8: BS-2023-YE_5532a8cc 4->6, BS-2024-INTERIM_2337b491 5->6, BS-2024-Q2_4bae7558 4->5, cfpb_poster_a4f240af 10->16, fdic_checks_505e2fb0 6->7, irs_1099int_factsheet_eba7236d 7->8, oregon_invoice_7d9a8bf9 5->6, ou_check_stub_scan_48143d7b 10->16
Org documents with MORE columns than Phase 0: 0

Above the Phase 0 limit now (limits never loosened): as_printed I5 826>655, organized I5 644>612

## Part 2 - verification examples (owner download, old code -> current build of the same sources)

job | download | DEV documents | widest sheet (cols) | merged figures | I4 | I5 | I6 | I11 | I12 | I13 | I14 | I16 | I17
253 | as_printed | cfpb_handout | 6->5 | 0->0 | 1->1 | 1->1 | 1->0 | 0->0 | 3->0 | 0->0 | 0->0 | 10->0 | -->0
253 | organized | cfpb_handout | 4->4 | 0->0 | 0->0 | 1->1 | 1->0 | 0->0 | 8->0 | 0->0 | 0->0 | 10->0 | -->0
253 | I17 pair | | | | 0->0
254 | as_printed | flowparse_card_us | 4->4 | 0->0 | 0->0 | 2->1 | 37->0 | 0->0 | 8->0 | 0->0 | 2->0 | 12->0 | -->0
254 | organized | flowparse_card_us | 4->4 | 0->0 | 0->0 | 1->1 | 36->0 | 0->0 | 2->0 | 0->0 | 0->0 | 10->0 | -->0
254 | I17 pair | | | | 1->1
255 | as_printed | bancofcal_xyz | 3->3 | 19->0 | 0->0 | 3->3 | 0->0 | 19->0 | 12->0 | 9->0 | 0->0 | 10->0 | -->0
255 | organized | bancofcal_xyz | 3->3 | 0->0 | 0->0 | 3->3 | 3->0 | 0->0 | 24->0 | 0->0 | 1->0 | 10->0 | -->0
255 | I17 pair | | | | 0->0
256 | as_printed | tcnj_financials | 9->5 | 9->0 | 5->0 | 1->1 | 0->0 | 9->0 | 0->0 | 3->0 | 0->0 | 10->0 | -->0
256 | organized | tcnj_financials | 6->6 | 0->0 | 0->1 | 1->1 | 4->0 | 0->0 | 6->0 | 0->0 | 0->0 | 11->0 | -->0
256 | I17 pair | | | | 1->0
257 | as_printed | mobile_vendor_list_8pg | 12->12 | 17->0 | 0->0 | 30->30 | 184->0 | 17->0 | 164->0 | 0->0 | 0->0 | 10->0 | -->0
257 | organized | mobile_vendor_list_8pg | 14->14 | 0->0 | 0->0 | 62->0 | 573->0 | 0->0 | 148->0 | 0->0 | 1->0 | 10->0 | -->0
257 | I17 pair | | | | 445->445
270 | as_printed | CHQ-001847, CHQ-001848, CHQ-001849, CHQ-001850, CHQ-001851 | 3->3 | 0->0 | 0->0 | 5->0 | 20->0 | 0->0 | 40->0 | 0->0 | 10->0 | 10->0 | -->0
270 | organized | CHQ-001847, CHQ-001848, CHQ-001849, CHQ-001850, CHQ-001851 | 7->6 | 0->0 | 3->10 | 0->0 | 20->0 | 0->0 | 5->0 | 0->0 | 4->0 | 11->0 | -->0
270 | I17 pair | | | | 0->0
272 | as_printed | scan_carson_bank_6pg | 13->12 | 82->0 | 5->0 | 12->15 | 0->0 | 82->0 | 20->0 | 2->0 | 1->0 | 10->0 | -->0
272 | organized | scan_carson_bank_6pg | 5->5 | 0->0 | 0->0 | 6->40 | 0->0 | 0->0 | 25->0 | 0->0 | 1->2 | 10->0 | -->0
272 | I17 pair | | | | 13->63
273 | as_printed | mammoth_2pg, mobile_vendor_list_8pg | 12->12 | 17->0 | 0->0 | 32->32 | 190->0 | 17->0 | 167->0 | 0->0 | 0->0 | 10->0 | -->0
273 | organized | mammoth_2pg, mobile_vendor_list_8pg | 14->14 | 0->0 | 0->0 | 64->2 | 579->0 | 0->0 | 153->0 | 0->0 | 1->0 | 10->0 | -->0
273 | I17 pair | | | | 445->445
274 | as_printed | scan_carson_bank_6pg, mammoth_2pg | 17->12 | 174->0 | 7->0 | 17->17 | 5->0 | 174->0 | 41->0 | 2->0 | 4->0 | 10->0 | -->0
274 | organized | scan_carson_bank_6pg, mammoth_2pg | 5->5 | 0->0 | 0->0 | 39->42 | 5->0 | 0->0 | 43->0 | 0->0 | 3->2 | 10->0 | -->0
274 | I17 pair | | | | 63->63

## Part 3 - rules fixed in Phase 9 (measured on the only DEV documents they can change)
- I12 Organized 2 -> 0: `scan_rules` put a misread scan "date" back to text after the alignment pass, keeping the date's right alignment (isu_paycheck, photo_carson_bank_6pg rebuilt in docs/t20_check/p9_tmp; every other invariant equal).
- I4 As Printed 39 -> 38: an icon glyph (private-use character) at the margin on the title row made columns A/B "share a row", so the fold kept the margin column (example 253 = cfpb_handout: widest sheet 5 -> 4 columns, labels in one column). 1 of 153 DEV documents has glyph-only words (tools/t20_p9_glyphs.py); rebuilt in docs/t20_check/p9_glyph, every other invariant equal; Organized unchanged.
- DEV now, AP / Org: I4 38 / 28 · I5 826 / 644 · I6 137 / 115 · I11 0 / 0 · I12 0 / 0 · I13 0 / 0 · I14 4 / 18 · I16 0 / 0 · I17 4964 · I18 120 / 70.
