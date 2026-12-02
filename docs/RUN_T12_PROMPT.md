# RUN T12 – As Printed (all of it)

Branch fix/review-fixes in E:\docagent-integration. Fresh session. This run has a SMALL fixed item list because one session holds about 12 items: T10 and T11 both ran out of working memory with items open. This run does ONLY As Printed.

## Step 0
1. Key check without printing: `if ($env:GEMINI_API_KEY) { "key present" } else { "key MISSING" }` (MISSING = stop with one line). Check local_docs is not empty (empty = stop with one line: restore from E:\docagent-univer\local_docs).
2. Read docs/RUN_T11_PROMPT.md (rules and context), docs/RUN_T11_PROGRESS.md (what is done and the evidence) and `python tools/t11_gate.py`. Save this prompt as docs/RUN_T12_PROMPT.md, commit. Extend tools/t11_gate.py with `--ids A1,A2,...` (check only those ids) if it has no such option; progress goes into docs/RUN_T12_PROGRESS.md with the same `ITEM <id>: DONE - <evidence>` / `NOT DONE - <reason>` lines and the gate also reads it.

## Rules (all T11 rules stay, plus)
- No push, merge, PR, deploy. Never read .env, never print a key. No worktree, junction, symlink, `--force` remove, recursive delete, `git checkout --` or `git restore` on files you did not change. For before/after comparison copy output files to a new folder outside the repo.
- Named documents are probes: fix the class, never a file or a label. Check on the 140 snapshot, 74 test documents, ~25 scan pages; 3 synthetic pages per new rule. No document or check item worse than now. Values identical (script). No key edits.
- Render and LOOK (LibreOffice to PDF to PNG beside the source page, Read tool) at all 12 probes in both layouts after the last change of each package.
- Context discipline: no full backend suite until the last item; between items run only the changed folders and the layout/fidelity/position checks. Do not open or print big files whole. After a compaction re-read this prompt and the progress file and continue with the first item not DONE. Do not ask the user anything. Do not stop while the listed items are open.
- Simple words, failures as failures.

## Items
1. W-2 (known bad): 35 columns, labels scattered, page shrunk: grid from the form's boxes (each drawn box one merged cell, label part and value part), compact, readable, no slivers, title as one cell; copies laid out the same.
2. bank_us: rounded card outlines and the very light banding drawn; statement-period dates stay together (one cell or adjacent cells, right-aligned under the label as printed).
3. neobank: Opening/Closing labels next to their values; "Sort code" does not wrap (cell wide enough).
4. carson p1: Statement Date and Account Number values next to their labels, as on the page.
5. garcia 1099: "City / or …" wrapped label as one cell; UNM "Document / Type" heading: one wrapped cell, not two rows.
6. 1098: field text size as on the page (not enlarged); the instruction column is a side column of sentences = paragraph text, off by default in As Printed as in Regular.
7. vendor list: monospace page fonts map to a monospace font (Courier New or Consolas), not Arial; subtotal "4,880.00" never cut (width from the formatted text); PAID AMOUNT never touches DUE DATE (minimum gap); logo or title graphic text kept as header (Unverified) where it has no text layer.
8. Fidelity issues across the 140: 628 left (column split 543, pair align 48, pair relation 37, up from 32). Drive column split, pair align and pair relation to 0 on the 12 probes and reduce them on the 140 by fixing the general causes (list the top causes by count first, fix by count). No document worse; no check item worse.

Item ids: 6.1 = A1, 6.2 = A2, 6.3 = A3, 6.4 = A4, 6.5 = A5, 6.6 = A6, 6.7 = A7, 6.8 = A8. In addition the 10 T9-worse fidelity items = F3, and the W-2 Regular and As Printed sheets both rendered and compared with the page = F4.

A1–A8 are the numbered items above (6.1–6.8 = A1–A8). Also in this run (A9 and A10 are new from the owner):
- A9 (owner request): **borders as printed.** Every line, rule, box and outline the page draws becomes a cell border at the same place; no border where nothing is drawn, and never as decoration.
  - A table's own grid is drawn where the page draws one. A table with only horizontal rules gets only horizontal borders. Header underlines, double rules and thick/thin rules keep their weight (thin, medium, thick from the drawn width) and colour.
  - **Label and value boxes:** a block such as "Withdrawals" over its value, or "Pending balance" over its value (2 rows by 1 column), is one bordered box with its outer border, placed where the page has it, with the gap to its neighbours kept (spacer column or row). Rounded outlines become plain boxes. Several boxes in a row stay separate boxes with a spacer between them.
  - Check by script on all 140: per page, the drawn rectangles and line segments against the borders in the sheet (found, missing, extra, position within one cell). Missing = 0 and extra = 0 on the 12 probes; report the counts before/after on the 140. Render beside the page and look. At least 3 synthetic pages (a card row, a ruled table, a grid table).
- A10 (owner request): Regular option REGULAR_TABLE_BORDERS (default off). When on, each detected table and each label/value box gets a thin border; header row slightly stronger. Layout and values unchanged with the option off (value identity). Test with it on and off.
- F3: the 10 fidelity items T9 made worse in 7 documents (closing-disclosure pair, PO-2024-0041 totals, SampleBill, long_digital/fiserv "Total during period" and Gross Sales, isu) and H24B pair_relation 0 to 1 from T11: all back to as good as before or better.
- F4b: W-2 As Printed: no cut text ("2026" cut to "202" today: width from the formatted text), crowded labels fixed, copies laid out the same.
- F6: saltlake page 1 (poor in both layouts today): find the general cause by looking at the page and the render, fix by class.
- L1: the single ### on photo_carson page 2: find the cause, fix by class, or show it is a scanned page's own text.

## Finish
Run python tools/t11_gate.py --ids A1,A2,A3,A4,A5,A6,A7,A8,A9,A10,F3,F4b,F6,L1. Fidelity numbers before/after for the 12 probes and the 140 (column split, pair align, pair relation must go to 0 on the probes). Layout snapshot, position check dev/heldout, LibreOffice conversion of all 140 in both layouts (0 ### and 0 open errors), then the final render review of all 12 probes in both layouts, one line each. Then final report in one message: gate output, per item DONE/NOT DONE with evidence, fidelity before/after, what still differs per probe, failures, what the owner checks first. Stop. Do not push or deploy.
