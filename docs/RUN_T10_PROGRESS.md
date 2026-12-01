# RUN T10 progress

## Step 0
- 0.1 key check: "key present" (true/false only, value never printed). DONE.
- 0.2 prompt saved docs/RUN_T10_PROMPT.md: DONE (this commit).
- 0.3 T9 commits present locally up to 05d361c: DONE (git log -15 shows 05d361c at HEAD).
  Staging runs T8 (b47e1ae): every T9 and T10 change is UNTESTED on staging.
- Working tree at start: page_model.py shows as modified but `git diff --stat` lists no content
  change (line endings only); tests/reports/latest.* modified by an earlier run. Neither touched.

## Stage 1 - map and measure (no behaviour change)

### 1.1 Pipeline map, corrected from the code at 05d361c (the prompt's map is b47e1ae)
| prompt's line | what the code does now | where |
|---|---|---|
| 1 ingest + PageModel, OCR | correct | extractor `TM.stage("ingest")`, preprocessor `TM.add("ocr")` |
| 2 inference, 1 call | correct; thinking = `GEMINI_THINKING_BUDGET_INFER` (empty = model default) | shape_inference via `_llm_json`, section `inference` |
| 3 fields FIRST and alone, then pages | WRONG since T9 8272e65: the fields call is submitted INTO the page pool beside the page calls (`page_at_a_time`, `ffut`). Pool = `PAGE_CALL_CONCURRENCY` 8. Failed pages retried one at a time (serial) after the pool; size failures go to `sized_tables` | slot_extractor.py:517-660 |
| 4 plans: one call per page, sequential, each preceded by rendering all pages at 110 dpi | PARTLY WRONG: pages are rendered ONCE per `plan_pages` call (all pages, 110 dpi), not once per call. The rest is right: `make_plans` loops pages one after another, `ask_plan` asks once more when validate() fails (the stub fails validate, so 2 calls per page). It runs in `perception_store.packed_for`, which job_worker calls in the SAVE loop (job_worker.py:1308), i.e. serially per file AFTER extraction, outside the file pool | perception_store.py:33-112, structure_engine.py:3164 |
| 4 why plans ran on staging | the code default is False and no other path calls `make_plans` (only `tools/live_structure_check.py`). So staging must have `STRUCTURE_PLANS_AT_EXTRACTION=true` set as a Railway variable. NOT verified: reading the Railway variables would also print secrets (rule: never print a key); the owner should look at that one variable | |
| 5 documents serial in job_worker | WRONG since T9 32c3eb3: files are read `INFER_CONCURRENCY` (4) at once in a thread pool, saved in upload order; documents of one split file are inferred at once (extractor.py:908) | job_worker.py:1083-1105 |
| 6 thinking budget empty | correct for INFER/FIELDS/PAGE (and the global one); plans use `GEMINI_THINKING_BUDGET_PLAN` = 0 | config.py:106-118 |
| global limit | exists since T9: `MODEL_CALL_CONCURRENCY` 16, a BoundedSemaphore in `LLMRouter.extract`. Problem found: the provider's 429 backoff `time.sleep` runs INSIDE that semaphore (a waiting call holds a slot); 429 is tried at most `LLM_MAX_ATTEMPTS` 3 times | llm_router.py:89-200, gemini_client.py:372-381 |
Other settings: `LLM_CALL_TIMEOUT_S` 120, `LLM_RETRY_BUDGET_S` 180, `LLM_BACKOFF_BASE_S` 1, `GEMINI_MAX_OUTPUT_TOKENS` 8192, `PAGE_CALL_MIN_PAGES` 6, `PAGE_IMAGE_LIMIT` 40 (model images 200 dpi, <=2048 px), plan images 110 dpi, `MODEL_RESPONSE_CACHE_SIZE` 256.
Every call's result is used (docs/RUN_T8_MODEL_CALLS.md still holds); plans are used only by the Organized export (`stored_plans`), never by the values.

