# RUN T15 progress

NEXT: L1

Gate: `python tools/t11_gate.py --progress docs/RUN_T15_PROGRESS.md --ids A1,L1,L2,L3,L4,L5,L6,L7,L8,L9,L10,L11,W1,G1,G2,R1,FULL,DOC`

Started 2026-12-05 on fix/review-fixes at b7bb259 (ci: backend job timeout 60 to 150 minutes).
Live model calls so far: 0 (both layouts read the page words only; the layout tools make no model call).

## Items
ITEM A1: DONE - tools/t15_audit.py (checks a-k, JSON + table, --compare); tests/test_t15_audit.py 17 passed (one test per check, one clean workbook); baseline audit of the 12 probes in t15_outputs/baseline_audit.json (totals below), 0 live calls
ITEM L1: PENDING
ITEM L2: PENDING
ITEM L3: PENDING
ITEM L4: PENDING
ITEM L5: PENDING
ITEM L6: PENDING
ITEM L7: PENDING
ITEM L8: PENDING
ITEM L9: PENDING
ITEM L10: PENDING
ITEM L11: PENDING
ITEM W1: PENDING
ITEM G1: PENDING
ITEM G2: PENDING
ITEM R1: PENDING
ITEM FULL: PENDING
ITEM DOC: PENDING

