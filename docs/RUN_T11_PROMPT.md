# RUN T11 – finish every open item (owner-flagged first, enforced by a gate)

Branch fix/review-fixes in E:\docagent-integration. T9 and T10 each left required items undone. T10 delivered speed work and six flag fixes but not Stage 6 (As Printed), the position check, boxed forms, the hand check or the full final runs. This run does ONLY the open items below, in this order. You may not write the final report until `python tools/t11_gate.py` prints ALL DONE.

## Step 0 – before anything else
1. Key check without printing: `if ($env:GEMINI_API_KEY) { "key present" } else { "key MISSING" }`. MISSING = stop with one line (set the key in the window you start claude from).
2. State of data: check that local_docs exists and list what is in it (test documents, snapshot 140 documents, raw answers, caches). T10 lost local_docs by deleting a worktree through a junction. If the test documents are missing, stop with one line telling the user to restore them (source: E:\docagent-univer\local_docs). If only raw answers and caches are missing, continue: they are re-recorded in Stage 1.
3. Save this prompt as docs/RUN_T11_PROMPT.md and commit. Create docs/RUN_T11_ITEMS.txt (one item id per line, the ids used below: S1-S5, F1-F5, R1-R5, A1-A8, P1, H1, V1-V3) and tools/t11_gate.py: it reads docs/RUN_T11_PROGRESS.md, expects for every id a line `ITEM <id>: DONE - <evidence>` or `ITEM <id>: NOT DONE - <reason>`, prints every id that is missing, NOT DONE or DONE without evidence, and prints ALL DONE only when none is left. Commit.

## Rules
- One commit per work package. No push, no merge, no PR, no deploy. Never read .env, never print or log a key. Never touch Vercel project fluent-z-check.
- **Deleting is forbidden except single files you created yourself, by exact path. No git worktree, no junction, no symlink, no `--force` remove, no `git checkout --` or `git restore` on files you did not change, no recursive delete.** For a "before" comparison, copy the needed output files to a new folder outside the repo with plain copy commands.
- Spending: recording at most 60 live calls or 3 USD; threshold trials at most 2 USD more; count in the progress file after each batch of live calls; stop live calls at the limit. Never a live call outside Stage 1 and Stage 2.
- Named documents are probes, not targets: fix the class, never a file, vendor, label, number or position. Check on the 140 snapshot, the 74 test documents and the ~25 scan pages; at least 3 synthetic pages per new rule. Never invent a value, never edit a key. Value identity by script (only position, alignment, span, format, flags may change; for the template-design call judge by fidelity and position check, not identity).
- Look, do not only count: render (LibreOffice to PDF to PNG) next to the source page and LOOK with the Read tool, ALL 12 probes in BOTH layouts, after the last change of each layout package.
- Memory: tests in batches. Full backend suite only at the end (V2). Between: only the folders of the code you changed plus position check, layout snapshot and fidelity check when layout changed.
- **The gate is the rule:** write each `ITEM` line the moment you finish it, with evidence (commit + test, check or image reviewed). After any compaction or restart, re-read docs/RUN_T11_PROMPT.md and docs/RUN_T11_PROGRESS.md in full and continue with the first item not DONE. Do not stop, do not write a final report and do not ask the user anything while the gate lists open items. If an item truly cannot be done, write NOT DONE with the evidence of what you tried and continue; the gate then lists it and the final report must say so.
- Simple words. Failures reported as failures.

## Stage 1 – real answers (needed by everything after)
1. Re-record the 12 probes (carson_bank_6pg, bancofcal_xyz, mobile_vendor_list_8pg, flowparse_bank_us, flowparse_neobank, mammoth_2pg, utah_paystub_2, unm_paystub, irs6744_1099NEC_1099K_garcia, irs_1098_joe_angela, pitt_sample_w2, saltlake_paycheck) with tools/t9_record.py, including the structure-plan calls (needed for S4). Store in the replay cache. Report calls, seconds, tokens, cost per document. (item F1)
2. Make the no-template harness replay and the replay cache stop failing on a cache miss: a miss is reported with the key that is missing, never a crash. (item F2)

