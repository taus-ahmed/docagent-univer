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
