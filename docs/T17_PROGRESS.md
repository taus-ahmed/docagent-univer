# RUN T17 progress

Owner findings (docs/T17_OWNER_FINDINGS.md): the file did not exist at the start of phase 0 (0 seen, 0 handled).

## PHASE 0 - pre-flight
- Branch `t17/verify-and-close`, HEAD f88b40a at the start (f17d71f is an ancestor). DOCAGENT_TESTDOCS present (105 files); Gemini key present.
- `git status` at the start: M tests/reports/latest*; untracked: docs/RUN_T17_PROMPT.md, t15_loop.ps1, t15_outputs/, a stray `t11_gate.py --ids ...` file, tests/reports/latest-notemplate-incomplete.json.
- Backend suite (384 files): 6966 passed, 64 skipped, 19 xfailed, 0 failed. No flaky test seen.
- T16 scores replayed from the cache (186 hits, 0 live): every number of the last column of docs/t16_scorecard_final.md reproduces (dev 99.9/99.5/99.9/99.9; sealed after the fixes 99.7/99.3/94.4/94.3).
- Prices: Google's page (read 2026-12-07) lists gemini-3.5-flash-lite at 0.30 / 2.50 USD per million, the same as 2.5-flash was; gemini-2.5-flash is routed to gemini-3.5-flash-lite since December 1, 2026 (the prompt said October 16). So T16's ledger was right by luck.
- **PHASE 0: DONE**
