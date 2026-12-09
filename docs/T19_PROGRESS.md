# RUN T19 progress

Branch `t19/pages-and-one-sheet`, from ee55545 (the T18 end; `git merge-base --is-ancestor ee55545 HEAD` holds). Read docs/RUN_T19_PROMPT.md. Scratch: docs/t19_golden (ignored by git but for the manifest and the diff reports). Nothing is pushed or deployed.

## PHASE 0 - pre-flight and golden snapshot: DONE
Time: about 70 minutes in this session (a first attempt before this file existed had built 297 of the 320 blind-set workbooks and failed on the probe set; its outputs were kept and checked, not made again).
Gate: snapshot exists (473 workbooks); self-diff zero; v2 and probe equal g_6 hash for hash; findings (a) and (b) below. **Passed.**

git status at the start - changed but not ours to commit: docs/t17_gemini_ledger.csv (the owner's t17live run), tests/reports/latest*. Untracked and not ours: frontend/e2e/pw-results, t15_loop.ps1, t15_outputs, a stray `t11_gate.py --ids ...` file. Ours, committed here: docs/RUN_T19_PROMPT.md, docs/T17_OWNER_FINDINGS.md, docs/t19_golden/manifest.json.

### The golden snapshot (RULE A's baseline)
- The T18 baseline folder E:\t18\g_6 is outside the folders this session may read, so **its hashes stand for it**: docs/t18_golden/manifest_p6.json (460 workbooks, written by T18 phase 6 from g_6). `tools/golden_diff.py --against MANIFEST FOLDER` (new in this phase) hashes a folder's workbooks the same way and names every workbook missing, changed or extra.
- docs/t19_golden/base/v2: the 80 blind-set documents x 4 downloads, made again from the cache (no model call): **320 workbooks, 0 missing, 0 changed, 0 extra against manifest_p6** (docs/t19_golden/against_v2.md). The first attempt had lost 6 workbooks to an OCR out-of-memory error (RapidOCR "bad allocation" while the machine was busy) and had written 5 layout workbooks from the template records because the no-template ones were missing; those 11 were made again and now match.
- docs/t19_golden/base/probe: the 35 owner documents x 4 downloads, made again from the cache. T18 read them from DOCAGENT_TESTDOCS (a "2.0 Testing" tree); that variable is unset here and the same files sit under local_docs/DocAgent_testdocs, so `tools/t19_golden.py probe` feeds tools/t18_golden.py the 35 names the manifest lists, found by file name. Result: **140 workbooks, 0 missing, 0 changed, 0 extra against manifest_p6** (docs/t19_golden/against_probe.md); 177 cache hits, 0 misses, 0 live calls; 16 minutes (the two 6-page scans take 3 and 6 minutes of OCR).
- docs/t19_golden/base/batches: the multi-document jobs the prompt asks for, assembled from the STORED single-document records through the same writers the download routes call (`tools/t19_golden.py batches`; no model call; the records are those of the documents' own runs, which is what a download reads):
  - `same5` - five documents of one family (blind set shape S7: VS7-0..4), no template: notemplate, regular, as_printed. Their inferred shapes differ, so today's Download Excel gives them five sheets.
  - `same3` - the one group of the set whose records were read with ONE template grid (VS3-4 and its two scan variants VS8-4, VX10; 5 columns, 7 rows each): template (today: three blocks on one sheet, 27 rows = 3 x 7 + 2 gaps of 3 rows), notemplate, regular, as_printed. Five documents sharing one template do not exist on disk without new model calls; this group is the templated same-layout batch.
  - `mixed3` - one wide (VS6-2, 13 template columns / 10 inferred), one narrow (Vother-1, 2 inferred columns), one scan (VX8), no template: notemplate (three sheets today), regular, as_printed.
  - `forms4` - a W-2, a 1099, a bank statement and a scan (pitt_sample_w2, irs6744_1099R_ssa1099, flowparse_bank_us, scan_carson_bank_6pg), no template.
- Self-diff: `golden_diff.py docs/t19_golden/base docs/t19_golden/base`: **473 workbooks, 97,441 cells compared, 0 differences** (docs/t19_golden/selfdiff.md). Manifest of everything (320 v2 + 140 probe + 13 batches): docs/t19_golden/manifest.json (committed; the workbooks are not).
- So the T19 golden = g_6 for every document T18 covered (proved by hash, not by assumption) + 13 batch workbooks nobody had before.
- Gemini: no live call. Ledger for this run: docs/t19_gemini_ledger.csv (tools/t19_ledger.py, hard cap 0.50, soft 0.40; installed over the T18 ledger by every tool run through tools/t19_golden.py). Spent: USD 0.00.
- To compare after a change: make a NEW folder with the same three commands (`tools/t18_golden.py --out E:\...\NEW --only v2`, `tools/t19_golden.py probe --out NEW`, `tools/t19_golden.py batches --out NEW`), then `tools/golden_diff.py docs/t19_golden/base NEW` (cell by cell) or `--against docs/t19_golden/manifest.json NEW`.

### Finding (a): when is Download Excel built?
**At download time, from the stored results.** `GET /api/jobs/{id}/export` (backend/app/api/routes/extract.py `export_job_excel`) reads the job's `DocumentResult` rows, loads the template grid from `ColumnTemplate.description`, and writes the workbook into a buffer on every call; nothing is stored (CLAUDE.md: "Exports are never stored - rebuilt on every download"). The job thread (app/services/job_worker.py) writes no workbook at all. So Phase 2 needs no move of the assembly and no model call: it changes the writers the route calls.

### Finding (b): which endpoint builds each download, and how each takes its options
| download | endpoint | options | writer |
|---|---|---|---|
| Download Excel (template-shaped) | `GET /api/jobs/{id}/export` with `layout=template` (default) | `provenance` (default true; a demo forces false), `include_audit` (Source and Review status columns), `sheets` is accepted (`per_document`/`combined`, 400 otherwise) but **ignored on this layout** | with a template: `excel_template.write_template_workbook` -> `excel_slot._write_excel` -> `_write_slot_excel(continuous=True)`: every document a BLOCK on one sheet, header strip on the block's first row, `GAP_BETWEEN_DOCS = 3` blank rows between blocks, no gap after the last; a template that is ONE table and nothing else (`template_shape.one_table`) is written as one continuous table instead. Without a template: `excel_slot._write_inferred_sheets` groups documents by `shape_signature`, one sheet per distinct shape, same-shape documents stacked as blocks. Nothing inferred: `_write_flat_table`. Then `_add_review_legend` (Legend, Categories, Anomalies, Charts) and format notes. |
| Organized | the same route with `layout=regular` (or `organized`) | `sheets=per_document` (default): one sheet per document named from its file; `sheets=combined`: `excel_organized.combine_sheets` copies every sheet under one another on `All documents` with a bold name row and one blank row between | `_organized_export` -> `excel_organized.structure_result(sources, renderer, sheets)`; reads the stored page words (perception), never the model; the stored file only when words are missing or a scan was not OCR'd at job time |
| As Printed | the same route with `layout=as_printed` | as Organized | `structure_result(..., renderer="as_printed")`; Layout check by `excel_as_printed.write_layout_check` |
| per-file ZIP | `GET /api/jobs/{id}/export/zip` | `provenance`, `include_audit` | one workbook per document, same writers |
| flat table | `POST /api/export/combined`, `POST /api/export/perfile` (routes/export.py) | body: `job_id`, `selected_columns`, `column_order`, `doc_types`, `include_needs_review_only` | openpyxl directly, scalar fields only |

The frontend (components/extract/JobResultsLayout.tsx, lib/api.ts) calls `templateExport` (export, `include_audit` for the audit variant), `organizedExport` (through the same-origin proxy, `layout=organized|as_printed`) and `zipExport`. **It never sends `sheets`**, so Organized and As Printed are always per-document sheets today, and Download Excel has no sheet choice at all.

### What already exists (read, not assumed)
- Page choice: `POST /api/extract/upload` takes `selected_pages`, ONE JSON list of 1-based pages applied to EVERY file of the batch (`uploads._parse_selected_pages` checks it against every file's page count; empty list and page 0 are refused). The job thread hands the same list to `extractor.run_extraction(selected_pages=...)` for every file; the engine drops the other pages before reading (extractor.py ~line 512) and keeps the FILE page numbers on what it reads. The page quota counts selected pages. The job row stores no page list (`job.set_mark(PAGES_MARK, n)` stores the count only), and `POST /jobs/{id}/rerun` passes `selected_pages=None`: a re-run reads every page. `POST /api/extract/page-count` gives each file's page count.
- Frontend (app/extract/page.tsx `handleExtract`): the page modal (tick boxes, "Select all", count) appears ONLY when a template is chosen AND exactly one PDF is uploaded; with no template the no-template modal opens and extraction starts with every page; a batch of two PDFs gets no picker. The list is sent only when it is a strict subset.
- Organized/As Printed `sheets=combined` (T9) exists on the server, unused by the app: one `All documents` sheet, name row + blank row between documents, widths = widest document.
- Download Excel without a template groups by inferred shape (`_write_inferred_sheets`); with a template, blocks on one sheet with 3 blank rows between (`_write_slot_excel`), or one continuous table for a one-table template (T17 `one_table`).

### Owner findings
docs/T17_OWNER_FINDINGS.md: 21 lines seen. Lines 1-17 (the `P0/P1/P2` lines) were handled in T18. Lines 18-21 are the four `T19:` lines, all about the template import of a filled workbook (one list split into tables with invented names; data kept as typed; rows not compacted; banner count disagrees with the sheet): they are Phase 0B's case A-D, handled there. None concerns pages, sheets or downloads.

- Commit: "run-t19 P0" (b80422e).

Left: phases 0B, 1, 2, 3, 4, 5. **Next: PHASE 0B.**
