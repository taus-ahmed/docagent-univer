# RUN T21 run 12: E2 (titles and headings cut one word per cell), cause and fix, NOT committed

Patch: `docs/t21_check/p1r12_e2_engine.patch` (structure_geometry `tag_beside`, structure_engine `_hidden_tags` and
`_page_grid`). Tests: `p1r12_e2_test.py.txt` (copy to `tests/test_t21_p1_white_text.py`).
One more line by hand, in `as_printed._unit_break`:
`if G.hidden_tag(a, page) != G.hidden_tag(b, page):` -> `if G.tag_beside(a, b, page):`

CAUSE (both downloads): `hidden_tag` (RUN T8) calls any white word of 2-4 letters, not on a drawn filled box, a
margin tag and cuts it from its line. `tools/t21_tag_list.py` over DEV: 51 tags in 6 documents, 51 of 51 wrong - the
next word is white too, half a character away (`Loan` | `Costs`, `This is` | `a sample ...`). It also made Organized
insert a tag column and (second fault) `_page_grid` moved a level right-hand row onto a row whose columns a table's
headings already held; `_no_two_cells_in_one_place` then pushed those headings one column right, off their figures
(H25E: `Others` over the borrower-paid amounts). 99 "two cells at" lines in 5 Organized workbooks come from this.

RULE: a tag is white BESIDE PRINTED words; white beside white is one run. A level row joins another only when its
columns are free of EVERY cell there.

MEASURED on the 8 documents matching cfpb|SampleBill|fiserv (both downloads; base = dev1 As Printed, dev0 Organized):
- columns, As Printed: H25B 20->16, H25E 16->13, H24B 20->10, fiserv 24(25)->16, SampleBill 22->16;
  Organized: H25B 19->10, H25E 13->7, H24B 18->7, fiserv 11->10, SampleBill 12->10. None wider.
- better: I23 Organized 18->0 (H25E 17->0, H25B 1->0), I5 11 doc/downloads, I18 8, I19 10, I21 8.
- worse: fiserv As Printed I4 2->7 and I5 3->5, fiserv Organized I21 102->103, H25E As Printed I4 0->1 and I23 0->1.
  NOT classified yet.
- "two cells at": 99 lines -> 3.

WHY NOT COMMITTED: words are lost (`tools/t21_word_loss.py`). With whole lines back, the paragraph rule
(`INCLUDE_PARAGRAPHS` off, T8) recognises the sentences and leaves them out, listed on Layout check. In Organized that
is the design. As Printed must keep printed prose (the prompt's precedence rule 1), and the loan estimate's sentence
carries `$180,000` and `$162,000`. (`$10,000.00` "lost" / `–$10,000.00` "added" is a gain: the minus rejoined its
amount.)

NEXT: make As Printed keep paragraphs as plain text at their position (`page_cells(..., paragraphs=True)` from the As
Printed build only; Organized asks `as_printed.include_paragraphs` itself and must not change), measure on full DEV, then
apply this patch, classify the 5 worse counts, and check that Organized loses no amount printed inside a sentence.
