# RUN T10 – fast pipeline first, then every open item (real answers recorded once)

Branch fix/review-fixes in E:\docagent-integration. Do the whole prompt in one go, report once at the end. T9 left 17 required items NOT DONE and its real-answer recording never ran. This run is ordered so nothing is done twice: speed changes first (they change model calls), THEN real answers are recorded once, THEN flags and layout are fixed against those real answers.

## Step 0 – before anything else (stop if it fails)
1. Check the key WITHOUT printing it: `if ($env:GEMINI_API_KEY) { "key present" } else { "key MISSING" }`. If MISSING: stop, write one line to the user ("the key is not set in this window; set it in the same window you start claude from, then restart"), do nothing else. Never echo, print, log or write the value.
2. Save this prompt as docs/RUN_T10_PROMPT.md, commit. Keep docs/RUN_T10_PROGRESS.md updated after every stage.
3. `git log --oneline -15`: confirm the T9 commits (up to 05d361c) are present locally. Staging runs T8 (b47e1ae), so say in the report that every T9 and T10 change is untested on staging.

## Rules (strict)
- One commit per stage. No push, no merge, no PR, no deploy. Never read .env, never print or log any key. Never touch Vercel project fluent-z-check. Never run git checkout -- or git restore on files you did not change.
- Memory: run tests in batches.
- **Named documents are probes, not targets.** Fix the class, never a file; no special case for any file, label, vendor, number or position. Check every fix on the 140 snapshot documents, the 74 test documents and the ~25 scan pages. Documents worse = none (including the 10 fidelity check items that T9 made worse in 7 documents: closing-disclosure pair, PO-2024-0041 totals, SampleBill, long_digital/fiserv "Total during period" and Gross Sales, isu; fix those first and report each). At least 3 synthetic pages per new rule that are not from the corpus.
- Never invent a value. Never edit an answer key to pass a check. Value identity by script (only position, alignment, span, format, flags may change).
- **Look, do not only count.** After every stage render the probe documents (LibreOffice to PDF to PNG, source PDF page to PNG), LOOK at both images with the Read tool, list every visible difference in the progress file, and fix general causes. A stage is not done until the renders were compared after the LAST change of that stage.
- **Completion rule:** every numbered item is required. Before the final report write one line per item in the progress file: DONE (commit + evidence: test, check, or image reviewed) or NOT DONE (reason with evidence). DONE without evidence counts as NOT DONE. If short of context, save progress, commit, continue in order; never drop items.
- Simple words. Report failures as failures.

## Context and time discipline
- Full backend suite at most twice: end of Stage 5 and end of the run. Otherwise only the test folders of changed code, plus position check, layout snapshot and fidelity check when layout changes.
- After ANY compaction or restart: re-read docs/RUN_T10_PROMPT.md and docs/RUN_T10_PROGRESS.md in full, continue with the first item not DONE. Write the final report from the progress file, never from memory.
- Write each item's DONE/NOT DONE line at the moment you finish it.
- Checkpoint after Stage 5: commit, 3 lines per stage (done / not done / reason) to the progress file and to the user with SendUserMessage, then continue. If your context is nearly full, stop after the checkpoint and tell the user to run `claude --resume` and say "continue RUN_T10 from docs/RUN_T10_PROGRESS.md".

## The pipeline as read from the code (b47e1ae) – verify each line first, correct this map in the progress file if wrong
Per document without a template, in this order, mostly one after another:
1. ingest + PageModel (shared PDF parse), OCR for image pages.
2. shape_inference.infer_template: 1 model call, about 23 s, about 4,200 thinking tokens for 900 output tokens (thinking is the larger part).
3. slot_extractor.page_at_a_time (from PAGE_CALL_MIN_PAGES=6 pages): the FIELDS call runs FIRST and alone, then the page calls run in a pool of PAGE_CALL_CONCURRENCY (4 in b47e1ae, 8 in T9), then failed pages are retried one at a time, then sized groups for pages whose answer is too big.
4. Structure plans (perception_store.packed_for -> plan_pages -> structure_engine.make_plans): ONE model call per page, in a plain sequential loop, each preceded by rendering all pages at 110 dpi, one more call when validate() fails. They are off by default (STRUCTURE_PLANS_AT_EXTRACTION False) but the staging log showed them running; find out why (environment value, another code path) and say so.
5. Documents of one job are processed one after another in job_worker (no thread pool found); look again before changing.
6. GEMINI_THINKING_BUDGET is empty by default = the model's own large dynamic thinking on every call.
Measured on staging: 8-page vendor list 608 s (before T8) and 664 s (after T8). Estimated about 18+ model calls, most of them in serial chains.