### 1.2 Per-stage table, stub model + latency model (tools/t10_stages.py, local_docs/t10/stages_baseline.json)
STAND-IN latencies (no real call yet): inference 23 s (T9 staging figure), fields 60 s, page 60 s,
plan 15 s. CPU seconds are measured. Estimate = CPU + model wall / scale. Plans measured with
`STRUCTURE_PLANS_AT_EXTRACTION` on (as staging appears to run).
The stub never reaches page-at-a-time (its inferred template has no per-page band), so pages = 0 calls here.

| doc | pages | calls (inf/fields/plan) | ingest | ocr | inference | fields+pages | cpu extraction | plans (serial) | render | export | critical path |
|---|---|---|---|---|---|---|---|---|---|---|---|
| vendor list | 8 | 1/1/16 | 3.7 | 0 | 23 | 60 | 5.6 | 247 | 1.0 | 5.7 | **337** |
| carson | 6 | 1/1/12 | 3.1 | 0 | 23 | 60 | 3.6 | 185 | 1.0 | 13.1 | **273** |
| mammoth | 2 | 1/1/4 | 1.2 | 0 | 23 | 60 | 1.3 | 62 | 0.8 | 0.6 | **147** |
| bank_us | 1 | 1/1/2 | 0.9 | 0 | 23 | 60 | 0.9 | 31 | 0.6 | 0.2 | **116** |
| W-2 | 3 | 1/1/6 | 2.9 | 0 | 23 | 60 | 3.1 | 94 | 0.9 | 2.9 | **181** |
Critical path = ingest -> inference -> [fields + pages] -> checks -> (save loop) plans one page after another.
With plans on, plans are the largest serial stage (vendor 247 of 337 s).
- 1.1 DONE (table above, read from the code). 1.2 DONE (stub + stand-in latencies; local_docs/t10/stages_baseline.json). Renders: no layout change in Stage 1.

## Stage 2 - make the pipeline fast (engine only, values identical)
- 2.1 DONE: one process-wide limit `MODEL_CALL_CONCURRENCY` (16 -> 8) for every call through
  `LLMRouter.extract` (inference, fields, pages, retries, plans). A 429 (not a daily quota) is
  now handed back by the provider at once (`RATE_LIMIT_BY_ROUTER`) and waited out by the
  router OUTSIDE its slot: Retry-After, else exponential + jitter, capped `RATE_LIMIT_MAX_WAIT_S`
  60, `RATE_LIMIT_TRIES` 5. Before: the provider slept inside the slot, 3 tries. Evidence:
  tests/test_t10_stage2_speed.py (8 tests): 429 asked again with the same request, gives up
  after 5, a 400 not retried, Retry-After honoured, never more than the limit in flight,
  provider does not sleep, and 4 stub documents with 30% of calls refused (seeded): no failed
  document, extracted_fields and rows identical to the clean run.
- 2.2 DONE in T9 (8272e65, verified in the code at slot_extractor.py `ffut`): the fields call
  is submitted into the page pool with all pages; page calls take only the template and their
  own page. Test test_t9_stage7_speed passes.
- 2.3 PARTLY DONE: plan calls of a document now run at once (`PLAN_CALL_CONCURRENCY` 8, each
  through the limiter), stored in page order; pages were already rendered once per document
  (110 dpi), not per call. Evidence: test_plan_calls_run_at_once_and_give_the_same_plans
  (serial and parallel plans identical); stub latency model: vendor plans 247 s -> 39 s.
  Why staging ran plans: a deployment variable (see Stage 1) - a boot log line now says
  `STRUCTURE_PLANS_AT_EXTRACTION=on/off` and the limits. NOT DONE: skipping the model where the
  geometry plan validates - it needs real model plans to compare by the fidelity check, and
  the recording cap (60 calls) is used for the extraction calls (Stage 3); see Stage 3.
- 2.4 DONE: `DOCUMENT_CONCURRENCY` 3 (INFER_CONCURRENCY kept as the older name, wins when set;
  default now empty). Same limiter. Evidence: tests/http/test_t10_document_concurrency.py
  (5 stub documents, 3 at once, c fails, e cancelled: a,b,d saved in order, c failed, e
  cancelled, job cancelled with 3 successful); test_job_cancel still passes.
