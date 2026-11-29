# RUN T6 progress

Prompt: docs/RUN_T6_PROMPT.md (beb9f2d). Branch fix/review-fixes. No push, no
merge, no deploy, no model calls, no .env read.

## Evidence used
- The owner's staging exports (model plans): `~/Downloads/t5_test/job_177..183_organized.xlsx`
  (177 vendor list, 178 carson, 179 mammoth, 180 bank_us, 181 neobank, 182 utah, 183 unm).
- The stored model plans behind them are in the staging DB and are NOT available
  locally. Model-plan behaviour is reproduced with stubbed plans (the fallback's
  regions, re-labelled `model`, with the staging defect put back in). The stub for
  the vendor list gives the same Layout-check flags as job 177 (page 3: 23 words
  "in a table only under the plan", page 4: 18), so it has the staging shape.
- Corpus: `tools/layout_snapshot.py` now covers 140 documents (69 under
  tests/test_pdfs, 13 keyed, 58 more PDFs in DocAgent_testdocs). Snapshots in
  local_docs/t6/snap_*.json. Fallback (geometry) layout only.

## Stage A — DONE (commits 6b348cd, 91f1d80, and the step-3 commit)

Full suite (after step 3, before the docstring fix): 6071 passed, 1 failed, 1 skipped,
19 xfailed (38 min, local_docs/t6/suite_a.txt). The failure was
test_engine_generality: a T6 docstring quoted a test document's routing number.
All T6 docstring examples replaced with invented ones; that test and the T6 tests
then pass (20 passed). The full suite was not re-run after that comment-only change.

### Step 1 — group header lines (6b348cd)
Cause: model plans on pages 3, 4, 7 left the vendor lines in the table body
(no `group_header_line_ids`), so each became a row with its text under INVOICE and
the records below kept the previous vendor.
Fix (structure_engine): a model table takes the group lines the geometry fallback
found among its own lines (`_groups_from_geometry`); a grouped table (own or
carried group) treats any body line of the group-line shape, at body size, as a
group line (`_place_table`).
Result (vendor list, `local_docs/t6/a1_vendor_after.txt`):

| path | records | wrong vendor | junk group rows | total |
|---|---|---|---|---|
| before, stub (groups dropped p≥3) | 90 | 50 | 19 | 237,183.08 |
| after, fallback | 90 | 0 | 0 | 237,183.08 / 90 INVOICES |
| after, stub groups dropped p≥3 | 90 | 0 | 0 | 237,183.08 / 90 INVOICES |
| after, stub groups dropped on every page | 90 | 0 | 0 | 237,183.08 / 90 INVOICES |

Corpus: 0 of 140 documents changed (the fallback already marked these lines).

### Step 2 — glued cells (91f1d80)
- `Total: 31 … 14.09` → 3114.09: a `Label:` line inside a table placed its whole
  value in one cell. Now each value piece printed apart goes to its own column:
  carson p5 `B Total: | C 31 | E 14.09`.
- Hard check: a numeric cell equals one printed figure; two figures apart (not a
  space-grouped thousands) stay text and are flagged "two figures in one cell".
- R2 label/value split for colon-less pieces: label words + one figure that is a
  value on its own (amount with decimals, date with 4-digit year, ≥ 7 digits, or a
  1–3 digit count after ≥ 3 label words); separator-joined pairs (`·`, `•`, `|`).
  neobank strip: `Opening | 4312.88 | Closing | 8469.03 | 12 transactions` (+ the
  file-name cell = 6 cells in row 1 of the export). bank_us `Routing | 071000505 |
  Account | 7301558842`, `Account number | 7301558842`.
- First version split 60 documents (`Box 18`, `Form 1120`, `PO Box 17867`, city +
  ZIP, `June 2021`, sentences); narrowed to 14 documents, every split inspected.
- Key edit: flowparse_bank_us.key wrote the Routing/Account line and `Account
  number 7301558842` as single text items; changed to `kv:` pairs (R2), as the
  carson and neobank keys already were.

### Step 3 — label/value pairing (carson closing-date block)
Cause: the geometry fallback read the two field lines at the top of page 4 as rows
continuing page 3's checks table (Date/Amount ×3), so labels and dates went under
that table's headings and `Last Statement Date` was cut at a column edge.
Fix (structure_geometry `label_figure_line`): a line of ≥ 2 (label, one figure)
pairs never starts a headless continuation. A 1-pair line still can (a first
version that blocked 1-pair lines moved values to wrong columns in bancofcal_xyz and
PAYSLIP-EMP-0007/0034; narrowed).
carson p4: `Closing Date | 07/31/2019 | Statement Date | 07/31/2019` /
`Last Closing Date | 06/30/2019 | Last Statement Date | 06/28/2019`.
Corpus: 2 documents changed (carson and its copy inside long_digital).

### Position check (13 keys), T5 final → after Stage A
dev 99.3/99.3 → 99.3/99.3 (unchanged); heldout 87.2/86.3 → 88.7/87.8; carson glued
2 → 0 (97.1 → 97.9 hdr); neobank 92.3 → 100; bank_us 98.2 → 98.3 (key edit above).
No document got worse.

### Not done in Stage A
- R5 for a label wrapped over two lines with its value beside the first line is not
  implemented as a separate rule; carson's block is fixed by the continuation guard
  (its labels are not wrapped in the PDF).
- Model-plan behaviour measured with stubs only; the real stored plans are on staging.
- Counts like `8` are still text (R8 typing is Stage B step 7).

## Stage B — not started
## Stage C — not started
## Stage D — not started
