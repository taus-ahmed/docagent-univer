# RUN T11 progress

## Step 0
- Key: present (checked without printing).
- local_docs: first check found it EMPTY (T10 junction deletion). Stopped; owner restored it
  from E:\docagent-univer\local_docs. Now: DocAgent_testdocs (78 files, 14 folders),
  DocAgent_templates_v2.xlsx, job_records (empty).
- Snapshot 140: tools/layout_snapshot.py documents() = 69 corpus (tests/test_pdfs) + 13 keyed
  + 58 testdocs = 140, 0 missing files. It is built from the PDFs, so it survived.
- Lost and NOT restored: local_docs/raw (stored job answers), local_docs/t5 perception cache,
  local_docs/t9 and t10 recordings and caches. Caches rebuild; recordings re-made in Stage 1.
- Pre-existing uncommitted changes left alone: backend/engine/page_model.py (line endings only),
  tests/reports/latest.json/.md (harness report output).

## Spending (live calls)
- recording: 0 calls, $0.00 of 60 calls / $3.00
- threshold trials: $0.00 of $2.00

## Items
ITEM F2: DONE - eb05081: runner catches ReplayAbort per document, lists it with the full key, does not score it, goes on; ends exit 1 with the list (latest-notemplate-incomplete.json), no traceback. CacheMiss carries key/context/method. Tests: test_replay_alias.py 13 passed (2 new). Real case: no-template replay ran all 10 documents, 7 scored, 3 listed (EXP-2024-0081 018df255..., PAYSLIP-EMP-0007 ce0848c6..., PAYSLIP-EMP-0012 5e6bc1a8...) - those 3 need re-recording (prompts changed since the cache was made).
ITEM H1: DONE - 3545e4a: cause of the flaky test_worker_base_exception found: with DOCUMENT_CONCURRENCY the first file can raise AFTER the second was read ahead; the save loop was left before _drop_prefetched and the second file's temp copy leaked (which parameter failed depended on thread start order). Fix: the BaseException handler drops prefetched files. New forced-order test (3 params) failed before, passes after; worker+temp-copy tests 22 passed x3; tests/http job/cancel/worker/temp/drain 393 passed. Replay-miss half of H1 = F2.

