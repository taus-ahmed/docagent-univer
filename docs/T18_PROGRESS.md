# RUN T18 progress

Branch `t18/import-and-safe-speed`, from cf1ec8e (8f4b32a is an ancestor). Read docs/RUN_T18_PROMPT.md. Scratch: E:\t18. The guard refuses deletes outside the project folder.

## PHASE 0 - pre-flight and golden snapshot: DONE
- Gemini key works and has credit (one tiny call). Spent so far: **USD 0.84 of 3.00** (the step's limit was 1.00). All calls answered by gemini-3.5-flash-lite. New ledger: docs/t18_gemini_ledger.csv (tools/t18_ledger.py; soft stop 2.40).
- Suite at cf1ec8e: 391 files, 7,024 passed, 0 failed, 64 skipped, 19 xfailed. No flaky test seen (one run).
- git status at the start: changed but not ours to commit: docs/t17_gemini_ledger.csv (the owner's t17live run), tests/reports/latest*.
- GOLDEN: docs/t18_golden (not committed; manifest.json with a hash of each workbook is). 113 documents (78 of v2, 35 probes) x 4 downloads = 452 workbooks, 94,779 cells. A probe has no template of its own: the one the program proposes is used.
- tools/golden_diff.py: against itself 0 differences; a planted value, fill, comment, number format and sheet are all found. **A second full run from the cache: 0 differences, 0 cache misses**, so the engine repeats itself and rule A can be tested.
  - Make a set to compare (about 20 minutes, 2 processes at once; do not run it beside the suite, OCR has time limits):
    `backend\.venv\Scripts\python.exe tools\t18_golden.py --out E:\t18\NEW --part 0/2` and the same with `1/2`; then `backend\.venv\Scripts\python.exe tools\golden_diff.py docs\t18_golden E:\t18\NEW`
  - Use a NEW folder each time: workbooks that exist are kept. Default mode is replay (no live call); a changed prompt shows as a cache miss.
- SEALED SET v3: local_docs/blindset_v3, 36 documents (24 digital, 12 scans), 41 pages, new random seed, new layouts (tools/blindset/v3). Hashes: docs/t18_v3_hashes.json (sha256 6f8f9ce1...). NOT opened, not run. Do not open before phase 6. (The generator was tested on a throw-away set, E:\t18\v3try, same layouts: do not run the engine on that either.)
- Owner findings: 17 seen, 0 handled (phases 1, 1B, 4).
- Left: phases 1 to 6. **Next: PHASE 1.**
