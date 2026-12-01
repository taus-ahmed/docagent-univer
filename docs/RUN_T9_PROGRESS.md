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
