# RUN T17 progress

Owner findings (docs/T17_OWNER_FINDINGS.md): the file did not exist at the start of phase 0 (0 seen, 0 handled).

## PHASE 0 - pre-flight
- Branch `t17/verify-and-close`, HEAD f88b40a at the start (f17d71f is an ancestor). DOCAGENT_TESTDOCS present (105 files); Gemini key present.
- `git status` at the start: M tests/reports/latest*; untracked: docs/RUN_T17_PROMPT.md, t15_loop.ps1, t15_outputs/, a stray `t11_gate.py --ids ...` file, tests/reports/latest-notemplate-incomplete.json.
- Backend suite (384 files): 6966 passed, 64 skipped, 19 xfailed, 0 failed. No flaky test seen.
- T16 scores replayed from the cache (186 hits, 0 live): every number of the last column of docs/t16_scorecard_final.md reproduces (dev 99.9/99.5/99.9/99.9; sealed after the fixes 99.7/99.3/94.4/94.3).
- Prices: Google's page (read 2026-12-07) lists gemini-3.5-flash-lite at 0.30 / 2.50 USD per million, the same as 2.5-flash was; gemini-2.5-flash is routed to gemini-3.5-flash-lite since December 1, 2026 (the prompt said October 16). So T16's ledger was right by luck.
- **PHASE 0: DONE**

## !! BLOCKER found 2026-12-07 18:54: the Gemini account has no prepaid credit left
Every call answers HTTP 402 "prepayment credits are depleted" (all models). Spent by this run: USD 0.49 of 4.00.
**Owner: top up at https://ai.studio/projects. If production or staging uses the same Google project, client jobs fail too.**
Work that needs no model call goes on. NOT measured until it is topped up: live accuracy on v2, the rest of the real documents, the bake-off's model methods, the model check.
Failed stand-in results of the real-document run (local_docs/t17_real) must be run again with --force.

## PHASE 1 - safe to deploy
- The model is a setting with the measured default `gemini-3.5-flash-lite`; DEPLOY_NOTES says which Railway variable wins.
- Docker image builds (1.56 GB, site-packages 696 MB), tools/verify_image: all passed. RapidOCR forced to fail: Tesseract reads, nothing crashes. The models load at boot on a thread (6 s), so no request waits.
- 10-page scan in a container with 2 CPUs: T16 173 s reading + 83 s layout, peak 1.8 GB; now 112 s + 81 s, peak 0.75 GB. Two scans at once: 1.06 GB. **One scan fits in 1 GB; two at once need 2 GB.**
- Found: T16 ran the OCR inside the download request, or (with STRUCTURE_OCR_AT_EXTRACTION) never ran the second reading at all. The job now does both.
- `npm run lint` runs. Pre-check on 10 probes end to end: worked (USD 0.17). Editor e2e on a fresh stack: 19 of 19.
- Suite (385 files): 6975 passed, 1 failed (test_t1_perception_store: counted the cache's entries; the test was fixed). No flaky test.
- Owner findings: file does not exist (0 seen).
- **PHASE 1: DONE**
