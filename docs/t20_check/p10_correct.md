# T20 Phase 10 - correctness verification

## Part 1 - DEV set (153 documents), Phase 0 baseline -> now

invariant | what | AP before | AP now | Org before | Org now | gate (0)
I1 | unread page not named | 0 | 0 | 0 | 0 | met
I2 | shown != printed | 158 | 42 | 392 | 61 | NOT met
I3 | invented words | 129 | 0 | 117 | 18 | NOT met
I7 | junk on scans | 74 | 74 | 197 | 197 | NOT met
I8 | flag sanity | 28 | 0 | 24 | 0 | met
I9 | silent page on Legend | 0 | 0 | 0 | 0 | met
I10 | furniture as value | 6 | 6 | 5 | 5 | NOT met
I15 | quantity/date stored as text | 750 | 154 | 712 | 148 | NOT met
I19 | printed value absent / headings without rows | 258 | 157 | 181 | 120 | NOT met

coverage_check | AP before | AP now | Org before | Org now
printed | 4113 | 4113 | 4113 | 4113
in_cell | 4072 | 4072 | 4069 | 4069
listed | 40 | 40 | 41 | 43
silent | 1 | 1 | 3 | 1
unread_unnamed | 0 | 0 | 0 | 0
text_date | 129 | 129 | 125 | 125
numeric_text | 25 | 25 | 23 | 23
not_checked | 109 | 0 | 90 | 0
joined | 0 | 0 | 128 | 128
dash_text | 111 | 111 | 118 | 118

Above the Phase 0 limit now (limits never loosened): none

## Part 2 - verification examples (owner download, old code -> now)

Cells: before->now. cov = printed amounts silent / listed (coverage_check).

