# RUN T9 stage 7 - the pipeline for time

**Measured with stand-ins only.** No live model call was possible in RUN T9 (no key in the
session), so the per-call seconds below are the staging figures the owner gave (one
inference call 22.7 s with 4,167 thinking tokens for a 915-token answer; the 8-page vendor
list 608-664 s for ~10 calls, i.e. about 60-120 s per call-length in series) and the CPU
seconds are measured locally with the offline stub model (`tools/t9_profile.py`).

## Before (T8)

```
job thread: file 1 ────────────────────────────────────────────► file 2 (3 s pause) ► ...
  file:  ingest (parse, page images, OCR) ─► inference call ─► fields call ─► page calls (4 at once) ─► checks ─► save
           CPU ~7 s (carson)               1 call-length    1 call-length   ceil(8/4) = 2 waves     CPU ~4 s
  schema of document 1 reused for document 2 of the same type (wrong names, job 195)
```
Vendor list (8 pages, no template): 1 + 1 + 2 = **4 call-lengths in series** + ~7 s CPU.
Ten documents: ten times that, one after the other, plus 3 s between documents.

## After (T9)

```
job thread: files 1..4 read AT ONCE (INFER_CONCURRENCY=4), saved in upload order as each finishes
  file:  ingest ─► inference call ─► [fields call + page calls] in ONE pool (PAGE_CALL_CONCURRENCY=8) ─► checks ─► save
                                      ceil(9/8) = 2 waves
  documents of one file (a split) inferred at once; no schema shared between documents
  all model calls of the process capped at MODEL_CALL_CONCURRENCY=16 (the job-level cap)
  a repeated request (same file, template, settings, firm) answered from the in-process cache
```
Vendor list: 1 + 2 = **3 call-lengths** (one fewer); with 9 or fewer calls per wave budget the
fields call costs nothing extra. Ten documents of that size: about ceil(10/4) x 3 call-lengths
instead of 10 x 4 (limited by the model's rate limit, which the cap of 16 respects).

## Who waits for whom (after)

| stage | input | output | waits for |
|---|---|---|---|
| ingest (pdfplumber parse once per file, page images, OCR of picture pages) | file | page texts, words, images | nothing |
| template inference | the document's own pages | inferred template | ingest of THAT document |
| fields call | template, page texts | field values | inference |
| page calls (one per page with a table) | template, one page | rows | inference (not each other, not the fields call) |
| grounding, checks, arithmetic | answers, words | result | its own document's calls |
| save | result | DB rows | the files before it (upload order) |

## Seconds per stage (estimate for staging, NOT measured live)

| document | T8 (call-lengths) | T9 (call-lengths) | at 60 s / call-length | at 120 s |
|---|---|---|---|---|
| mobile_vendor_list_8pg | 4 | 3 | 240 -> 180 s | 480 -> 360 s |
| carson_bank_6pg (6 pages: page calls) | 1 + 1 + 2 = 4 | 1 + 1 = 2 (7 calls <= 8) | 240 -> 120 s | 480 -> 240 s |
| mammoth_2pg (no page calls: inference + one call) | 2 | 2 | 120 s | 240 s |
| flowparse_bank_us (1 page) | 2 | 2 | 120 s | 240 s |
| pitt_sample_w2 (1 page) | 2 | 2 | 120 s | 240 s |
| 10 documents of 1-2 pages | 10 x 2 = 20 (+27 s pauses) | ceil(10/4) x 2 = 6 | 1,227 -> 360 s | |

CPU (stub, local): carson 12.5 s wall in a fresh process, of which ~3.5 s are one-time
imports (paid once per server process), 2.5 s page images, ~4.4 s text-layer reading
(one pdfplumber parse per page; no repeated parse found in the profile), 2.2 s slot checks.

## Not reached

* The target "a 10-page document in about a minute" needs the per-call latency itself down:
  the thinking budget per call type is now a setting (`GEMINI_THINKING_BUDGET_INFER`,
  `_FIELDS`, `_PAGE`) but left at the model default, because no live run could show the
  values identical with a lower budget (stage 7.1 rule).
* Prompt shrinking (7.3) was not done: every prompt change invalidates the recorded answers
  and could not be re-recorded or shown value-identical without a key.