- 2.5 settings exist (INFER/FIELDS/PAGE/PLAN); values decided in Stage 3.3.
- 2.6 moved to Stage 3 as a trial on the real answers (a prompt change made before recording
  could not be shown value-identical; H4).
- 2.7 DONE: `model_call_wait` (waiting for a slot) and `model_rate_wait` (waiting out a 429)
  added to the per-job timings; test_the_wait_for_a_slot_and_for_a_rate_limit_are_in_the_timings.
- Value identity: templated replay harness unchanged (98.7%, 389 high, 0 invented, cache 10
  hits 0 misses). The no-template replay stops on a CacheMiss for EXP-2024-0081 - the SAME on
  the unchanged HEAD (worktree check), i.e. older than T10 (T9 prompt changes).
- Known before T10: tests/http/test_logs_carry_no_content.py fails 3 when run after
  test_llm_router.py in one process; same on unchanged HEAD.
- Renders: Stage 2 changes no layout code (make_plans order kept, tested), no render needed.

## Stage 5 - Regular: open items (work started while Stage 3 recorded; layout only, no model)
- 5.2 cause (carson): the running header `JOHN TEST Account Number: 6547` repeats on pages 2-6;
  it is kept once at its first place, the top of page 2 - and page 2's first table repeats
  page 1's table headings (a continuation, `reprinted`), so the header sat between page 1's
  rows and their continuation. The 3-page threshold is NOT what put it there. Fix (class):
  `_kept_header_after_continued_table` - a region made only of kept running-header lines,
  printed before a page's first table that continues the previous page's last table (marked
  continued, or its heading line equals that table's heading), is placed right after that
  table (same page, same words). Carson now: header after the page-2 transactions, before CHECKS.
  Tests (synthetic, tests/test_t10_stage5_layout.py): continued table -> header after it and
  kept once; new table -> header stays on top; other text before the table -> stays. The first
  test FAILS with the rule switched off (checked).
- 5.3 cause (vendor list): the group key (vendor no. + name) is bold on every record row and
  the page join refused ANY bold row, so every page break got a blank row (7 of 7 joins).
  Fix (class, excel_organized._continues_rows): bold cells allowed when they are the same
  carried key columns in both rows (each row also holds plain cells); a group heading printed
  at a page foot (only bold key cells) continues when the next page's first row starts with
  the same key. A bold heading / total row is still never a continuation. Tests: 2 new (5
  cases), T9's 3 cases still pass.
- 5.7 cause (carson logo): OCR boxes of `CARSON` (17 pt) and `BANK` (24 pt) have baselines
  7.6 pt apart (> line tolerance 3 pt), so two lines, and then a 16 pt gap (> gutter) cut
  them into two cells. Fix (class): perception `_join_ocr_runs` (two OCR-only pieces side by
  side, boxes overlapping >= 70% of the shorter height, gap < that height, nothing between ->
  one line) and structure_geometry `_display_run` (two OCR words >= 1.5x body size, gap <
  their height -> one cell). Text-layer words never. PERCEPTION_VERSION 16 -> 17. Carson now
  `CARSON BANK` one cell. Tests: 3 synthetic. Check dates under `Date` (CHECKS): the Regular
  dump puts each check's date in the Date column (B) of its record (rows 41-43 page 2,
  rows 1-5 page 3) - to be confirmed on the render.