## Hurdles seen in advance (handle each, say in the progress file how)
H1 Key missing in the session (Step 0).
H2 Order of work: speed changes alter prompts and calls, so answers recorded before them are wasted. Speed first (Stage 2), record after (Stage 3).
H3 Rate limits: more parallel calls means 429 / RESOURCE_EXHAUSTED. One global limit for ALL model calls in the process (documents x pages x plans), 429 retried with backoff and jitter, never a failed document or a changed value.
H4 Quality loss through speed: lower thinking or skipped calls may change values. Value identity on real recorded answers decides; no budget or skipped call stays if one value changes.
H5 Cost: recording is capped at 60 calls or 3 USD, whichever first; re-record only calls whose prompt or budget changed; report the extra cost.
H6 Rules that conflict: repeated header kept once versus real continuation rows (long_digital page 8); 2-page versus 3-page header threshold; position key versus owner rules. Never edit a key; list conflicts for the owner with page images.
H7 Fixes by file name: forbidden. Every fix needs 3 synthetic pages and a check on the 140 + 74 + ~25 scan pages.
H8 Worse documents: T9 made 10 fidelity check items worse in 7 documents; a fix that makes any document worse is reverted.
H9 Visual defects that value checks cannot see: render and LOOK (LibreOffice to PDF to PNG next to the source page) after the last change of each stage.
H10 Memory and time of the test suites: batches, limits above.
H11 Staging differs from the local run (environment values, structure plans on, concurrency): report timings as estimates for staging.

## Stage 1 – map and measure (no behaviour change)
1. Confirm or correct the pipeline map above from the code: where plan_pages is called, whether documents run serially, where fields/inference/page calls start and end, which settings exist (concurrency, thinking budgets, timeouts, dpi), what every model call is for and whether its result is used.
2. With the stub provider and recorded call timings, produce a per-stage time table (ingest, OCR, inference, fields, pages, retries, plans, rendering, export) for vendor list, carson, mammoth, bank_us, W-2 and the critical path. Write the table to the progress file. This is the baseline for Stage 2.

## Stage 2 – make the pipeline fast (engine only, values identical)
Do these in order; after each one run value identity on the stored answers and keep it only if all values are identical.
1. One global model-call limiter for the whole process (setting MODEL_CALL_CONCURRENCY, default 8) with 429 backoff (honour Retry-After, else exponential with jitter, 5 tries), used by inference, fields, pages, plans, retries. Test with a stub that raises 429 on 30% of calls: no failed document, no changed value.
2. The fields call goes into the same pool as the page calls (it needs only the template), so fields and all pages start together. Page calls need only the template and their own page, not the fields result.
3. Structure plans: render each page once per document (not once per call, not all pages for one page), run plan calls through the limiter in parallel, and skip the model for a page where the geometry plan already validates and its fidelity score is not lower than the model plan's on the stored answers (measure by the fidelity check; keep the model for pages where geometry is weaker). If plans cannot be kept identical in quality, say by how much. Find why plans ran on staging and make the default and the environment value consistent.
4. Documents of one job run in parallel with a cap (setting DOCUMENT_CONCURRENCY, default 3), all through the same limiter so total calls in flight never exceed MODEL_CALL_CONCURRENCY. The saved order, progress counts, cancel and error handling per document stay as they are; test with a job of 5 stub documents where one fails and one is cancelled.
5. Thinking budgets: separate settings for inference, fields, page, plan. Start with the smallest budget that keeps values identical on the stored real answers from Stage 3 (this item is finished in Stage 3, step 3).
6. Prompt shrinking: no page text the geometry already decided, compact keys; report tokens before and after.
7. Per-stage timing in the job log and result JSON stays (T8); add the limiter wait time as its own entry.

