# RUN T20 report - layout first, then correctness

Branch `t20/fidelity`, local commits only. Nothing pushed, merged or deployed. Gemini spend USD 0.00 (no live call in any phase; every golden rebuild was a replay).

## In one paragraph
The engine now builds Organized and As Printed by rules stated about ANY page (edges, vertical overlap, font flags, arithmetic), and every job checks what it built. Numbers never sit in merged cells any more (2,145 -> 0 on 153 DEV documents), alignment, indents, widths and wrap follow one rule per column (I12/I13/I16 -> 0), fonts follow the page's size (I6 2,792 -> 0), scan noise is fixed or left empty and explained, "not checked" is gone, and every printed amount that is not in a cell is named on the Layout check. What is NOT fixed: rows and order on pages with side-by-side panels (I5 is above its Phase 0 value), a few forms still use more columns than the page needs, and several correctness items that need an owner decision (yearless dates, derived headings). Phases 1, 2, 3, 5, 6, 9 and 10 failed their zero-breach gates; the numbers below say by how much.

## Phase status
| phase | status | gate |
|---|---|---|
| 0 pre-flight, golden, checker, split | DONE | met |
| 1 columns and merges | FAILED (3 attempts) | I11 = 0 met; I4/I17/I18 not 0 |
| 2 rows and order | FAILED (3 attempts) | I5 not 0, above its Phase 0 value |
| 3 alignment, indent, wrap, widths | FAILED (2 attempts; closed with no owner decision on NEEDS OWNER 7) | I12/I13/I16 = 0; I14 4/18 -> 0/3 (the 3: one document, adp_w2_interactive, NEEDS OWNER 7) |
| 4 how it looks | DONE (attempt 3) | I6 0/0 on DEV (was 2,792/2,972; attempt 1 137/115, most of it the checker's word matching, refined and stated; the last 1 was a cell joining lines from three places, fixed by the tail rule) |
| 5 types and shown text | FAILED (3 attempts; closed with no owner decision on NEEDS OWNER 1-2) | I2 42/61 -> 11/11 (every one left is a scan/photo reading, P6 rule 5); a `$-` figure was stored POSITIVE, fixed; I3 Org 18 and I15 wait on NEEDS OWNER; "not checked" = 0 |
| 6 nothing dropped or invented | FAILED (3 attempts) | I1/I9 = 0; I10 6/5 -> 1/1 (letter-spaced words, attempt 2); scan noise (attempt 3): I7 on the 33 scans/photos 14 -> 0, I2 11/11 -> 10/10; I7 67/190 (digital fill-in lines `____`, " \| " joins F17), I19 157/120 and I3 Org 18 (NEEDS OWNER 2) not 0 |
| 7 flags | DONE | I8 = 0 |
| 8 template leftovers | DONE | import check 41 -> 46 pass |
| 9 layout verification | FAILED | layout invariants not all 0 |
| 10 correctness verification | FAILED | correctness invariants not all 0 |
| 11 self-check, hold-out, suite, report | DONE | self-check built and tested; held out within DEV limits (no "before": NEEDS OWNER); suite failures fixed |

"PARTIAL, closed": the phase was stopped by its time box; what is left is listed under "Not fixed" and was measured again in Phases 9 and 10. No further attempt was made after those verification phases.

## Per class: cause found, general rule
- **Columns (F1, F9, F11, F24).** Cause: a right-aligned figure carried only its right edge, a table cell covered every column its text touched and the writer merged the span; every distinct left edge with 2 cells became a column. Rule: a figure sits in the column of its typed edge, never merged; a column without 2 supporting rows folds into a neighbour no row shares (`engine/column_fold.py`, one function for both downloads).
- **Amount levels (F10).** Cause: T16 moved item amounts and totals into one column, partly by a label-word list. Rule: right edges cluster into 1-3 amount levels per block, one column each.
- **Rows (F2) and order (F7).** Cause: rows cut by baseline distance; a record's second-line field put after every column. Rule: one printed line = vertical overlap (`engine/printed_rows.py`); a second-line field goes after the nearest main-line column to its left. Totals found by arithmetic, not words.
- **Alignment, indent, wrap, widths (F3, F4, F5, F12, F18, F19).** Rule per column per block (`excel_align.normalise`): numbers right, text left, table dates left, shallowest label indent 0, centre only over a span (As Printed: centre-across-selection, no merge); one-line text widens its column (cap 100) instead of wrapping; every used column of every sheet gets a width, Download Excel without template included.
- **Look (G2).** Cause: body text mapped to 11 pt whatever the page printed. Rule: the page's printed size per cell (within 25%), bold by most words, page colour; a markup-coloured stroke is not a border.
- **Types (F8, F13, F21).** Ticked box = `✓`, empty box = empty cell; Organized uses As Printed's `printed_format` (separators, unpadded dates, typographic minus as printed); identifiers stay text with Excel's marker suppressed; a lone dash stays a dash.
- **Completeness (F15, F20, F22, F25).** Rule: at the end of every layout download and of Download Excel without template, the page words the job read are compared with the workbook (`fidelity_invariants.completeness`); unread pages and every printed amount in no cell are named on the Layout check and counted on the Legend.
- **Scan noise (F23, Phase 6 rule 5).** Cause: OCR noise was written as read (`≈` for `=`, `períod`, `$/G`). Rule: on OCR words only, a one-character `=`-like sign is `=` and an accent the document's own spelling lacks is dropped (`engine/scan_noise.py`); a cell whose text is not word- or number-shaped, or a figure whose two figure-shaped readings differ by more than one digit, is left empty, amber, both readings in the note. Digital pages are returned verbatim (tested on the ratchet PDFs).
- **Flags (F14).** Cause: an arithmetic check paired totals of two different columns and marked both. Rule (`adds_up`): a figure that equals the sum of the figures above it in its column is not marked by an arithmetic reason; the Layout check says why.
- **Template import (H).** Instruction lines ("label: answers") never head a table; a DocAgent download is read as a filled file.
- **Self-check (Phase 11).** Every Organized / As Printed download and Download Excel without template runs I1, I2, I3, I9, I11, I15, I19 on what it built (`fidelity_invariants.self_check`, the same per-cell rule as the checker) and says what it finds in plain words on the Legend and the Layout check. Download Excel runs I11 only (its labels and values are the model's). No model, no value changed, template download untouched. Tested with a deliberately broken workbook (`tests/test_t20_p11_selfcheck.py`).

## Before and after per invariant (DEV, 153 documents; As Printed / Organized)
| inv | Phase 0 | now |
|---|---|---|
| I1 coverage | 0 / 0 | 0 / 0 |
| I2 display = print | 158 / 392 | 10 / 10 (P5 attempt 2, checker refined, stated; P6 attempt 3) |
| I3 invented words | 129 / 117 | 0 / 18 |
| I4 column budget | 220 / 91 | 32 / 27 |
| I5 same line, same row | 655 / 612 | 830 / 648 (checker made stricter in P2; above Phase 0) |
| I6 style | 2,792 / 2,972 | 0 / 0 (P4 attempts 2-3) |
| I7 junk | 74 / 197 | 67 / 190 (every scan cell clean; the rest digital: fill-in lines, " \| " joins) |
| I8 flag sanity | 28 / 24 | 0 / 0 |
| I9 silent page | 0 / 0 | 0 / 0 |
| I10 furniture | 6 / 5 | 1 / 1 |
| I11 merged numbers | 2,145 / 0 | 0 / 0 |
| I12 alignment | 2,605 / 1,527 | 0 / 0 |
| I13 indent base | 119 / 17 | 0 / 0 |
| I14 one line | 502 / 220 | 0 / 3 |
| I15 types | 750 / 712 | 154 / 148 |
| I16 widths | 1,610 / 1,619 | 0 / 0 |
| I17 cross-download (pairs) | 4,993 | 4,964 |
| I18 column ceiling | 126 / 97 | 120 / 70 |
| I19 printed value present | 258 / 181 | 157 / 120 |

Columns: As Printed 1,326 -> 1,190, Organized 1,116 -> 973. 8 As Printed documents use MORE columns than at Phase 0 (cfpb_poster 10 -> 16, a check-stub scan 10 -> 16, one balance sheet 4 -> 6, five +1): items now on one row need their own columns.

## HELD OUT
61 documents (hashes recorded in Phase 0; all 61 found on disk; opened once, now). Built on the final code (`tools\t20_dev_build.py --list docs\t20_check\heldout_list.json`, 122 workbooks, 0 not laid out) and checked with the same checker (`docs/t20_check/p11_held.md`). The "before" numbers on the baseline code are NOT measured: copying the old code into a folder was refused by permissions (NEEDS OWNER 3).

| inv | held out AP / Org (61 docs) | per doc held / DEV (AP) | under DEV limit |
|---|---|---|---|
| I1, I3, I6, I8, I9, I11, I12, I13, I16 | 0 / 0 | 0 | yes |
| I2 | 6 / 5 | 0.10 / 0.27 | yes |
| I4 | 18 / 6 | 0.30 / 0.21 | yes |
| I5 | 119 / 133 | 1.95 / 5.42 | yes |
| I7 | 4 / 19 | 0.07 / 0.48 | yes |
| I10 | 5 / 4 | 0.08 / 0.04 | yes |
| I14 | 0 / 9 | 0 / 0.03 | yes |
| I15 | 15 / 15 | 0.25 / 1.01 | yes |
| I17 (pairs) | 2,151 | 35.3 / 32.4 | yes |
| I18 | 26 / 14 | 0.43 / 0.78 | yes |
| I19 | 44 / 32 | 0.72 / 1.03 | yes |

Every total is within the DEV limits. No invariant shows a class the DEV set did not show. Per document, I4 As Printed (0.30 vs 0.21), I10 (0.08 vs 0.04) and I17 (35 vs 32) run a little higher than on DEV. These are the same classes as "Not fixed" 2, 4 and 7 (forms with too many columns, letter-spaced or logo words, word multisets), not new gaps. Nothing was changed because of the held-out set.

## Verification examples (owner downloads -> current build; same checker)
| ex | property | before -> now |
|---|---|---|
| 253 AP | margin column | 6 -> 4 columns, I4 1 -> 0 (fixed) |
| 256 AP | columns, merged numbers | 9 -> 5 columns, merged figures 9 -> 0 |
| 256 Org | amount levels | two levels (I17 1 -> 0) (fixed) |
| 256 | "Total equity" amount | NOT fixed: printed 14 pt below its label, no overlap |
| 254 | row split, alignment, wrap | "Statement period" on title row; I12 37/36 -> 0; I14 2 -> 0 |
| 255 AP | indent base, merged numbers | I13 12 -> 0; merged 19 -> 0 |
| 255 Org | flag on a correct total | I8 2 -> 0 (fixed) |
| 257 Org | column order | CHECK DATE after INVOICE; I5 62 -> 0 |
| 270 | joined facts " | " | 10 -> 10 NOT fixed (F17) |
| 272/274 scans | columns, merged numbers | merged 82/174 -> 0; 274 17 -> 12 columns |
| 272/274 | letter-spaced bank name | fixed (P6 attempt 2): one word per printed word, I10 5/4 -> 0 on the DEV scan |
| 272/274 | `Deposit ≈ 131`, `períod`, junk | fixed (P6 attempt 3): `Deposit = 131`, `Statement period`; I7 6/6 -> 0 on the DEV scan |
| 272/274 | badge words FDIC, MEMBER, EST. 1886 | NOT fixed |
| 258 | ISU paycheck missing amounts | silent 1 -> 0 (listed on Layout check; still not read) |
| 238/247/248/252/261/272 results | silent amounts | 2/4/0/0/0/31 -> 0/0/0/0/0/3 (272's 3 on pages named unread) |
| 269 results | headings with no rows | 2 -> 2 NOT fixed (model's table; Download Excel cells unchanged) |
| 242/238 | "not checked" | 45/29/5/5 -> 0 (fixed) |
| 269/270 | text dates | 13/14 -> 0/1 |
| 255/247 | lone dash | kept as dash text 16/23 (owner decision: a dash is a dash) |
| 271/272 results | unread pages named | I1 2 -> 0 (fixed) |

## Not fixed, and why
1. **Rows on side-by-side panels (I5).** Needs panel detection before the shared column grid (Phase 2 rule 4). Three attempts did not get there.
2. **Too many columns on some forms (I4 32/27, I18 120/70).** Label/value pairs and "ABA ... | Member FDIC" pieces get columns of their own instead of the page's existing columns.
3. **Joined facts with " | " in Organized (F17, 128 cells).** A split was built and reverted: the pieces became new columns (I18 72 -> 101).
4. **Badge / repeated furniture words (F23), per-region OCR of picture regions (F20 258), drawn fill-in lines (`VIN ______`, I7 on digital forms).** Not built. Letter-spaced words are fixed in Phase 6 attempt 2 (`engine/letter_spacing.py`) and scan noise in attempt 3 (`engine/scan_noise.py` + the empty-and-amber rule in `mark_review_cells`); the badge words ("FDIC", "MEMBER", "EST. 1886") are still written. A blanked scan cell keeps its position empty, so the checker's I4 "columns share no row" can count its column once more (photo_carson AP 1 -> 2).
5. **"Total equity" amount a row below (F2 on 256).** The amount is printed 14 pt under its label; no overlap rule covers it.
6. ~~Mixed font sizes inside one cell (I6)~~ - fixed in Phase 4 attempts 2-3 (I6 0/0).
7. **I17 cross-download word/number multisets (4,964).**

## Checker limits
`docs/t20_check/limits_dev.json` = the Phase 0 DEV numbers, never loosened. Only I5 is above its limit (from Phase 2's stricter checker and rules). Ratchet `tests/test_fidelity_invariants.py`: green, tightened after each phase.

## Tests
- **Full backend suite, run once (Phase 11, after the self-check code):** 7,375 passed, **24 failed**, 64 skipped, 22 xfailed (60 minutes; `docs/t20_check/p11_fullsuite.txt`). T19's 4 known failures are gone. These 24 came from Phases 1-5, which ran only focused tests:
  - 19 × `test_t9_page_fidelity_sample` "text_cut": every one was a font the PAGE prints at 7.5 pt. T9's measure counted any font under 8 pt as cut, and Phase 4 writes the printed size. The measure now follows Phase 4 (only under 6 pt counts). No text was cut by a neighbour. **Fixed (measure).**
  - 1 × engine generality: two docstrings used the word "fidelity", which is also a company name in the test-document word list. Reworded. **Fixed.**
  - 1 × `test_t1_structure` trailing minus: it expected `#,##0.00;#,##0.00-` for a printed `26.08-`. Phase 5 shows it as printed (`0.00;0.00-`). Test updated to the Phase 5 rule. **Fixed (test).**
  - 3 failing after the first fix round, **fixed in the Phase 11 resume:**
    - `test_t15_l2_indent` × 2, an engine fault in As Printed. (a) In a column made by the fold, any label holding a digit ("Item 0", "Line 12a") lost its indent, because "figure-bearing" meant "has any digit". Now a text counts as a value only when it STARTS with a digit, sign, bracket or currency sign, or has a date shape. (b) A column that the grid never split at its indent steps got no indent at all. Now its single-line labels count from the shallowest label of their block. A step must be at least one whole character, and at least two labels must share it.
    - `test_t9_page_fidelity_sample[closing-disclosure H25B]` column_split 88 -> 93 was a MEASURE written when figures were merged. Phase 1 forbids merging a figure (I11 = 0), so a figure sits in ONE column. The measure now accepts a figure that stands inside its heading's span, or that lines up with either of two headings it is printed across. Under the refined measure the T19 code and today's code both score 31. The stored baseline (88) was not changed.
  - Re-run of the failing files plus the layout files they touch: 497 passed, 3 xfailed (the known t13 panel xfails). DEV subset of 27 documents (statements and their scans/photos) rebuilt: every invariant is equal to Phase 10. 8 cells changed indent: a label level now keeps its step, plus 2 one-character indents on the tcnj scan from OCR edge jitter in a folded column (the same rounding the fold-indent already used for labels without digits). This change touched only As Printed engine code, so the full suite was not run a second time.
- New: `tests/test_t20_p11_selfcheck.py` 7 passed. Ratchet `tests/test_fidelity_invariants.py` green. `tools/no_probe_names.py` clean.
- Golden (VP0/VR0/VR3/VS1-0 rebuilt in replay, 0 live calls, `docs/t20_check/p11_gold_diff.txt`): template download 0 differences, Download Excel 0 differences. Organized / As Printed: VS1-0 gains a self-check line ("1 number or date is stored as text") on the Layout check and the Legend. Every other Organized / As Printed difference against the Phase 0 golden is by class and phase in the phase entries of `docs/T20_PROGRESS.md` (Rule B).

## NEEDS OWNER
1. **Yearless dates** (`03/16`, ~93 DEV cells): keep as text (today) or invent a year? Inventing writes a hidden wrong value; we kept text, and the self-check now says so on the Legend.
2. **Derived headings in Organized** (T15 L9/L10, e.g. "Description", "Amount" over a table the page prints without them; I3 Org 18): keep this feature or leave such headings empty?
3. **Held-out "before" numbers**: copying the baseline code into a folder (git archive / worktree, inside or outside the repo) was refused by permissions. To get them: `git worktree add ..\t20_base 4488973`, copy `tools\t20_dev_build.py` there, then `backend\.venv\Scripts\python.exe ..\t20_base\tools\t20_dev_build.py --list docs\t20_check\heldout_list_abs.json --out docs\t20_check\held_base` and `backend\.venv\Scripts\python.exe tools\fidelity_check.py --set dev --index-dir docs\t20_check\held_base`.
4. Browser tests are not part of this run (no frontend change).
5. **Every phase is now DONE or FAILED** (Phase 6 closed FAILED on its third attempt; Phases 3 and 5 closed FAILED with no owner decision on NEEDS OWNER 7 and 1-2). `docs/T20_ALL_DONE.txt` is created. **Scan noise, your call:** a scanned FIGURE whose two readings differ by more than one digit is now left EMPTY, amber, with both readings in its note (Phase 6 rule 5 as written). On the 33 DEV scans/photos that empties 46 cells over both downloads of 8 documents, about 23 per download (e.g. photo statement `$14.305.21` vs `$04.306.21`, a receipt `6666` vs `9995`); some first readings were probably right. If you prefer the value kept and marked (as before), it is one condition in `excel_organized._untrusted`.
7. **Long one-line prose in the last column** (Phase 3, I14 Organized 3, adp_w2_interactive): a 13-pt line needing 150 column units in a 2-column sheet. Phase 3 rule 3 says "let it overflow when the right neighbour is empty"; T15 L6 says text never runs past the table's last column; the 100 cap forbids widening. Today it wraps (T15 L6 kept). Choose: overflow past the table edge for a one-line text, or keep the wrap.
6. Owner findings file: `docs/T17_OWNER_FINDINGS.md` has no `T20:` line. Every F-item of `T20_FINDINGS.md` is in the verification table or under "Not fixed" above.

## Check any new document
```
backend\.venv\Scripts\python.exe tools\fidelity_check.py "C:\path\statement.pdf" "C:\path\job_1_organized.xlsx"
```
`tools\coverage_check.py SOURCE WORKBOOK` counts every printed amount as in a cell, listed, or missing.

## Test by eye on staging (after the deploy)
- One bank statement, one payslip, one W-2: Organized and As Printed against the PDF (columns, alignment, no merged numbers).
- One scan (phone photo of a cheque or statement): columns near the digital copy's; junk words.
- One document with a picture page: the Legend names the unread page.
- One fillable form: ticked boxes show `✓`, empty boxes are empty.
- A scan and a digital file in one job; a 6-page file with pages ticked.
- The three downloads of one bank statement; the template download must look exactly as before.