## Stage 3 - real answers recorded once
- 3.1 DONE: tools/t10_record.py (from t9_record.py; caps 60 calls / 3 USD; per-call kind,
  seconds, prompt/output/thinking tokens, cost) recorded the 12 probes, one run each, into
  local_docs/t10/llm_cache (the replay cache; gitignored). 42 live calls, $0.684, 0 refused
  by the cap; 38 answers stored, 4 calls failed (1 max_tokens on carson, transient timeouts on
  the vendor list's big group). Replay is deterministic: record vs replay 2,798 values, 0 differ.
  The key was never printed (checked as true/false only).

| doc | wall s | calls | kinds | s/call mean (max) | prompt tok | output tok | thinking tok | cost $ |
|---|---|---|---|---|---|---|---|---|
| carson_bank_6pg | 74.5 | 8 | inference 2, fields 1, page 5 | 17.6 (36.0) | 38,155 | 11,563 | 20,810 | 0.0924 |
| bancofcal_xyz | 72.3 | 3 | inference 1, fields 1, other 1 | 23.3 (32.8) | 9,533 | 6,543 | 10,440 | 0.0453 |
| mobile_vendor_list_8pg | 551.6 | 7 | inference 1, fields 1, sized groups 5 | 77.7 (242.1) | 37,502 | 27,554 | 50,272 | 0.2058 |
| flowparse_bank_us | 36.9 | 2 | inference 1, fields 1 | 17.9 (19.5) | 4,873 | 2,345 | 6,185 | 0.0228 |
| flowparse_neobank | 20.6 | 2 | inference 1, fields 1 | 9.7 (13.6) | 4,022 | 1,743 | 2,628 | 0.0121 |
| mammoth_2pg | 40.8 | 2 | inference 1, fields 1 | 19.4 (32.7) | 8,022 | 5,247 | 3,669 | 0.0247 |
| utah_paystub_2 | 30.1 | 2 | inference 1, fields 1 | 13.2 (14.1) | 4,109 | 1,400 | 4,116 | 0.0150 |
| unm_paystub | 82.0 | 3 | inference 1, fields 1, other 1 | 26.8 (44.3) | 7,743 | 5,437 | 13,680 | 0.0501 |
| garcia 1099 | 58.0 | 3 | inference 1, fields 1, other 1 | 18.7 (30.7) | 7,480 | 2,762 | 10,687 | 0.0359 |
| 1098 | 29.2 | 2 | inference 1, fields 1 | 13.8 (18.8) | 4,796 | 1,647 | 4,716 | 0.0173 |
| pitt_sample_w2 | 141.1 | 4 | inference 2, fields 2 | 33.7 (65.2) | 24,642 | 12,573 | 20,014 | 0.0889 |
| saltlake_paycheck | 159.5 | 4 | inference 1, fields 1, other 2 | 29.1 (70.8) | 14,646 | 9,238 | 18,451 | 0.0736 |
| TOTAL | | 42 | | | 165,523 | 88,052 | 165,668 | 0.684 |

  Per call kind: inference 14 calls, 20.1 s mean, 3,958 thinking / 512 output tokens;
  fields 13, 30.2 s, 4,075 / 3,375; page 5, 14.5 s, 1,748 / 1,498; other (sized groups,
  retries) 10, 54.4 s (max 242), 4,854 / 2,952. Thinking tokens (166k) exceed output (88k).
- 3.2 compared with Stage 1 (stand-ins inference 23 / fields 60 / page 60): real inference 20 s
  (close), real fields 30 s and page 15 s (stand-ins were 2-4x too high). The real time is held
  by the vendor list's SIZED GROUPS, which Stage 1 could not see (the stub never sizes):
  3 groups of ~25k output tokens asked ONE AFTER ANOTHER before the fields call; group 4-6
  outran the 120 s timeout twice (242 s lost) and was then halved.
- Found from the real recording and fixed (engine speed, values identical): the sized groups
  now run AT ONCE, beside the fields and page calls (`page_at_a_time` starts them in the
  pool's time; `sized_document` asks its fields call beside the groups). Vendor list with the
  same prompts: 551 s -> 252 s; values 1,356 of 1,356 identical (tools/t10_valdiff.py).
  Tried and NOT kept: capping each group at 12,000 output tokens (`SIZED_GROUP_MAX_TOKENS`)
  gave 92 s but changed 99 of 1,356 values on the real answers (CHECK DATE empty on 41
  page-2 rows, P.O. 9, the duplicated Vendor Number 49) - the setting stays 0 (off) and is
  documented for the owner. Re-recording cost of that trial: $0.185 (6 calls).

## Stage 4 - real flags (REAL recorded answers, replayed through the code; commit 09dd161)
Flags per probe, BEFORE = the code that recorded (Stage 2), AFTER = f3 replay (numbers below,
filled from tools/t10_flags.py). Values identical before/after on every probe (t10_valdiff).
Causes found on the real answers, each fixed by class, each with synthetic tests
(tests/test_t10_stage5_layout.py):
- vendor 63 "could not be grounded": the GROUP KEY (vendor no./name) is printed once on the
  group line; the model also wrote it under `Vendor Number`, which the code's group-column
  guess did not name, so it was checked against the record only. Fix: any non-amount value is
  also checked against its row's group line (slot_extractor). False flag: the value IS printed.
- W-2 6 row-sum mismatches against `$176,100`: the "total" was the sentence "Note: Total
  Social Security Wage Base Not to Exceed $176,100". Fix: a line with >= 8 words before its
  figure is a sentence, never a printed total (source_inventory `_total_in_a_sentence`).
- carson 14 "does not sit under Date/Amount": the columns were read from ANOTHER table's
  heading line (CHECKS `Number Date Amount` x3 matched DAILY BALANCE's `Date`, `Amount`);
  fix: of heading lines naming as many headings, the one with the fewest other words wins
  (text_layer.column_bands). Plus a value under the 2nd/3rd copy of a repeated heading is
  under its own column (`_under_a_repeat_of_its_heading`).
- carson 15 completeness reasons naming tables that exist ("Page 1 prints about 13
  transaction lines of table 'CHECKS'"): those lines were extracted into TRANSACTIONS; a page
  whose candidate lines went to another table of the same kind is not a lost page.
- mammoth 11 rows of page 2 left out ("2 regions match this table"): page 2 reprints the
  heading, which the region rule reads as a NEW table; dated rows whose dates run on across
  the break now continue the table (`_dates_run_on`). NOTE: the rows are bound now; the
  values written are the model's (unchanged), the flag goes.
- T9's synthetic-only classes on the real answers: operator minus (W-2 "- 4,107.00"): the
  real W-2 answer writes 4,107.00 in its own row without a sign flag - no Low on it in the
  real flags; zero-vs-dash "A check failed" on zero values: NOT reproduced by these 12 real
  answers (no such flag in any probe); own-column sums (UNM hours vs amount): UNM has no
  row-sum flag in the real answers (T9's band rule holds).
- NOT reproduced by the real answers (no flag of that class in any of the 12 probes):
  "$3,005.93 in no cell", bank_us account number "More than one piece of information"
  (bank_us has 0 flags), 9 "A check failed" on zeros, "DRAFT on correct files" for bank_us /
  neobank / 1098 (draft False on all three).
- Left (real, not fixed - genuinely open or a real defect kept flagged): bancofcal 8 "sits
  under Previous Year, not Current Year" + 4 row sums (model swapped/merged year columns on
  some rows - kept); W-2 Box 12 13 "Code column" flags (codes printed in two column groups -
  cause not fixed); W-2 Box 14 multi-line descriptions ungrounded (model joined lines);
  saltlake 31 flags / 181 needs review (OCR pages: unverified by design); carson fee-table
  sums (real sum mismatch). Not removed because they may be real.

## Stage 5 - Regular (commit af208bd)
- 5.1 PARTLY DONE: drawn boxes side by side with a title each (W-2 page 2 Box 1 | Box 3 |
  Box 5) are laid out side by side, printed order, one spacer column, row k of each box on
  one sheet row (`_panel_bands`, `_place_with_panels`); a band is used only when every box
  places all its words, else the page is laid out as before. Tests: 3 synthetic (side by
  side + aligned; one box -> unchanged; a word across boxes -> unchanged; the first FAILS
  without the rule). Census over the 140: fires on 9 documents (CD H25B x2, H25E, LE H24B,
  portland_po x2, sonoma, fidelity_brokerage (no longer after the narrowing), W-2).
  NOT DONE: W-2 Box 2/4/6 band (its boxes have no straight top rule - not detected); in the
  W-2 the sheet's shared columns make the boxes far apart (widths come from page 1's
  text); Box 1's stray text-layer "0" words shift its rows from row 6 down; "tables with the
  same headings across pages merge" is the existing continuation rule, not changed.
- 5.2 DONE (see above, commit af208bd; renders: carson Regular row 81 header, row 83 CHECKS).
  The 3-page threshold stays: the 2-page question was not reached (the header's position,
  not the threshold, put it inside the table).
- 5.3 DONE (vendor Regular render: 117 rows, blank rows only at 2, 4, 112, 114 - none at the
  7 page breaks).
- 5.4 boxed forms (checkbox state, W-2 copies identical, box numbers, box 12/14 pairs): NOT DONE.
- 5.5 form ids as separate cells: NOT DONE (not re-checked).
- 5.6 types re-measured on the 140: NOT DONE.
- 5.7 DONE: `CARSON BANK` one cell (render row 5); check dates sit under `Date` (render rg-2:
  4416..4451*, dates in the Date column, one table across pages 2-3).

### Stage 4 numbers (tools/t10_flags.py on local_docs/t10/results/*.record.json vs *.record_f3.json)
| probe | flags before -> after | unsettled before -> after | completeness items | DRAFT |
|---|---|---|---|---|
| carson_bank_6pg | 20 -> 9 | 72 -> 22 | 19 -> 6 | yes -> yes |
| bancofcal_xyz | 13 -> 13 | 29 -> 29 | 5 -> 5 | yes -> yes |
| mobile_vendor_list_8pg | 66 -> 21 | 65 -> 20 | 1 -> 1 | yes -> yes |
| flowparse_bank_us | 0 -> 0 | 0 -> 0 | 0 | no |
| flowparse_neobank | 1 -> 1 | 0 -> 0 | 0 | no |
| mammoth_2pg | 12 -> 0 | 2 -> 0 | 2 -> 0 | yes -> NO |
| utah_paystub_2 | 1 -> 1 | 38 -> 38 | 1 | yes |
| unm_paystub | 6 -> 6 | 1 -> 1 | 0 | yes |
| garcia 1099 | 3 -> 3 | 6 -> 6 | 2 | yes |
| 1098 | 0 -> 0 | 0 -> 0 | 0 | no |
| pitt_sample_w2 | 37 -> 31 | 39 -> 33 | 7 -> 1 | yes |
| saltlake_paycheck | 36 -> 19 | 183 -> 183 | 2 -> 2 | yes (OCR pages: unverified by design). f3 showed 2 -> 3: the sentence-total rule made the check fall back to every total line (NET PAY DISTRIBUTION vs a taxes subtotal); fixed (sentence lines dropped AFTER choosing the named lines), replay f4: 2 |
Value identity record vs f3: 2,853 values; 0 changed; 55 ADDED (mammoth page 2: 11 rows x 5
cells the region rule used to leave out; now written, all grounded, 0 flags).

### Stage 3.3 - lower thinking budgets on the real answers (re-recording only the changed calls)
| call kind | budget tried | s/call before -> after | values changed (of all 12 probes) | kept? | extra cost |
|---|---|---|---|---|---|
| inference | 0 | 20.1 -> 4.7 | 3,903 of 4,423 (templates change, so every later call changes) | NO | $0.52 |
| fields | 0 | 30.2 -> 13.6 | 54 (beyond mammoth's 55 code-side additions) | NO | $0.12 |
| page | 0 (carson, the only probe with page calls) | 14.5 -> 7.1 | 20 of 399 | NO | $0.02 |
Plan budget stays 0 (unchanged). No budget lowered: every trial changed values (H4).
Total live spend in T10: $0.684 (recording) + $0.185 (group-size trial) + $0.52 + $0.12 + $0.02
= about $1.53 (+ calls that timed out, billed $0 by the attempt records), under the $3 cap.

### Stage 3.4 - staging estimate from the real calls (local walls with the T10 pipeline)
| doc | staging (T8) | T10 local, real calls | what holds the time |
|---|---|---|---|
| mobile_vendor_list_8pg | 664 s | 252 s (was 551 s before the parallel groups) | one ~25k-token sized group (pages 4-6) outruns the 120 s timeout twice (242 s) before it is halved |
| carson_bank_6pg | - | 74.5 s | inference 2 calls + the page pool (max call 36 s) |
| mammoth_2pg | - | 40.8 s | inference + fields in series |
| flowparse_bank_us | - | 36.9 s | inference + fields in series |
| pitt_sample_w2 | - | 141 s | 2 documents in the file, inference + fields each (max call 65 s) |
Staging adds the structure plans if `STRUCTURE_PLANS_AT_EXTRACTION` stays on there: now one
parallel wave (~15-35 s), was one call per page in series. TARGET NOT MET: a 10-page document
in ~1 minute - the vendor list is ~4x over; the time is held by the oversized group and by
thinking (166k thinking vs 88k output tokens). The two levers that would reach it (smaller
groups, lower thinking) both change values on the real answers, so they stay off for the owner
to decide. Ten 10-page documents: DOCUMENT_CONCURRENCY 3 with the call limit 8 -> about
ceil(10/3) x the single-document time if the model's rate limit allows.
- 3.1-3.4 DONE (3.4's target NOT met, reason above).

## Stages 6-8 and final runs
- Stage 6 (As Printed items 6.1-6.8): NOT DONE - not reached (time went to Stages 2-5).
  As Printed fidelity unchanged by T10: page_fidelity on all 140, before (1d29a7b) vs after
  (0ddedee): better 0, worse 0, same 140, check items worse 0. The 10 T9-worse items
  (closing-disclosure pair, PO-2024-0041 totals, SampleBill, long_digital/fiserv, isu) were
  NOT worked on; they are no worse than at T9.
- Stage 7: position check after the last change: dev 99.3% (21 missing, same as T9), heldout
  97.1% (T8 97.3%) - NOT DONE: the 21 missing items were not traced item by item; heldout
  did not return to 97.3%. No key edited.
- Stage 8.1 hand check of every changed cell: NOT DONE cell by cell. Changed cells were
  checked by script (values on real answers: 0 changed, 55 added on mammoth; corpus: 0 lost)
  and by renders of 3 probes (W-2, carson, vendor), not all 12.
- Stage 8.2 final runs after the last code change (0ddedee):
  * backend suite in batches (local_docs/t10/suite1.txt, started before the last two
    fixes): acceptance 79 passed; contract 3; http 1016 passed / 6 failed -> 5 were my bug
    (a set stored on a page, structure edits TypeError) FIXED in 0ddedee and re-run (15
    passed), 1 is test_worker_base_exception - flaky and OLDER than T10 (fails on the
    unchanged base worktree too, a different parameter each run); top-level batches: 1664 +
    642 (1 failure: my comments named test files - FIXED, re-run 4 passed) + 430 + 281 passed;
    remaining batches: all passed (top-level 91-264: 281 + 345 + 568 + 262 + 593 passed). Re-run on the final code (0ddedee): tests/http + generality + T10 tests: 1,050 passed, 0 failed (the flaky base-exception test passed this time).
  * templated harness replay: 98.7%, 0 invented, cache 10 hits 0 misses (after Stage 2;
    the engine changes after it touch only no-template paths and flags).
  * no-template harness replay: stops on a CacheMiss (EXP-2024-0081) - older than T10.
  * layout snapshot 140: 9 documents changed (box layout, header move), 0 words lost.
  * page fidelity 140: same 140, worse 0.
  * value identity (t9_values) 140: 0 lost, 4 documents gain words that were in no cell.
  * value identity on real answers (t10_valdiff, 12 probes): 2,853 values, 0 changed, 55
    added (mammoth page 2 rows).
  * secret check: the key's value appears in none of 2,794 files (docs, tools, tests,
    backend, local_docs/t10 caches and logs) - checked in-process, only a count printed.
  * frontend tests / type-check: NOT RUN - no frontend file changed in T10.
  * LibreOffice conversion of all 140 in both layouts: NOT DONE (renders of 3 probes only).
- Stage 8.3 speed re-check: 429 stub test (8 tests) and 5-document job test pass after the
  last change; per-stage seconds on the real answers above (Stage 3.4).

## Item-by-item (completion rule)
- 0.1 key check: DONE (true/false only). 0.2 prompt committed: DONE 9d11248. 0.3 T9 present: DONE.
- 1.1 map corrected: DONE 1d29a7b (table above). 1.2 stage table: DONE (stub + stand-ins;
  real numbers in 3.2).
- 2.1 limiter 8 + 429 outside the slot: DONE 0ec031c, 8 tests incl. 30% 429 run.
- 2.2 fields beside pages: DONE (T9 8272e65, verified); T10 also put sized groups and the
  sized fields call beside them: DONE 09dd161 (vendor 551 -> 252 s, values identical).
- 2.3 plans: render once (already), parallel through the limiter: DONE 0ec031c + test;
  why plans ran on staging: a deployment variable (code default off; boot log line added);
  skip the model where geometry validates: NOT DONE (needs recorded model plans).
- 2.4 DOCUMENT_CONCURRENCY 3: DONE 0ec031c, 5-document test (one fails, one cancelled).
- 2.5 budgets per call type: settings exist; lowered values: NOT KEPT (3.3, every trial
  changed values).
- 2.6 prompt shrinking: NOT DONE (any prompt change re-records and was not shown identical).
- 2.7 limiter wait time in timings: DONE 0ec031c, test.
- 3.1 recording: DONE ($0.684, 42 calls). 3.2 real table: DONE. 3.3 budget trials: DONE
  (none kept, $0.66 extra). 3.4 staging estimate: DONE, target NOT met (vendor ~4x).
- 4 real flags: PARTLY DONE 09dd161/2822fe2 - 6 classes fixed with tests; flags before ->
  after in the Stage 4 table; classes left open listed there.
- 5.1 PARTLY DONE (af208bd/0ddedee): W-2 Box 1|3|5 side by side and aligned; Box 2/4/6 band
  not detected; W-2 columns far apart.
- 5.2 DONE af208bd (+3 tests, carson render). 5.3 DONE af208bd (+2 tests, vendor render).
- 5.4 NOT DONE. 5.5 NOT DONE. 5.6 NOT DONE. 5.7 DONE af208bd (+3 tests, carson render).
- 6.1-6.8 NOT DONE. 7 NOT DONE (numbers only). 8.1 NOT DONE cell by cell. 8.2 PARTLY DONE
  (list above). 8.3 DONE (tests).
- H1-H11: H1 key present; H2 speed first then record (one exception: the sized-group fix was
  found FROM the recording and re-recorded only the changed calls); H3 limiter + 429;
  H4 every budget/size trial that changed a value was dropped; H5 $1.53 of $3; H6 not
  reached; H7 no file-name rule (generality test passes); H8 corpus 0 worse; H9 3 probes
  rendered and looked at; H10 batches; H11 timings are local, staging estimates only.

## DATA LOSS at the very end of the run (my error)
After the last commit I removed the temporary base worktree (%TEMP%\claude\t10_base) with
`git worktree remove --force`. I had put a junction inside it, `local_docs` ->
E:\docagent-integration\local_docs, so the base code could read the corpus. Git followed the
junction and DELETED THE CONTENTS of E:\docagent-integration\local_docs (gitignored, not in git).
The T9 worktree E:\t9_before_wt\local_docs is a junction to the same folder, so it is empty too.
Lost: DocAgent_testdocs (copies with 71 PDFs exist in E:\docagent-univer\local_docs and
E:\docagent-univer-tests\local_docs), the T5-T10 caches and check outputs, local_docs/raw
(stored job answers), and the T10 real recordings (local_docs/t10/llm_cache, results,
calls_*.json - about $1.53 of live calls). Every number in this file was measured BEFORE the
deletion; the committed code and tools are untouched. Nothing was restored (owner decides).
