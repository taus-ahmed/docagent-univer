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