## Stage 2 – owner-flagged layout first (hardest first)
### Regular
1. **Side-by-side tables aligned row by row (T9 4.6):** tables on one band keep one spacer column; the n-th record of each table is on the same sheet row; left-to-right order as on the page (W-2 page 2: Box 1, Box 3, Box 5 tables are staggered by one row, no spacer, "Box 3" heading before "Box 1"). Tables with the same headings across pages merge into one table. Find all corpus documents with side-by-side tables by script and list before/after; 3 synthetic pages.
2. **Running header inside a table (T9 4.3):** carson page 2 prints the account header in the middle of the CHECKS table. A header that repeats at the same place on 2 or more pages is furniture and is kept once at its first place, never inside a table, unless a page-count threshold of 3 is needed to protect real content: find the real cause of why 2 removed real content, and fix it by looking at what that content was (the header must be told apart from content by position and by being the same words in the same place on the pages before). Keep the 3-page rule only if 2 pages cannot be made safe, and then handle "furniture inside a table body" by the rule that a table never contains a line that repeats the header text of another page.
3. **Repeated group heading at a page top (T9 4.4):** the vendor list prints the group name again at the top of page 2 when the group continues; today a blank row appears there. A group heading repeated at the top of a page for the same group is a continuation: no new row, no blank row. Check all documents with group headings.
4. **Boxed forms (T9 4.8):** checkbox state read as checked/unchecked and an unchecked box never flagged; the same form printed several times on a page (W-2 copies) laid out identically each time (job 200: first copy had values detached from labels, copies 2-4 right); box number never a value ("9", "7" in value cells); box 12 and box 14 entries are code + amount pairs in separate cells ("12a E 4,107.00" and "14 Other 1600.00 / 14H 52.00" today one cell with two figures). Verify with W-2, 1099, 1098 and 3 synthetic forms.
5. **Form ids (T9 4.7):** "OMB No. …", "Form 1099-NEC", "(Rev. …)" are separate cells, never glued into a name/address block or label; re-check on all boxed forms and report.
6. **Types (T9 4.11):** identifiers text (invoice, P.O., account, routing, check numbers), dates real dates, amounts real numbers with printed sign, identical in both layouts; re-measure on all 140 and report mismatches before/after.
7. **Carson Regular:** the logo OCR gives "CARSON" and "BANK" in two cells: one run of the same line = one cell. Dates must sit under their "Date" heading (check dates).

Item ids: side-by-side tables incl. the W-2 causes seen in T10 (stray "0" words from the text layer shift rows; the Box 2/4/6 band has no straight top rule and is not detected; columns shared with page-1 long text push boxes far apart) = R1; boxed forms (5.4) = R2; form ids = R3; types = R4; re-look all 12 probes in Regular after the last change and list every visible difference = R5.
### As Printed
1. W-2 (known bad): 35 columns, labels scattered, page shrunk: grid from the form's boxes (each drawn box one merged cell, label part and value part), compact, readable, no slivers, title as one cell; copies laid out the same.
2. bank_us: rounded card outlines and the very light banding drawn; statement-period dates stay together (one cell or adjacent cells, right-aligned under the label as printed).
3. neobank: Opening/Closing labels next to their values; "Sort code" does not wrap (cell wide enough).
4. carson p1: Statement Date and Account Number values next to their labels, as on the page.
5. garcia 1099: "City / or …" wrapped label as one cell; UNM "Document / Type" heading: one wrapped cell, not two rows.
6. 1098: field text size as on the page (not enlarged); the instruction column is a side column of sentences = paragraph text, off by default in As Printed as in Regular.
7. vendor list: monospace page fonts map to a monospace font (Courier New or Consolas), not Arial; subtotal "4,880.00" never cut (width from the formatted text); PAID AMOUNT never touches DUE DATE (minimum gap); logo or title graphic text kept as header (Unverified) where it has no text layer.
8. Fidelity issues across the 140: 628 left (column split 543, pair align 48, pair relation 37, up from 32). Drive column split, pair align and pair relation to 0 on the 12 probes and reduce them on the 140 by fixing the general causes (list the top causes by count first, fix by count). No document worse; no check item worse.

