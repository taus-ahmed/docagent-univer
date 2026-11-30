# RUN T8 stage 5.3 - model calls per document (read from the code, no call made)

All model traffic goes through `LLMRouter.extract`; every call's seconds are now summed
into `timings.model_calls` and counted in `timings.model_calls_count` on the result.

## Calls a no-template document makes

| step | where | calls | when |
|---|---|---|---|
| template inference | `shape_inference.infer_template` via `_llm_json` | 1 | every document with no template (0 when a batch-reused schema fits) |
| fields (+ small tables) | `slot_extractor.page_at_a_time` / whole call | 1 | always when the template has fields or tables that are not asked per page |
| table rows, one page per call | `page_at_a_time.one` | 1 per page | `PAGE_CALL_MIN_PAGES` (6) or more pages, a table, and a text layer |
| page retry | `page_at_a_time`, `retry:page` | <= 1 per page | only a page whose call failed or whose answer left out its table; logged (RUN T8) with the reason |
| sized groups | `sized_tables` / `sized_document` | 1 per group | estimated answer >= 60% of the output limit |
| inside each call (`_llm_json`) | vision -> text fallback, then one retry | <= 3 attempts | text fallback only after a refused vision call; one retry only for MAX_TOKENS / invalid JSON / empty / no candidate |
| summary narrative, categories | job options | 0-2 | only when the user asks for them |
| structure plans | `perception_store.plan_pages` | 1 per page | only with `STRUCTURE_PLANS_AT_EXTRACTION` (off) |

No call's result goes unused in this list: the reused-schema trial is thrown away only when
it fills under 40% of the slots (it then re-infers, by design).

## Parallel
Page calls run in a pool of `PAGE_CALL_CONCURRENCY` (default 3 -> **4** in RUN T8), each in
a copy of the context. The fields call still runs BEFORE the page pool (not changed: with
the stub the page-at-a-time path is not reached on the corpus, so a change to its order
could not be shown to leave the output identical).

## Estimate (NOT measured - no model was called)
mobile_vendor_list_8pg, no template: 1 inference + 1 fields + 8 page calls = 10 calls (+ any
retries). With concurrency 3 the 8 page calls take 3 waves; with 4, 2 waves. If the 608 s of
job 190 was about 5 call-lengths in series (inference, fields, 3 waves), one call is ~120 s
and concurrency 4 saves about one wave, ~120 s, to ~480 s; the non-model part measured here
went from 12.7 s to 6.9 s (stub). Running the fields call inside the page pool would save one
more call-length; not done.