job | download | documents | I1 | I3 | I7 | I8 | I9 | I10 | I15 | I19 | cov silent | cov listed | text dates | not checked | joined ' | ' | lone dash text
238 | as_printed | irs6744_1099NEC_1099K_garcia | 0->0 | 7->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 1->1 | 0->0 | 0->0 | 0->0 | 5->0 | 0->0 | 0->0
238 | organized | irs6744_1099NEC_1099K_garcia | 0->0 | 5->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 5->0 | 0->0 | 0->0
238 | results | owner file + note | 0->0 | 2->2 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 2->0 | 2->0 | 0->2 | 0->0 | 0->0 | 0->0 | 0->0
242 | as_printed | adp_w2_interactive | 0->0 | 45->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 4->0 | 0->0 | 0->0 | 0->0 | 45->0 | 0->0 | 0->0
242 | organized | adp_w2_interactive | 0->0 | 29->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 29->0 | 0->0 | 0->0
242 | results | owner file + note | 1->0 | 67->67 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0
247 | as_printed | pitt_sample_w2 | 0->0 | 0->0 | 3->3 | 6->0 | 0->0 | 0->0 | 9->1 | 1->2 | 0->0 | 0->0 | 1->1 | 0->0 | 0->0 | 23->23
247 | organized | pitt_sample_w2 | 0->0 | 0->0 | 0->0 | 2->0 | 0->0 | 0->0 | 5->1 | 0->0 | 0->0 | 0->0 | 1->1 | 0->0 | 0->0 | 20->20
247 | results | owner file + note | 0->0 | 13->13 | 0->0 | 12->12 | 0->0 | 0->0 | 1->1 | 4->0 | 4->0 | 2->6 | 0->0 | 0->0 | 0->0 | 0->0
248 | as_printed | carson_bank_6pg | 0->0 | 0->0 | 1->1 | 0->0 | 0->0 | 0->0 | 9->0 | 2->2 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0
248 | organized | carson_bank_6pg | 0->0 | 0->0 | 1->1 | 0->0 | 0->0 | 0->0 | 9->0 | 2->2 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0
248 | results | owner file + note | 0->0 | 7->7 | 0->0 | 1->1 | 0->0 | 0->0 | 16->16 | 1->1 | 0->0 | 6->6 | 8->8 | 0->0 | 0->0 | 0->0
252 | as_printed | carson_bank_6pg, flowparse_bank_us, flowparse_neobank, mammoth_2pg | 0->0 | 0->0 | 1->1 | 0->0 | 0->0 | 0->0 | 13->0 | 2->2 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0
252 | organized | carson_bank_6pg, flowparse_bank_us, flowparse_neobank, mammoth_2pg | 0->0 | 0->4 | 1->1 | 0->0 | 0->0 | 0->0 | 14->1 | 2->2 | 0->0 | 0->0 | 1->1 | 0->0 | 0->0 | 0->0
252 | results | owner file + note | 0->0 | 12->12 | 0->0 | 7->7 | 0->0 | 0->0 | 21->21 | 1->1 | 0->0 | 6->6 | 10->10 | 0->0 | 0->0 | 0->0
255 | as_printed | bancofcal_xyz | 0->0 | 0->0 | 0->0 | 2->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 16->16
255 | organized | bancofcal_xyz | 0->0 | 0->0 | 0->0 | 2->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 16->16
255 | results | owner file + note | 0->0 | 21->21 | 0->0 | 2->2 | 0->0 | 0->0 | 2->2 | 0->0 | 0->0 | 5->5 | 2->2 | 0->0 | 0->0 | 0->0
258 | as_printed | isu_paycheck | 0->0 | 3->0 | 0->0 | 1->0 | 0->0 | 0->0 | 2->1 | 2->0 | 1->0 | 0->0 | 0->1 | 0->0 | 0->0 | 0->0
258 | organized | isu_paycheck | 0->0 | 8->3 | 0->0 | 1->0 | 0->0 | 0->0 | 2->1 | 1->1 | 1->0 | 0->0 | 0->1 | 0->0 | 0->0 | 0->0
258 | results | owner file + note | 0->0 | 30->30 | 0->0 | 1->1 | 0->0 | 0->0 | 2->2 | 1->0 | 1->0 | 2->3 | 0->0 | 0->0 | 0->0 | 0->0
261 | as_printed | unm_paystub | 0->0 | 0->0 | 0->0 | 2->0 | 0->0 | 0->0 | 2->0 | 4->4 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0
261 | organized | unm_paystub | 0->0 | 0->0 | 0->0 | 2->0 | 0->0 | 0->0 | 2->0 | 1->1 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0
261 | results | owner file + note | 0->0 | 7->7 | 0->0 | 2->2 | 0->0 | 0->0 | 6->6 | 0->0 | 0->0 | 2->2 | 3->3 | 0->0 | 0->0 | 0->0
269 | as_printed | carson_bank_6pg, flowparse_bank_us, flowparse_neobank | 0->0 | 0->0 | 1->1 | 0->0 | 0->0 | 0->0 | 13->0 | 2->2 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0
269 | organized | carson_bank_6pg, flowparse_bank_us, flowparse_neobank | 0->0 | 0->4 | 1->1 | 0->0 | 0->0 | 0->0 | 14->1 | 2->2 | 0->0 | 0->0 | 1->1 | 0->0 | 0->0 | 0->0
269 | results | owner file + note | 0->0 | 14->14 | 0->0 | 6->6 | 0->0 | 0->0 | 20->20 | 2->2 | 0->0 | 4->4 | 9->9 | 0->0 | 0->0 | 0->0
270 | as_printed | CHQ-001847, CHQ-001848, CHQ-001849, CHQ-001850, CHQ-001851 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0
270 | organized | CHQ-001847, CHQ-001848, CHQ-001849, CHQ-001850, CHQ-001851 | 0->0 | 0->0 | 10->10 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 10->10 | 0->0
271 | as_printed | carson_bank_6pg | 0->0 | 0->0 | 1->1 | 0->0 | 0->0 | 0->0 | 6->0 | 28->2 | 29->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0
271 | organized | carson_bank_6pg | 0->0 | 0->0 | 1->1 | 0->0 | 0->0 | 0->0 | 6->0 | 28->2 | 29->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0
272 | as_printed | scan_carson_bank_6pg | 0->0 | 0->0 | 4->6 | 0->0 | 0->0 | 4->5 | 6->0 | 28->2 | 29->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0
272 | organized | scan_carson_bank_6pg | 0->0 | 0->0 | 4->6 | 0->0 | 0->0 | 3->4 | 6->0 | 28->2 | 29->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0
272 | results | owner file + note | 2->0 | 6->6 | 0->0 | 1->1 | 0->0 | 2->2 | 6->6 | 28->0 | 31->3 | 0->28 | 3->3 | 0->0 | 0->0 | 0->0
274 | as_printed | scan_carson_bank_6pg, mammoth_2pg | 0->0 | 0->0 | 5->6 | 0->0 | 0->0 | 5->5 | 12->0 | 2->2 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0
274 | organized | scan_carson_bank_6pg, mammoth_2pg | 0->0 | 0->0 | 5->6 | 0->0 | 0->0 | 4->4 | 12->0 | 2->2 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0 | 0->0
274 | results | owner file + note | 1->0 | 5->5 | 0->0 | 1->1 | 0->0 | 0->0 | 16->16 | 0->0 | 0->0 | 15->15 | 9->9 | 0->0 | 0->0 | 0->0
