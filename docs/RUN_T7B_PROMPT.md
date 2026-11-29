# RUN T7b – finish the engine before manual testing

You are Opus 5.5 on branch fix/review-fixes in E:\docagent-integration. Do the whole prompt in one go and report once at the end.

## Rules
- First action: save this prompt as docs/RUN_T7B_PROMPT.md and commit. Keep docs/RUN_T7B_PROGRESS.md updated after every stage.
- One commit per stage. No push, no merge, no PR, no deploy. No model calls.
- Never read .env, never print secrets, never touch Vercel project fluent-z-check. Never run git checkout -- or git restore on files you did not change.
- Memory: run tests in batches (one folder at a time).
- **The named documents are probes, not targets.** Find the general cause (a class of layout or scan problem), fix the class, never a document. No special case for any file, label, vendor, number or position. Check every fix on the other documents of the same kind (140 snapshot documents, the 74 test documents, the ~25 scan pages). Report documents changed / better / worse (worse must be none), and hand-check every changed cell. Add at least 3 synthetic test pages per new rule that are not from the corpus.
- Never invent a value. Never edit an answer key to pass a check.
- Report failures as failures. Say plainly what is not finished or was measured only with stand-ins. Simple words.

## Stage 1 – As Printed: no ### and print setup
Problem (found by converting 18 downloads with LibreOffice, which is now installed): As Printed shows ### in number cells (mobile_vendor_list 330, carson 74, saltlake 30, 1099 11, utah 8, neobank 2, mammoth 1). Regular has none.
1. Find the general cause: a number cell's column span is narrower than its formatted text needs. Fix: for every cell, compute the width the formatted text needs (formatted length, bold, font size, number format with thousands separators, currency and negative brackets, plus padding), and make sure the sum of the column widths it spans is at least that. Where the grid gives too little, widen the narrowest grid columns it spans (not the whole sheet), keeping the overall page look. Text cells that are too narrow either wrap (paragraphs) or may overflow into empty cells to the right as Excel does; numbers and dates must never show ###.
2. Add this as a fidelity check that runs on all 140 documents in As Printed, as a computed rule (needed width <= spanned width) AND by converting with LibreOffice to PDF and searching the text for "###". Both must show 0 on every document. Also check Regular.
3. Print setup for As Printed and Regular: landscape when the sheet is wider than tall, fit to 1 page wide, repeat nothing, sensible margins. Check one wide document (UNM) by LibreOffice PDF: no column is cut off or spilled to extra pages.
4. Contrast: for every cell with a fill, text colour must be readable on it (white on dark, dark on light). Test it on all 140 documents.
5. Re-render and LOOK at: UNM, vendor list page 1, carson page 1, neobank, bank_us (As Printed), next to the PDF page images. Write down what still differs and fix general causes.

## Stage 2 – boxed tax forms in Regular (W-2, 1099, 1098, brokerage 1099 and the like)
Problem: the keyed tax forms score 0% headings with about 30 items missing in Regular (1099-NEC/K: "0% headings, 30 items missing"). These are forms made of drawn boxes, each with a small box code and label and a value.
1. Find the general cause first, with evidence (what the layout does today to a boxed form, what the key expects). Use the drawn boxes that PageModel now has.
2. Fix the class: each drawn box is one unit with a label part (box code and its printed name) and a value part (the printed value, or empty if the box is blank on the page). Units in reading order, boxes that sit side by side on one band stay on one row of label/value pairs, a box that spans several columns of the band is wider, not a new row. Group headings of the form (payer / recipient / state boxes) stay headings. A blank printed box is kept as a label with an empty value, never dropped and never flagged as missing.
3. Check on the whole class: every W-2, 1099 (NEC, K, DIV, MISC, INT, B, R), 1098 and similar form in the corpus. Report per document: headings correct, items missing, before and after. None worse.

## Stage 3 – wire geometry into the template slot filler (scans first)
Problem: T7 built a geometry slot reader (label position, then value to the right or below, in its own column; side-by-side tables separated by gap and heading) with 13 synthetic tests, but the slot extractor still trusts the model alone. On job 186 (scan) the reader gets the tax table, the three deduction tables and the earnings rows right from geometry alone.
1. Wire it in as follows: on pages read by OCR, the geometry reader runs first. A slot it fills with high confidence is used; the model only fills slots geometry could not, and any model text that is not in the page's words is rejected. Where geometry and the model disagree, the geometry value is kept and the cell is flagged for review with both values named in the comment. Behind a setting GEOMETRY_SLOT_FILL with values off | scans | all. Default: scans. Report what each value does on the corpus. Do not make "all" the default without measured evidence.
2. A value read from OCR with low confidence is "Unverified", never "Low" only because there is no text layer. Handle OCR confusions generally: a currency sign read as a digit at the start of an amount (for example "52,032.15" for "$2,032.15") is flagged Unverified with a note, not silently corrected and not accepted as exact.
3. Measure with the stub provider and, where stored model answers exist, with those. Report on the whole scan class: cells correct before and after per document, none worse. For the 20 templates report slots filled / total before and after. Say clearly that real-model accuracy is not measured.

## Stage 4 – full cell-by-cell check
For the 9 files (mobile_vendor_list_8pg, carson_bank_6pg, mammoth_2pg, flowparse_bank_us, flowparse_neobank, utah_paystub_2, unm_paystub, saltlake_paycheck, irs6744_1099NEC_1099K_garcia) in Regular and As Printed: compare every cell with the PDF text by script (word sequence per cell against the page words in that region) and by looking at the rendered images. List every difference one by one with a plain reason. Do not summarise as "checked".

## Stage 5 – final runs and report
Re-run everything after your last code change: backend suite in batches, frontend tests and type-check, position check (dev and heldout), layout snapshot on 140 documents, contract-and-replay tests, template harness replay, LibreOffice conversion of all 140 in both layouts (count ### and open errors).

Final report, one message, in this order: 1. one-paragraph summary (what works, what does not); 2. per stage: commit, result, measured with real data or stand-ins; 3. per file Regular and As Printed: differences left; 4. the class results for stages 2 and 3 (documents better / worse); 5. everything failed, skipped, stand-in only or unsure; 6. every key or test change with the reason; 7. numbers before and after; 8. what the owner should check by hand first, highest risk first. Then stop. Do not push or deploy.
