# RUN T22 PROGRESS

## Run 1 - Step 1 TWINS AS A PERMANENT CHECK - DONE

No engine change (only tests/, tools/, docs/, CLAUDE.md). No model call, nothing pushed.

What changed:
- `docs/twins.json` - the manifest: 26 pairs (scan member, digital member or its cut first pages, sha256 of both files, kind photo/scan, pages; `ground_truth: false` for isu_paycheck, whose "digital" text layer was itself OCR). Test data only.
- `tests/harness/twin_frozen.py` - FROZEN READINGS: captures what the reading stage hands the layout stage at four seams (`perception.read_document`, `perception.ocr_words` incl. scan_lines' edges, `picture_text.read`, `two_readers.reconcile_perception` incl. the pages it corrects; a page it re-lined is re-lined LIVE on replay). Everything after reading runs live (ocr_pages' line builder, letter spacing, tall fields, scan_noise, ruled rows, both layout engines). A seam asked for something not captured is a MISS, never a silently skipped page.
- `tests/fixtures/twins/*.pkl.gz` - 47 frozen readings (26 scans + 21 digital/cut), 1.0 MB in total.
- `tools/t22_scan_parity.py` - new `freeze [--force]` (re-freezes only when the READING stage changes; self-check: each member's replayed Organized workbook must equal the live one) and `frozen [--md --json]` (the twin table from frozen readings, no OCR, no PDF). `frozen_counts()` is shared by the test and the checker.
- `tools/fidelity_check.py --set twins [--examples N]` - checker invariant **I29 TWIN**: per pair and download, structure differences by class (moved, other column, split, joined, type/format, extra, missing) as breaches, reading differences listed with both readings (not breaches). First output: `docs/t22_check/i29_step1.md`.
- `tests/test_twin_parity.py` - per pair (26 parametrized), fails when a pair's structure count rises above `tests/fixtures/twins/ratchet.json`; `test_ratchet_is_current` fails when a count went DOWN without lowering the ratchet (`python -m tests.test_twin_parity --write`); synthetic test that a missing OCR reading is a loud miss.
- `tests/test_layout_ocr_lint.py` + `tests/fixtures/layout_ocr_ratchet.json` - no NEW `origin == "ocr"` / `page.get("ocr")` / `page["ocr"]` / `style_unknown` in a layout function. AST-based, per function. Allowed: reading modules (ocr_source, ocr_rapid, scan_noise, two_readers, third_reader, scan_lines, scan_worker, ink_weight, picture_text), perception's OCR functions, review marking (`_second_reading`, `mark_review_cells`, `scan_rules`), slot path (extractor, slot_extractor), the checker (fidelity_invariants), timings. **Ratchet today: 34 sites** in 30 functions (as_printed 9, structure_engine 8, perception 7, structure_geometry 3, title_lines 2, overset 2, box_starts/boxed_form/page_model 1 each). Synthetic test: a new branch in a layout module is caught, the same text in scan_noise is not.
- `docs/SCAN-PARITY-RULE.md` (the §6c rule text + how it is enforced) and the same rule in `CLAUDE.md` Common Gotchas (first bullet).

Gates:
1. Unit tests: `tests/test_twin_parity.py tests/test_layout_ocr_lint.py` 32 passed (2 min 9 s; the frozen build of 47 members x 2 downloads is most of it).
2. Digital unchanged: no file the engine imports changed (backend/ untouched), so Organized / As Printed / template download / Download Excel are unchanged by construction; no rebuild needed.
3. Parity ratchet - baseline set, and the frozen replay reproduces the audit's numbers exactly:

| output | pairs | same columns | same rows | same merges | pairs with 0 structure | reading | structure | moved (other col) |
|---|---|---|---|---|---|---|---|---|
| Organized | 26 | 14 | 7 | 24 | 3 | 231 | 2,515 | 1,920 (388) |
| As Printed | 26 | 14 | 7 | 7 | 1 | 271 | 2,539 | 1,795 (972) |

   Replay fidelity: all 47 members "replay identical" (live build vs replay, cell for cell; local_docs/t22_parity/freeze2.log). Live OCR = the audit's build on scan_ccsu_invoice and photo_carson_bank_6pg (Tesseract is deterministic here).
4. Checker: no engine change, so no new breach possible; I29 baseline organized 2,515 / as_printed 2,539.

Found on the way (fixed in the harness, not the engine): `two_readers.reconcile_perception` MUTATES the pages (corrected words, marks taken off, re-lining). The first freeze captured only its returned doubts, and carson photo replayed 182 / 995 cells off. The capture now keeps each page's post-reconcile state; all 47 identical after.

Notes / PROMPT FAULT: none. Caveat: the test was not run with `DOCAGENT_REPLAY_ENV=skip` (the shell refused to set the variable); it uses no replay cache, Poppler or Tesseract and carries no `replay` marker, so CI's skip policy does not touch it. CI cost: about 2 minutes on one shard.
Not done here (by the prompt's design): the nightly re-reading job of §6a (slow, reads the scans again); the template download and Download Excel in I29 (NEEDS OWNER, audit step 8).

NEXT RUN: step 2, IS-* footer (`label:` + value footer line kept by the text-only-page rule after the Phase 3 split), DEV only, no held-out.

EYEBALL:
- `docs/twins.json`: 26 pairs; e.g. `scan_carson_bank_6pg.pdf` paired with `carson_bank_6pg.pdf`, `fiserv_merchant_5pg.scan.pdf` with the cut first page `fiserv_merchant_5pg.first1.pdf`.
- `docs/t22_check/i29_step1.md`, first line: `I29 | organized 2515 | as_printed 2539`; the photo_carson Organized line lists `'$14,365.21'` (digital) vs `'$14,355.21'` (scan) as a READING difference, not structure.
- `docs/t22_check/i29_step1.md`: `mammoth_2pg.scan` shows `I29 0` in both Organized and As Printed (a clean scan already matches its digital twin).
- Run `backend\.venv\Scripts\python.exe -m pytest tests/test_twin_parity.py -q`: 29 passed. Add `if w.get("origin") == "ocr": pass` to any function in `backend/engine/structure_engine.py` and `tests/test_layout_ocr_lint.py` fails naming that function.
- `CLAUDE.md`, Common Gotchas, first bullet: "Scans and digital documents share ONE layout stage."
