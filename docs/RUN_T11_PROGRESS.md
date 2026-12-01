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
