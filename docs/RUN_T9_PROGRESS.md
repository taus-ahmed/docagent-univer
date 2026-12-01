# RUN T9 progress

| stage | commit | state |
|---|---|---|
| prompt saved | (this commit) | done |

## Stage 0 - real model answers (NOT DONE as asked: no key)
- GEMINI_API_KEY is NOT in this session's environment: checked as a true/false only, in the
  process, user and machine scopes (all false). The dotenv file was not read (rule). No live
  call was made, no answer recorded, no cost spent. tools/t9_record.py is written and ready
  (12 probes, record/replay, caps 60 calls / 3 USD, per-call seconds and prompt/output/
  thinking tokens/cost from the attempts' own cost_estimate, cache in local_docs/t9/llm_cache).
  To run: start the session with the key set, then
  `backend\.venv\Scripts\python.exe tools\t9_record.py record`.
- Fallback used (says what it is): tools/t9_real_flags.py replays REAL Gemini answers stored
  from older jobs (local_docs/raw, older prompts, mostly templated jobs) through the current
  code: carson 95, vendor 131, bank_us 99, mammoth 100, utah2 127, garcia 115, 1098 119,
  W-2 112, saltlake 121. No stored answer exists for bancofcal_xyz, flowparse_neobank,
  unm_paystub. Output local_docs/t9/real_flags_before.json.
- 0.3 reproduction with those answers (flags):
  carson 3 (1 "assembled from words not adjacent" on Listed Withdrawals Total $1,783.32 =
  the staging "1,783.32 not found as quoted" class; 2 side-by-side check groups not in the
  sheet); 20 page calls had no stored answer, so "58 lines but 0 extracted" there is the
  missing answers, not a reproduction. vendor 1. bank_us 10 (9 "could not be grounded" on the
  template's column 'Type Debit or Credit'). mammoth 12 (2 regions, page 2 rows dropped).
  utah2 1. garcia 3. 1098 0. W-2 5 (box 14 second entry, "does not sit under column").
  saltlake 137 (95 ungrounded, 11 "sits under column", 3 row-sum vs printed total).
- NOT reproduced (no real answer to the staging prompts): carson 50 "Sits under a different
  column"; W-2 13; 9 "A check failed" on zero values; 16 completeness reasons naming tables
  that exist; "$3,005.93 in no cell"; bank_us account-number "More than one piece";
  bancofcal "figures in no cell"; UNM row_sum hours vs amounts; W-2 "- 4,107.00" Low; DRAFT
  on correct files. Stage 5 works these classes from the code and synthetic pages.

## Stage 1 - design note
- docs/T9_DESIGN.md: page properties, what was read but not written (font family, word colour, ruled boxes as borders, rules, banding, glued separators), the mapping and the fidelity check.

## Stage 2 - no shared schema, inference parsing, parallel inference
- 2.1 Cross-document schema reuse removed (`extractor._extract_one_inner`): every document is
  inferred from its own pages; `batch_schemas` accepted and left empty. Test:
  tests/test_t9_stage2_inference.py::test_two_statements_of_one_type_are_each_inferred_from_their_own_pages
  (synthetic US $ and UK £ statements; the second never sees `WITHDRAWALS ($)` / `Routing`).
  tests/test_batch_isolation.py: the Phase 8 reuse tests replaced by one that proves the
  second sibling asks its own inference (replay miss) and the job dict stays empty.
- 2.2 Inference answer parsing: causes listed in backend/engine/json_answer.py (list wrapper,
  one-object list, text around with braces, several fences, trailing comma, wrapper key,
  truncated). `gemini_client._parse_json_robust` runs the old steps first (same value for
  every answer that parsed before) then the new ones; truncated is never repaired.
  `shape_inference._usable_answer` unwraps, never accepts an object with none of
  document_type/fields/tables/totals, logs reason + type + length + first 300 chars with
  digit runs masked, retries once only when an answer came back, then fails with the reason in
  the document's error. 8 parse tests + retry tests.
- 2.3 INFER_CONCURRENCY (default 4): the job worker reads up to 4 files at once in a pool
  (each in a copy of the context: firm locale, call context), saves them one at a time in
  upload order; read-ahead files are discarded on a cancel/drain (temp copies released);
  the 3 s delay between files only runs one-at-a-time. The documents of one file (split)
  are inferred at once, results in page order. Documented in OPERATIONS.md.
- Tests: tests/http 1019/1020 then the one cancel test updated (it asserted files after a
  cancel never START; with read-ahead they may start but are never saved - pinned at
  INFER_CONCURRENCY=1, plus a new read-ahead test, 3/3 repeat runs green); batch tests 58 passed.
- Renders: stage 2 changes no layout (inference/worker only); renders compared in stage 3.

## Stage 3 - As Printed looks like the page (commit 2ee19b9)
Code: `as_printed.py`, `excel_as_printed.py`, `excel_fit.py`, `perception.py` (v13-v15).
- 3.1 font family (Arial unless the page's font names say serif; a sans `-Roman` weight is not
  serif), word colour (red/green amounts), 8 pt floor, every non-white filled box behind a cell
  (banding, cards, panels; the smallest FILLED box, also around a ruled cell), ruled boxes
  outlined and rules as bottom borders (`apply_borders`).
- 3.2 a lone figure printed under a label's left edge is left-aligned at the label's column
  (a column of figures stays right); identifier columns under a printed heading are text and
  left-aligned; a table cell is typed under its column heading (P.O./CHECK/INVOICE stay text);
  one type per column (a zero-padded `0025` makes every digit run of the column text).
- 3.3/3.5 a right-aligned or centred span is MERGED (root cause of headings beside their
  figures: Excel aligned an unmerged heading inside its first column only); headings end on
  their figures' column; one span per printed column in a table region (banded rows had
  ragged spans); the plain-grid fallback no longer replaces a document's table grid.
- 3.4 words are cut at pair marks `· | •` (perception), a run of marks (a mask `••••4242`) is
  never split; a mark is never a cell nor glued; a dash inside a description stays text.
- 3.6 wrapped labels and multi-line titles one cell merged down, also inside boxes, rows tall
  enough for every line.
- 3.8 no column under 3 characters on the sheet.
- 3.9 tools/page_fidelity.py (permanent), counts per document; tools/t9_fid_diff.py.
- Tests: tests/test_t9_stage3_as_printed.py 33 synthetic (3+ per rule); T6/T7/T8 layout tests
  264 passed (2 assertions in test_t7b_excel_fit.py changed: the 8 pt floor wraps or widens
  instead of shrinking below 8 pt - reason in the test).
- Fidelity, 140 documents (before = commit 32c3eb3 code, after = stage 3 code, perception v13):
  total 2,257 -> 628; pair_relation 32 -> 38, pair_align 71 -> 51, column_split 670 -> 538,
  separator 171 -> 1, fill_mismatch 1,313 -> 0, text_cut 0 -> 0. Documents better 92, worse 1,
  same 47. Columns 1,204 -> 1,206, merges 4,722 -> 6,128 (right-aligned spans now merge).
  12 check items were worse in 10 documents; 3 were checker errors (fixed in the checker,
  said in its code), the identifier and mask causes fixed in the engine; re-measured in stage 4.
- Value identity (tools/t9_values.py): 0 figure differences on 140 documents in both layouts;
  text differences are only pair marks left out (listed on Layout check) and words regrouped.
- Renders LOOKED at (source vs As Printed): bank_us (sans, colours, card values under labels,
  rules; still: card outlines (rounded) and the very light banding not drawn, statement period
  dates split by the T8 range rule), carson p1 (headings over figures now; logo missing - stage
  4.10; Statement Date / Account Number values far from labels), vendor p1 (CHECK RUN / CHECK #
  over their columns; subtotal bar figure cut `4,880.0(`; PAID AMOUNT touches DUE DATE on some
  rows), 1099 (sans, borders, titles and wrapped labels one cell; `City / or` label still split),
  W-2 p1 (STILL WRONG: 35 columns, labels scattered, LibreOffice shrinks the page - not fixed),
  neobank (colours; `Opening` / `Closing` chips: labels far from values on the 3-column grid;
  `Sort code 04-00-72` wraps), UNM (borders, bold Total, columns aligned; `Document / Type`
  heading on two rows).

## Stage 4 - Regular clean and complete (commit 5533edf; 4.1 and 4.8 code went into 2ee19b9)
- 4.1 watermark by look: >= 2.5x body size, pale grey (channels within 0.08, 55-97 % light),
  over other words -> removed even on a shared line; the rest of the same mark (same size and
  ink, stacked) too. 1098 probe: `TREASURY/IRS AND OMB USE ONLY DRAFT June 3, 2024 DO NOT FILE`
  all removed from both layouts. Layout check: one row per line/run (grouped_exclusions).
- 4.2 prose off by default whatever its layout: a prose cell (5+ words, 3+ lower-case words,
  <= 1 digit word, not ending `:`) on a row with no figure is left out with its bullets / list
  numbers and short lower-case tails under it; one Layout-check row per paragraph. Carson p6
  (two columns of disclosure sentences): 82 cells -> about 10 (headings and form labels kept).
- 4.3 a running header repeated on 2+ pages (was 3) is kept once at its first place, also one
  carrying a field (T7 kept those on every page: carson's `JOHN TEST Account Number: 6547` sat
  inside the CHECKS table).
- 4.4 Regular: a page whose first row continues the previous page's last table row follows
  it with no blank row.
- 4.5 headings aligned like the figures under them (Regular); no file name in the title row;
  Arial, 8 pt floor.
- 4.8 box code + amount (`E  4,107.00`, `14H  52.00`) two cells by printed gap.
- 4.9 an operator `+ - =` printed as its own word before a figure is its own cell (a sign
  touching its figure stays the number's sign).
- 4.10 page-1 header graphic (images/curves in the top 20 %, no text-layer word inside): the
  page is OCR'd and only words inside those areas are kept, `unverified_header`, flagged on
  Layout check in both layouts. Carson: `CARSON BANK` (and `MEMBER FDI` from the FDIC logo).
- NOT DONE: 4.6 side-by-side tables aligned row by row with a spacer (W-2 page 2 Box 1/3/5);
  4.7 titles: done for stacked titles in boxes (stage 3.6), form ids `OMB No.` / `Form` not
  re-checked; 4.8 the identical layout of repeated W-2 copies and checkbox states; 4.11
  types identical in both layouts not re-measured.
- Tests: tests/test_t9_stage4_regular.py 26 synthetic.

## Stage 5 - false flags (commit bdb8aa2) - measured with STORED real answers + synthetic
- Fixed by class: a figure glued to its label in the text layer (`...Checks$1,783.32`) is
  printed (the one staging flag reproduced on a stored real answer, carson); a zero grounds
  on the printed nil mark (`-`, `--`, dash, `$ -`, `.00`); an operator minus before a figure
  grounds the negative (`- 4,107.00`); a row sum compares a column only with total figures
  printed under that column (UNM hours vs amounts).
- NOT reproduced / NOT fixed (no real answers to the staging prompts): carson 50 "sits under
  a different column", W-2 13, 16 completeness reasons naming existing tables, `$3,005.93 in no
  cell`, bank_us account-number "More than one piece" (the routing number is already excluded
  from last-4 candidates), bancofcal figures in no cell, DRAFT on correct files.
- Tests: tests/test_t9_stage5_flags.py 19 synthetic.

## Stage 6 - checked by arithmetic (commit 8e97acb)
- engine/arithmetic_check.py, level `arithmetic` ("Checked by arithmetic", in
  CONFIDENT_LEVELS, own status, cell comment). Exact sums of 2-4 non-zero machine-read values
  (fields and table cells of machine-read rows); a cut-off value with exactly ONE arithmetic
  answer is derived, marked `derived` and flagged naming the printed fragment and the derived
  value; otherwise unverified.
- Stored real answer, utah_paystub_2 (job 127): unverified 15 -> unverified 11, arithmetic 3,
  derived 1 (YTD Total Deduction read `...deductions 12` -> 712.00 = 46560 - 45848, flagged).
  saltlake 0 changed, utah_paystub_1 0 changed (no exact sum among their values as read).
- Tests: tests/test_t9_stage6_arithmetic.py 14 (3 failing-arithmetic pages stay unverified,
  two different answers derive nothing).

## Stage 7 - speed (commit 8272e65) - estimates only, see docs/T9_PIPELINE.md
- Pipeline changed: files read 4 at once (stage 2.3), documents of a file at once, the fields
  call in the page pool (was before it), PAGE_CALL_CONCURRENCY 4 -> 8, MODEL_CALL_CONCURRENCY 16
  job-level cap, no 3 s pause between files when parallel, in-process answer cache by request +
  settings version + firm, progress says saved/read.
- Profile (stub, carson): 12.5 s, ~3.5 s one-time imports, 2.5 s page images, 4.4 s text-layer
  reading (one parse per page, no duplicate found), 2.2 s checks.
- NOT DONE: thinking budget lowered (setting per call type added, left at the model default:
  no live run to show identical values); prompt shrinking (7.3); seconds measured live.

## Stage 8 - export sheets (commit 002074a)
- `GET /api/jobs/{id}/export?layout=regular|as_printed&sheets=per_document|combined`.
  per_document: one sheet per document from its file name (forbidden characters replaced,
  31 chars, unique); combined: `All documents` sheet, a header strip per document, styles,
  merges and heights copied. Layout check kept. 5 synthetic tests (3 documents, both layouts);
  bank_us + neobank: per_document 2 sheets + Layout check, combined 1 sheet + Layout check,
  both layouts. The template download (inferred sheets) is unchanged.

## Stage 9 - final runs (commits 311cc42 .. e66eddc)
Fixes found by the final runs (each with synthetic tests): 311cc42 regressions; 6fddf1c the
"printed on an earlier page" furniture rule reverted (it removed long_digital page-8
headings); 0dbf7b7 a sentence with an amount is never paragraph text; a8be532 furniture
threshold back to 3 pages (2 removed real content), printed alignment first, band filter only
for totals with 2+ figures; 97e671e cache tests no longer depend on suite order, "sans-serif" is
not a serif font; 45b3dd2 left-out paragraph text listed IN FULL on Layout check (it was cut
to 60-80 characters, so figures inside could not be read); 4686dd8 + e66eddc a repeated report
footer in the lower half of the page is kept once on its LAST page (kept on page 1 it sat in
the middle of the vendor-list table - seen in the render).
- Backend suite: full run on a8be532 + serif fix: 6,374 passed, 2 failed (the two cache tests,
  fixed in 97e671e, then green in both orders). Batched run on 45b3dd2:
  contract 3 passed, http 1,021 passed, the rest 5,355 passed / 0 failed (1 skipped, 19
  xfailed) - local_docs/t9/suite_final7.txt. After the footer fix: the furniture / Regular / position test
  files 147 passed.
- Frontend: type-check clean; node tests 104/104.
- Acceptance (contract and replay): 79 passed. Template harness replay: extraction 98.7%,
  export 98.7%, structure fidelity 100% (17/17), invented 0.0%.
- Position check (4686dd8): dev 99.3% (missing 21; 15 before the footer fix: the 6 new are
  long_digital page-8 table headings REPRINTED over a real continuation of the page-7 table
  (dates run on 05/11 -> 05/12), now written once as the T8 rule says; the answer key expects
  them on page 8 and was NOT edited); heldout 97.1% (T8 97.3%: carson's running header once).
- Page fidelity, 140 documents: total 2,257 -> 628 (pair_relation 32 -> 37, pair_align 71 ->
  48, column_split 670 -> 543, separator 171 -> 0, fill_mismatch 1,313 -> 0, text_cut 0).
  93 better, 0 worse, 47 same; 10 check items worse in 7 documents (closing-disclosure pair,
  PO-2024-0041 totals, SampleBill, long_digital/fiserv "Total during period", fiserv Gross
  Sales, isu). Probes: bank_us 5->0, neobank 0->0, carson 6->4, garcia 0->0, 1098 4->2,
  W-2 4->4, bancofcal 36->0, vendor 15->13, unm 1->1, utah2 2->1, mammoth 0->0, saltlake 0->0.
- LibreOffice, 140 x 2 layouts (lo_final2, on 45b3dd2, before the footer fix): 0 open
  errors, 0 short numbers, 0 cut text, 0 contrast; one `###` in As Printed (photo_carson: an
  OCR'd printed `#`).
- Value identity (t9_values.py, by script): every figure either layout no longer writes is
  listed on Layout check with its reason (0 not listed). Regular: paragraph/note text (21 days,
  ASC 606, 45/60/90 days, fdic instruction text), footers/headers kept once. As Printed:
  carson and long_digital running header `6547` kept once, 1098 watermark `2024` / `3`.
  Figures gained are printed words kept once (footers; the kept footer copy now carries the
  last page's counter).
- Secrets: no key pattern in the 50 changed files, the tools or the local_docs/t9 logs.
- Renders LOOKED at: render_final2 (12 probes, both layouts), render_final3 (vendor and
  carson after the footer fix).

## Item-by-item (completion rule)
Rules
- prompt saved and committed: DONE 28e8647.
- progress file after every stage: DONE (a section per stage in this file).
- one commit per stage: DONE (stage 9 has several fix commits).
- no push / merge / PR / deploy: DONE (none made).
- security rules: DONE (dotenv never read, key checked as true/false only, nothing printed;
  fluent-z-check not touched; no checkout/restore of files I did not change).
- tests in batches: DONE (suite_final7 by folder).
- classes not files, no special case: DONE (test_engine_generality passes; rules keyed on
  geometry and text shape).
- check on the 140 / test documents / scan pages: DONE on the 140 snapshot (it holds the
  testdocs and scans_made pages): 93 better, 0 worse by the fidelity count. "Hand-check every
  changed cell": NOT DONE cell by cell (checked by script and by renders).
- 3 synthetic pages per new rule: DONE (stage test files; stage 9 footer and Layout check
  rules 3 each).
- value identity by script: DONE (t9_values.py + the Layout check listing script).
- renders after every stage: DONE for stages 3, 4, 9 (stages 2, 5-8 change no layout).
Stage 0
- 0.1 live recording: NOT DONE - no GEMINI_API_KEY in the session. tools/t9_record.py ready.
- 0.2 stored answers, per-call seconds/tokens/cost: NOT DONE (same reason).
- 0.3 reproduce real flags: PARTLY - stored answers of older jobs replayed (9 probes); only
  the carson glued `$1,783.32` class reproduced; the rest NOT reproduced (see Stage 0).
Stage 1
- design note: DONE ded2e7e, docs/T9_DESIGN.md.
Stage 2
- 2.1 no shared schema: DONE 32c3eb3, test_t9_stage2_inference, test_batch_isolation.
- 2.2 inference parsing: DONE 32c3eb3, engine/json_answer.py, parse + retry tests.
- 2.3 INFER_CONCURRENCY, upload order: DONE 32c3eb3, test_job_cancel read-ahead test.
Stage 3
- 3.1 formatting carried: DONE 2ee19b9; rounded card outlines and very light banding NOT drawn.
- 3.2 alignment / identifiers text: DONE 2ee19b9; pair_align 71 -> 48.
- 3.3 span follows page: DONE 2ee19b9 (needs_merge, _unify_columns), stage3 tests.
- 3.4 one printed unit per cell: DONE 2ee19b9; separator 171 -> 0.
- 3.5 table column = one grid column: DONE for tables (column_split 670 -> 543); W-2 NOT DONE.
- 3.6 wrapped labels / titles one cell: DONE 2ee19b9, stage3 tests, 1099 render.
- 3.7 currency sign with value, blank box keeps label: DONE 2ee19b9, stage3 tests.
- 3.8 compact grid, no slivers: DONE (MIN_COL_CHARS 3, columns 1,204 -> 1,203); W-2 NOT DONE
  (35 columns).
- 3.9 fidelity tool + 20 in suite + renders: DONE 2ee19b9 + 6225250; probes NOT all at 0
  (carson 4, W-2 4, vendor 13, 1098 2, unm 1, utah2 1).
Stage 4
- 4.1 watermarks by look: DONE, 1098 render, stage4 tests.
- 4.2 paragraphs off: DONE 5533edf/0dbf7b7/45b3dd2; carson p6 82 -> ~10 cells.
- 4.3 repeated headers once: PARTLY - kept once (also with a field), footers once on the last
  page; threshold stays 3 pages, not 2 (2 removed real content); carson's header kept once on
  page 2 still sits inside the CHECKS table.
- 4.4 no blank row at a page break: DONE 5533edf (_continues_rows); vendor still has a blank
  row where page 2 reprints the group name.
- 4.5 readable: DONE for heading alignment and the title row; the shared value column across
  blocks NOT re-measured.
- 4.6 side-by-side tables aligned with spacer: NOT DONE (W-2 p2 Box 1/3/5 still staggered).
- 4.7 titles and form ids: PARTLY (stacked titles one cell; `OMB No.` / `Form` not re-checked).
- 4.8 boxed forms: PARTLY (code + amount split done; checkbox state and identical layout of
  repeated W-2 copies NOT DONE).
- 4.9 operator signs own cell: DONE 5533edf, stage4 tests.
- 4.10 page-1 logo OCR: DONE 2ee19b9 (carson CARSON BANK; split in two cells in Regular).
- 4.11 types same in both layouts: NOT DONE (not re-measured).
Stage 5
- false flags by class: PARTLY bdb8aa2 - glued label figure, zero on a nil mark, operator
  minus, row sum per column band DONE (19 tests); classes without a real answer (carson 50,
  W-2 13, 16 completeness reasons, $3,005.93, bank_us account number, bancofcal, DRAFT) NOT
  reproduced, so NOT verified fixed.
Stage 6
- arithmetic + derived: DONE 8e97acb; utah2 15 unverified -> 11 + 3 arithmetic + 1 derived;
  14 tests incl. failing pages; the frontend does not know the new status (no UI change).
Stage 7
- 7.0 pipeline restructured + flow chart: DONE 8272e65 (docs/T9_PIPELINE.md); seconds ESTIMATED.
- 7.1 thinking budget per call type: PARTLY (settings added, left at model default).
- 7.2 fields call beside page calls, caps: DONE 8272e65, test_t9_stage7_speed.
- 7.3 smaller prompts: NOT DONE.
- 7.4 cache by request + settings version: DONE 8272e65 (in-process, firm in key).
- 7.5 seconds before/after: ESTIMATE only, not measured live.
- 7.6 output identical except timing: DONE (replay suite, acceptance).
Stage 8
- sheets=per_document|combined: DONE 002074a, 5 tests + bank_us/neobank pair.
Stage 9
- backend suite in batches, frontend tests + type-check, position check, fidelity on 140,
  contract-and-replay, template harness replay, LibreOffice 140 x 2 (before the footer fix),
  value identity, secret check, render review of the 12 probes: DONE (numbers above).