## Stage 1 - real answers (tools/t11_record.py, cache local_docs/t11/llm_cache, gitignored)
Recorder: from t9/t10_record; the cap counts LIVE calls only (wraps the cache's live function),
spend kept in local_docs/t11/spend.json across runs; `--plans` also asks the per-page structure
plans (perception_store.plan_pages, what STRUCTURE_PLANS_AT_EXTRACTION does) after extraction.
Extraction pass (one run, 12 probes): 40 live calls, $0.644, 0 refused, 36 answers stored,
4 failed calls (first inference attempt on carson, bancofcal, garcia, W-2: "All providers failed",
max_tokens; each retried and answered).

| doc | wall s | live calls | kinds | prompt tok | output tok | thinking tok | cost $ |
|---|---|---|---|---|---|---|---|
| carson_bank_6pg | 97.6 | 8 | inference 2 (1 failed), fields 1, page 5 | 39,204 | 13,104 | 26,764 | 0.1114 |
| bancofcal_xyz | 68.7 | 4 | inference 2 (1 failed), fields 1, other 1 | 13,845 | 7,125 | 9,775 | 0.0464 |
| mobile_vendor_list_8pg | 239.6 | 5 | inference 1, fields 1, sized groups 3 (no timeout this run) | 36,768 | 23,206 | 32,402 | 0.1501 |
| flowparse_bank_us | 33.1 | 2 | inference 1, fields 1 | 4,873 | 2,320 | 5,494 | 0.0210 |
| flowparse_neobank | 53.1 | 2 | inference 1, fields 1 | 4,056 | 2,224 | 9,629 | 0.0308 |
| mammoth_2pg | 50.1 | 2 | inference 1, fields 1 | 8,022 | 6,550 | 6,286 | 0.0345 |
| utah_paystub_2 | 39.8 | 2 | inference 1, fields 1 | 4,123 | 1,917 | 6,913 | 0.0233 |
| unm_paystub | 55.3 | 3 | inference 1, fields 1, other 1 | 8,018 | 6,731 | 6,198 | 0.0347 |
| garcia 1099 | 60.0 | 3 | inference 2 (1 failed), fields 1 | 8,148 | 2,556 | 11,462 | 0.0375 |
| 1098 | 28.9 | 2 | inference 1, fields 1 | 4,746 | 1,570 | 4,693 | 0.0171 |
| pitt_sample_w2 | 103.4 | 3 | inference 2 (1 failed), fields 1 | 18,370 | 8,648 | 15,874 | 0.0668 |
| saltlake_paycheck | 148.4 | 4 | inference 1, fields 1, other 2 | 14,646 | 9,568 | 16,888 | 0.0705 |
| TOTAL | | 40 | | 164,849 | 85,519 | 152,378 | 0.644 |

Plans pass (extraction served from the cache, plans live, thinking budget 0): 20 calls, $0.091 -
bank_us 1 (5.9 s), neobank 1 (5.7 s), garcia 1, 1098 2 (12.3 s), UNM 2 (18.9 s), Utah 1
(10.8 s), mammoth 2 (5.9 s), W-2 5 (25.5 s, 3 pages), bancofcal 5 (21.2 s, 3 pages). The
60-call cap was reached before carson: its 12 plan calls were REFUSED (geometry plans), and the
vendor list (8 pages) and saltlake (2 pages) plans were not asked (cap). Plans exist for 9 of
12 probes, 15 pages.

## Spending (live calls) - updated
- recording: 60 calls, $0.735 of 60 calls / $3.00 (cap reached).
- threshold trials (S3): $0.00 of $2.00. Reading of the rules: live calls only in Stages 1-2,
  except the S3 threshold trials, which have their own $2 limit.
ITEM F1: DONE - 12 probes re-recorded with tools/t11_record.py (real answers, cache local_docs/t11/llm_cache): extraction 40 live calls $0.644 0 refused; plans 20 calls $0.091 for 9 probes; carson/vendor/saltlake plans NOT recorded (60-call cap reached, carson's 12 refused). Per-document table above.

## Stage 3 - speed (first part)
ITEM S1: NOT DONE - timeout half DONE (48610f5): a sized page group that times out is handed back at once (SPLIT_ON_TIMEOUT, cause=timeout) and halved by ask_adaptive, never asked again whole - the real vendor recording showed pages 1-3 asked twice (attempt 1 timed out at 120 s, 198 s total); tests/test_t11_s1_timeout_split.py 4 passed, T10 speed tests pass. NOT done: splitting BEFORE sending by a smaller size budget - any smaller grouping changes the prompts, and showing its values identical needs live calls (60-call cap reached in Stage 1).
ITEM S2: DONE - cause found and fixed (6d22c8b): the vendor list prints CHECK DATE once per page ABOVE the table; with the 12,000-token cap a page was cut into row ranges and later parts got only the heading and group line, so their rows had no check date (T10: 41 empty CHECK DATE cells on page-2 rows). Later row parts of one page now carry the page-top 'label: value' lines; tests/test_t11_s2_page_lines.py 3 passed + sizing tests 26. The cap stays 0 (off): identical values with the cap need live calls (cap reached) - left for the owner.
ITEM S3: DONE - live trials (tools/t11_record.py --trial, own cache copy and ledger local_docs/t11/spend_trials.json): 53 calls, $0.556 of $2.00. fields (12 probes) at 512/1024/2048: mean s/call 15.0/15.9/20.5 vs 31.8 base, thinking tokens 5.9k/10.8k/22.2k vs 55.2k, cost $0.127/0.138/0.170 vs $0.259 - but values changed 77/57/27 of ~2,760 (fields alone 12/8/5 of ~237). page (carson, the only probe with page calls) at 512/1024/2048: 9.1/10.7/14.1 s vs 14.9, values changed 2+12 removed / 16 / 3+5 removed of ~390. plan stays 0 (already the smallest). NO budget kept: every trial changed values (identity rule). Note: the base default budget is itself not reproducible run to run (T10), so part of each difference may be noise - owner decision.

## Stage 2 - Regular (commit 207fa0b) and S4 (27985f0)
Checks on the 140 (before = 3545e4a code copied to scratch with git archive; after = 207fa0b):
page fidelity total 628 -> 606 (pair_relation 37 -> 41, pair_align 48 -> 45, column_split
543 -> 520), documents better 5, worse 0; check items worse 4 (pair_relation +1 on H24B and on
boa_how_to_read and its two copies HTR-043235 - the page's clipped sample-statement text, which
the page does not show, is now left out). Layout snapshot: 34 of 140 documents changed. Side-by-
side boxes (tools/t11_panels.py): 7 -> 12 documents (+FORM-W2-2023, flowparse_invoice_tax,
mammoth_2pg p1, flowparse_card_us, smartsheet_simple; W-2 p2 117 -> 124 cells, H25B/H25E more).
Probe values on replay of the real answers: 2,783 compared, 0 changed/added/removed.
Layout test batch (25 files incl. 4 new T11 files): 471 passed, 3 skipped.
"Not drawn" words (perception v21) - each class looked at on the page: W-2 stray '0' x5 (no
glyph drawn there), morgan/bancofcal '[42]' (0.96 pt white), H25B 'FRIENDLY MORTGAGE ...'
(white on white), boa_how_to_read 2,770 (clipped behind the torn-paper sample), fidelity
footer (not drawn). Two earlier versions were WRONG and fixed before commit: v18 mapped boxes
through the page box not the crop box (a half-page W-2 lost 139 printed words); v19 removed
headings printed in their own colour under a fill (STMT/INV) - now only on blank paper; v20
dropped signature underscores - now padded below. fdic_checks (14 words) not looked at one by one.
ITEM R1: DONE - 207fa0b; W-2 p2: Box 1|3|5 and Box 2|4|6 side by side, one spacer column, n-th line on one row, printed order (regular_dump + render crop looked at); causes from T10 fixed: stray '0' words (not drawn), Box 2/4/6 band (rounded boxes: one rule + side strokes, 2-line boxes), page-1 widths (run-on text no longer widens columns); census 7 -> 12 documents (list above); 8 synthetic tests tests/test_t11_r1_side_by_side.py (fail with the rules off). Still open: W-2 sheet stays wide because page 1's four form copies fill many columns; 'tables with the same headings across pages merge' = existing continuation rule, unchanged.
ITEM R2: NOT DONE - done (207fa0b): box 12/14 code+amount pairs one cell each ('E'|'4107.00', '1600.00'|'14H'|'52.00'|'14X'; 0 'two figures in one cell' flags on the W-2, was 4); box number never a value (bare small integers); copies 2-4 in the same columns on every row (fields placed by box left-edge clusters); 4 synthetic tests tests/test_t11_r2_boxed_forms.py (column test fails without the rule). NOT done: W-2 copy 1 still has 'E 4107.00', '478.08', '700102' outside its form region (rows 22-23); checkbox state not re-checked beyond 'X' cells; 1099/1098 checked only for form ids.
ITEM R3: DONE - 207fa0b: a text-only box whose stacked lines differ in print is one cell per line: garcia 'OMB No. 1545-0116' | 'Form 1099-NEC' | '(Rev. April 2025)' and the 1099-K block, 1098 'OMB No. 1545-1380' | 'Form 1098' | '(Rev. December 2024)'; footers 'Form 1099-NEC (Rev. 4-2025)' are one printed line and stay one cell; 4 synthetic tests tests/test_t11_r3_form_ids.py. Not reached: the W-2's 'Copy C ... OMB No.' line (not a box region).
ITEM S4: DONE - 27985f0: recorded model plans compared page by page (tools/t11_plans_compare.py): the layout overrode most model plans (model_plan_disagreed_geometry_used +1 flag); on every page whose geometry plan validates (bancofcal p1-3, mammoth p1-2, W-2 p3) geometry placed >= words with <= flags (mammoth p2: model 68 vs geometry 73 words). Such pages are no longer asked (PLANS_SKIP_VALID_GEOMETRY); job log line per file 'STRUCTURE_PLANS_AT_EXTRACTION=on/off'; boot line wording aligned. tests/test_t11_s4_plans.py 3 passed; 3 asking-mechanics tests set the skip off (test change, listed).