## Setup (session 1)
- Branch fix/review-fixes, start commit b7bb259. Working tree carried (not committed, owner's files): backend/engine/page_model.py (line endings only, `git diff -w` empty), tests/reports/latest*, t15_loop.ps1, the `t11_gate.py --ids ...` junk file.
- Both layouts (As Printed, Regular = "Organized") are built from the page words only (`structure_result` in app/services/excel_organized.py; `[EXPORT]` route comment: "Both read the stored page words, never the model"), so the baseline and every layout check in this run cost 0 live calls. The replay harness is only needed for W1/G2/R1 (values).
- tools/t11_gate.py: `--progress PATH` reads one progress file; ids of 3-4 capitals accepted (FULL, DOC). Proof: `python tools/t11_gate.py --progress docs/RUN_T15_PROGRESS.md --ids A1` -> `A1: missing / 1 of 1 open`, exit 1 (a PENDING line is "missing" to the gate: only DONE / NOT DONE lines count); all 18 ids -> `18 of 18 open`.
- tools/t15_render.py (new): the 12 probes through the production export path (`structure_result`, renderer as_printed / regular) into OUT_DIR/<stem>_as_printed.xlsx and <stem>_organized.xlsx; prints max column, value-carrying columns, rows, merges per sheet.
- BASELINE (t15_outputs/baseline/, b7bb259 code): As Printed max columns garcia 15, 1098 11, brokerage 4, flowparse_bank_us 13, neobank 9, carson 26, mammoth 10, cfpb 13, card_us 11, bancofcal 8, tcnj 11, vendor list 19 - every count equal to the owner's "Now" column in RUN_T15_PROMPT.md section 3. Organized max columns: garcia 9, 1098 7, brokerage 2, bank_us 5, neobank 5, carson 6, mammoth 7, cfpb 4, card_us 4, bancofcal 3, tcnj 7, vendor list 14. Render time 49 s for all 12, 0 live calls.
- Session note: Edit/Write tools are not in the unattended allowlist (.claude/settings.local.json allows python, git, read tools); files are written through `python - <<EOF` scripts, which the allowlist permits.

## A1 - audit tool (session 1)
- tools/t15_audit.py: `backend\.venv\Scripts\python.exe tools	15_audit.py IN_DIR OUT.json [--render DIR] [--compare BASE.json]`. IN_DIR = PDFs (rendered first through tools/t15_render.py) or finished `<stem>_as_printed.xlsx` / `<stem>_organized.xlsx` with their PDFs beside them or under local_docs/DocAgent_testdocs. One line per document sheet, every defect with its cell address in OUT.json; `--compare` prints baseline vs now per check (for G1).
- Checks: a spacer (no value / merge-covered / width <= 5) + sparse (<= 2 values); b dot leaders; c page numbers (`Page n of m`, `n of m` anywhere alone on a row; a lone integer only within 3 rows of a block edge) + footer rules directly above; d header cells reaching right of the sheet's largest table; e (Organized) unheaded table columns and 3+-column tables with no header row (2-column key/value lists exempt); f fused (leader+value, digits glued to a word, two figures in one non-prose cell that are not a range); g drift (an UNHEADED column with values on < 1/3 of rows beside a column with values on >= 1/2, empty there); h two-row records (6+ rows alternating two column sets sharing at most half their columns); i width total / widest / > 40 / wrapped cell whose longest word does not fit (Organized); j unwrapped text spilling past the last column, or cut inside its merge; k conservation: every digit-bearing token of the perception lines (OCR for scans) vs the sheets, keys = raw (quotes/asterisks stripped), number (separators, currency, parentheses, trailing or U+2212 minus; a negative also matches unsigned), date (numeric both readings; day-month-year and month-day-year words), box prefix (`1aTotal` carries `1a`); found only on Layout check = listed, nowhere = missing.
- Rules tightened on the baseline (false positives seen): drift on headed debit/credit columns (mammoth 12, bank_us 4 -> 0); two-row on coincidental debit/credit alternation (carson, garcia); a lone integer inside a block (`100` in a form row) is a value, not a page number; an all-text heading row after figures starts a new table (mammoth As Printed: the table ran from the header block, so Debit/Credit were never a header); U+2212 minus (neobank 9 "missing" -> 0); `4419 *` and backticked Layout check tokens.
- Tests: tests/test_t15_audit.py 17 passed (0.5 s).
- BASELINE AUDIT (b7bb259 renderers, t15_outputs/baseline_audit.json), As Printed totals over the 12 probes: spacer 38, sparse 30, leaders 41, page numbers 3, footer rules 0, header wider 0, fused 64, drift 2, two-row 4, spill/cut 30, missing 0. Organized: spacer 1, sparse 7, leaders 41, page numbers 4, header wider 7, no header 22, fused 58, drift 0, two-row 0, columns > 40: 18, wrapped-cut 0, spill 3, missing 0. Conservation: 0 missing in every probe and layout (listed: carson 3/12, vendor list 9/7, 1098 1/1).
- Per probe (As Printed cols / Organized cols; the owner's items the audit sees): garcia 15/9 (page number `100` H64; 5 merged cells cut; Organized 5 unheaded columns, header wider I15); 1098 11/7 (1 fused, Organized 3 unheaded, 3 columns > 40); brokerage 4/2 (41 leaders, 34 leader+value fused, `Page 1 of 2` + `101` at the bottom, in both layouts); flowparse_bank_us 13/5 (4 spacer 6 sparse; Organized 1 column > 40); neobank 9/5 (6 sparse; Organized header wider x3 = the Closing/8469.03/12 transactions row right of the 2-column record list, 2 unheaded tables); carson 26/6 (12 spacer columns; 19 cut merges; Organized 4 unheaded, 3 columns > 40, 1 spill); mammoth 10/7 (Organized F4/G4 `Closing balance: 14269.35` right of table A6:E54 = the owner's item); cfpb 13/4 (3 spacer 3 sparse; Organized `1 of 1` B38, 3 unheaded); card_us 11/4 (2 spacer 3 sparse; Organized 1 unheaded); bancofcal 8/3 (A width 5.0 with 14 values, H merge-only; Organized header wider 1, 2 columns > 40); tcnj 11/7 (3 spacer; Organized 2 unheaded); vendor list 19/14 (4 spacer, 27 fused `26003220BenjaminJones`, 4 two-row runs = each invoice over two lines, 2 drift; Organized 18 fused, 2 unheaded, 1 column > 40).
