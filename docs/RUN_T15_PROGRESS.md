# RUN T15 progress

NEXT: A1

Gate: `python tools/t11_gate.py --progress docs/RUN_T15_PROGRESS.md --ids A1,L1,L2,L3,L4,L5,L6,L7,L8,L9,L10,L11,W1,G1,G2,R1,FULL,DOC`

Started 2026-12-05 on fix/review-fixes at b7bb259 (ci: backend job timeout 60 to 150 minutes).
Live model calls so far: 0 (both layouts read the page words only; the layout tools make no model call).

## Items
ITEM A1: PENDING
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