## Stage 3 – record real answers once, then lower budgets
1. Use tools/t9_record.py (caps: 60 model calls or 3 USD, whichever first) for: carson_bank_6pg, bancofcal_xyz, mobile_vendor_list_8pg, flowparse_bank_us, flowparse_neobank, mammoth_2pg, utah_paystub_2, unm_paystub, irs6744_1099NEC_1099K_garcia, irs_1098_joe_angela, pitt_sample_w2, saltlake_paycheck. One run each. Store in the replay cache so every later check replays REAL answers. Report per document: calls, seconds per call, prompt/output/thinking tokens, cost.
2. Per-document time table from the REAL calls; compare with Stage 1.
3. Using the recorded answers, try lower thinking budgets (inference, fields, page, plan) call type by call type; re-record only changed calls; keep a budget only if every value is identical on all 12 probes, else keep the higher one and say so. Report cost and seconds before and after.
4. Replay all 12 probes with the real timings through the new parallel pipeline and report the estimate for staging: vendor list (staging 664 s), carson, mammoth, bank_us, W-2. Target: one 10-page document about 1 minute; ten 10-page documents a few minutes. If not met: by how much and which stage holds the time.

## Stage 4 – real flags
Reproduce the real staging flags from these answers and list each by cause (rule, evidence): carson 50 "Sits under a different column"; W-2 13 of the same; 9 "A check failed" on zero values; 16 completeness reasons naming tables that exist; "$3,005.93 in no cell"; bank_us account number "More than one piece of information"; bancofcal "figures in no cell"; UNM hours-vs-amount sum; W-2 operator sign "- 4,107.00" Low; DRAFT on correct files. For every flag class T9 fixed only from synthetic pages (zero against dash, operator minus, own-column sums), confirm it on the real answers. Fix every cause still present, by class. Flags before/after per probe, why each removed flag was false; keep every flag on a genuinely wrong value.

## Stage 5 – Regular: open items
1. **Side-by-side tables aligned row by row (T9 4.6):** tables on one band keep one spacer column; the n-th record of each table is on the same sheet row; left-to-right order as on the page (W-2 page 2: Box 1, Box 3, Box 5 tables are staggered by one row, no spacer, "Box 3" heading before "Box 1"). Tables with the same headings across pages merge into one table. Find all corpus documents with side-by-side tables by script and list before/after; 3 synthetic pages.
2. **Running header inside a table (T9 4.3):** carson page 2 prints the account header in the middle of the CHECKS table. A header that repeats at the same place on 2 or more pages is furniture and is kept once at its first place, never inside a table, unless a page-count threshold of 3 is needed to protect real content: find the real cause of why 2 removed real content, and fix it by looking at what that content was (the header must be told apart from content by position and by being the same words in the same place on the pages before). Keep the 3-page rule only if 2 pages cannot be made safe, and then handle "furniture inside a table body" by the rule that a table never contains a line that repeats the header text of another page.
3. **Repeated group heading at a page top (T9 4.4):** the vendor list prints the group name again at the top of page 2 when the group continues; today a blank row appears there. A group heading repeated at the top of a page for the same group is a continuation: no new row, no blank row. Check all documents with group headings.
4. **Boxed forms (T9 4.8):** checkbox state read as checked/unchecked and an unchecked box never flagged; the same form printed several times on a page (W-2 copies) laid out identically each time (job 200: first copy had values detached from labels, copies 2-4 right); box number never a value ("9", "7" in value cells); box 12 and box 14 entries are code + amount pairs in separate cells ("12a E 4,107.00" and "14 Other 1600.00 / 14H 52.00" today one cell with two figures). Verify with W-2, 1099, 1098 and 3 synthetic forms.
5. **Form ids (T9 4.7):** "OMB No. …", "Form 1099-NEC", "(Rev. …)" are separate cells, never glued into a name/address block or label; re-check on all boxed forms and report.
6. **Types (T9 4.11):** identifiers text (invoice, P.O., account, routing, check numbers), dates real dates, amounts real numbers with printed sign, identical in both layouts; re-measure on all 140 and report mismatches before/after.
7. **Carson Regular:** the logo OCR gives "CARSON" and "BANK" in two cells: one run of the same line = one cell. Dates must sit under their "Date" heading (check dates).