Item ids: 6.1 = A1, 6.2 = A2, 6.3 = A3, 6.4 = A4, 6.5 = A5, 6.6 = A6, 6.7 = A7, 6.8 = A8. In addition the 10 T9-worse fidelity items = F3, and the W-2 Regular and As Printed sheets both rendered and compared with the page = F4.

## Stage 3 – speed that T10 did not finish (real answers, no estimates)
S1. Oversized page groups: the vendor list loses its time in a group call that times out twice (120 s each) and is then split. Estimate the answer size BEFORE sending and split the group first; a timeout splits the group at once, never repeats the same request whole. Values identical.
S2. The 12,000-token group cap that took the vendor list to 92 s changed 99 values (41 CHECK DATE cells empty). Find why smaller groups leave a column empty (prompt, grouping, header lost for later groups) and fix the cause; keep a cap only if values are identical.
S3. Thinking budgets: T10 tried only 0. Try 512, 1024, 2048 (per call kind: fields, page, plan). Inference is judged by fidelity and position check, not value identity. Keep the smallest budget per kind with identical values. Report seconds, cost.
S4. Plans: skip the plan model call for a page where the geometry plan validates and its fidelity is not lower than the model plan's (use the recorded plans). Make STRUCTURE_PLANS_AT_EXTRACTION and its logging consistent; the job log states whether plans are on.
S5. Prompt shrinking: no page text the geometry already decided, compact keys; tokens before and after. Replay the 12 probes with real timings and report vendor list, carson, mammoth, bank_us, W-2 against the targets (10 pages about 1 minute, ten documents a few minutes); if missed: by how much and which stage holds the time.

## Stage 4 – flags still open (real answers)
Remaining after T10: carson 9, vendor list 21, W-2 31, saltlake 19, bancofcal, garcia, UNM, utah, neobank unchanged. For each flag: reason, rule, evidence, true or false; fix every false cause by class; keep every flag on a genuinely wrong value (utah cut-off "12" stays). Staging flags not reproduced by the recorded answers ("$3,005.93 in no cell", bank_us account number, 9 zero-value checks, DRAFT on bank_us/neobank/1098): say so and list them for the owner's re-upload of those jobs. Item id for this stage: F5 (add F5 to docs/RUN_T11_ITEMS.txt and to the id list).

## Stage 5 – position check and tests
P1. Trace each of the 21 missing dev items to the owner's rule (repeated header kept once) or an engine fault; fix every engine fault; list rule-caused ones with page images; heldout back to at least 97.3% unless rule-caused items explain it item by item. No key edits.
H1. Fix the two old failures (test_worker_base_exception flaky: find the cause; the harness replay cache miss is F2).

## Stage 6 – final runs (after the last code change)
V1. Hand check of every changed cell on the 12 probes in both layouts: before/after list from the value-identity script, each changed position looked at on the render, one result line per probe.
V2. Backend suite in batches, frontend tests and type-check (run them), contract-and-replay, template harness replay, layout snapshot on 140, page-fidelity on 140 (fidelity numbers before/after), position check dev and heldout, LibreOffice conversion of all 140 in both layouts (### and open errors must be 0), value identity, no key or secret in any file or log.
V3. Final render review of all 12 probes in both layouts with one line each on what still differs from the page.

Before the final report run `python tools/t11_gate.py`. If it does not print ALL DONE, continue working. Final report, one message: 1. one paragraph; 2. gate output and the item list; 3. per stage: commit, real or stand-in; 4. speed table before/after from real calls; 5. flags before/after per probe with causes; 6. fidelity before/after (probes and 140); 7. documents better/worse (worse none); 8. per probe, both layouts, what still differs; 9. failed, skipped, stand-in, unsure; 10. every key or test change; 11. what the owner should check by hand first. Then stop. Do not push or deploy.
