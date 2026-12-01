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
