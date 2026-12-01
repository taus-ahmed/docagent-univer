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