## Stage 6 – As Printed: open items
1. W-2 (known bad): 35 columns, labels scattered, page shrunk: grid from the form's boxes (each drawn box one merged cell, label part and value part), compact, readable, no slivers, title as one cell; copies laid out the same.
2. bank_us: rounded card outlines and the very light banding drawn; statement-period dates stay together (one cell or adjacent cells, right-aligned under the label as printed).
3. neobank: Opening/Closing labels next to their values; "Sort code" does not wrap (cell wide enough).
4. carson p1: Statement Date and Account Number values next to their labels, as on the page.
5. garcia 1099: "City / or …" wrapped label as one cell; UNM "Document / Type" heading: one wrapped cell, not two rows.
6. 1098: field text size as on the page (not enlarged); the instruction column is a side column of sentences = paragraph text, off by default in As Printed as in Regular.
7. vendor list: monospace page fonts map to a monospace font (Courier New or Consolas), not Arial; subtotal "4,880.00" never cut (width from the formatted text); PAID AMOUNT never touches DUE DATE (minimum gap); logo or title graphic text kept as header (Unverified) where it has no text layer.
8. Fidelity issues across the 140: 628 left (column split 543, pair align 48, pair relation 37, up from 32). Drive column split, pair align and pair relation to 0 on the 12 probes and reduce them on the 140 by fixing the general causes (list the top causes by count first, fix by count). No document worse; no check item worse.

## Stage 7 – position check and keys (no key edits)
Dev 99.3% (21 missing; six are long_digital page-8 headings printed again over a real continuation of the page-7 table) and heldout 97.1% (T8: 97.3%). Do NOT edit the key. Show for each of the 21 missing items whether the owner's rule (repeated header kept once) or an engine fault causes it; fix every engine fault; list the rule-caused ones for the owner with page images. Heldout must return to at least 97.3% unless a rule-caused item explains the difference item by item.

## Stage 8 – hand check and final runs
1. Hand-check every changed cell on the 12 probes in both layouts: produce a before/after cell list from the value-identity script, look at each changed position on the render, and write the result per probe (no summary like "checked").
2. After the LAST code change re-run everything: backend suite in batches, frontend tests and type-check, position check dev and heldout, layout snapshot on 140, contract-and-replay, template harness replay, page-fidelity check on all 140, LibreOffice conversion of all 140 in both layouts (### and open errors; T9 ran this before its last fix), value identity, a check that no key or secret appears in any file or log, and a final render review (images) of the 12 probes in both layouts.
3. Speed re-check after the last code change: per-stage seconds on the 12 probes replayed; 429 stub test again; job of 5 documents.

Report in one message: 1. one paragraph (what works, what does not); 2. item-by-item DONE/NOT DONE list from the progress file; 3. per stage: commit, result, real answers or stand-ins; 4. speed: stage table before/after, calls per document before/after, cost, staging estimate; 5. real flags before/after per probe with causes; 6. fidelity numbers before/after per probe and for 140; 7. documents better/worse (worse none, and the 10 T9 items); 8. for each of the 12 probes in both layouts what still differs from the page, one line each from the images; 9. failed, skipped, stand-in only or unsure; 10. every key or test change with reason; 11. what the owner should check by hand first. Then stop. Do not push or deploy.
