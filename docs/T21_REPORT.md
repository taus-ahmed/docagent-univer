# RUN T21 - report (DRAFT: the full backend suite result is still to be written in; see "Full backend suite")

Branch `t21/fidelity`. Not pushed, not merged, not deployed. No model call in the whole run (Gemini USD 0); every build is local or a replay.
Numbers: DEV = 153 documents (306 workbooks, Organized + As Printed); HELD OUT = 61 documents (122 workbooks), opened once in Phase 8.
"Before" is T20's head (docs/t21_check/dev0, held: docs/t20_check/held_p11) measured with TODAY's checker, so before and after use one checker. The checker was corrected during the run (C1-C30, each in docs/T21_PROGRESS.md); those corrections are not counted as engine progress.

## What is DONE and what is not

| Phase | State |
|---|---|
| 0 page viewer | DONE. UI COMMIT **069c9a7** (deployable alone). Lint not run here (N1). |
| 0B faster measuring | DONE (parallel build/checker, identical output on the sample). |
| Carry-in CI failures of 319a934 | DONE (own commit). |
| 1 rows across panels (I5) | DONE under the owner's exit rule (<= 25 true I5 per download); tail moved to 7B. |
| N2 hidden text never extracted | BUILT (own commit). |
| 2 columns, the ladder | DONE under corrected gate PF4. |
| 4 scans, never blank | DONE under corrected gate PF5. No figure is blanked any more. |
| 3 joined facts (I22) | DONE: I22 0 / 0. |
| 5 derived headings (I3) | DONE: I3 Organized 0. |
| 6 owner findings | DONE: no owner findings file existed. |
| 7 carry-overs | DONE with exceptions (load test N6, browser e2e N7, import check 79 of 82). |
| 7B I5 tail | CLOSED BY OWNER, not done by its gate (see "Not fixed"). |
| 8 verify | DONE except the full suite result (this draft). |

## DEV, before (T20 head) -> after (final code), As Printed / Organized

| Invariant | T20 | T21 |
|---|---|---|
| I1 | 5 / 5 | 0 / 0 |
| I2 (scan figure disputes) | 92 / 68 | 1 / 1 |
| I3 (invented words) | 286 / 227 | 0 / 0 |
| I4 (old column count) | 34 / 27 | 40 / 12 |
| I5 (row order / offset) | 84 / 83 | 14 / 4 |
| I6 | 45 / 33 | 2 / 3 |
| I7 | 47 / 38 | 2 / 2 |
| I9 | 5 / 5 | 0 / 0 |
| I10 | 2 / 2 | 0 / 0 |
| I14 | 0 / 3 | 2 / 5 (WORSE: INT-AUD C17, wells C77) |
| I15 | 30 / 29 | 14 / 13 |
| I17 (cross-download words) | 4957 | 4513 |
| I18 (old ceiling) | 121 / 73 | 100 / 73 |
| I19 | 260 / 231 | 107 / 79 |
| I21 orphan value | 228 / 175 | 59 / 53 |
| I22 joined fact | 0 / 141 | 0 / 0 |
| I23 | 41 / 18 | 1 / 0 |
| I24-I28 | 63 / 40 | 0 / 0 |
| I8, I11-I13, I16 | 0 | 0 |

Files: docs/t21_check/p8_dev_chk.md (after), p8_dev0_chk.md (before).

## The ladder (columns)
As Printed: <= N 111, N+1 12, N+2 13, > N+2 17, wider than T20 14. Organized: <= N 122, N+1 18, N+2 3, > N+2 10, wider than T20 18.
Per document (N, T20, T21) with the reason class: docs/t21_check/p8_ladder.txt. The no-loss test (I20) passed on every rebuild that touched columns.
Wider than T20, the main reasons: a line of label/value pairs kept as ONE row instead of stacked (FORM-941 5->6, CT3 3->4, W2 8->9: the fix/ci-red merge); a cheque's or a letter's letterhead facts in their own columns (CHQ-*, FNBNY-*: the stacking rules are built and OFF, waiting for N8).

## Golden diffs (all 80 v2 documents, replay, 0 live calls)
- Template download + Download Excel vs T20: 160 workbooks, 19,634 cells, **0 differences** (Rule A holds; N2's hidden-text files had already been listed when N2 was built).
- Organized + As Printed vs T20: 33,541 cell differences over 160 workbooks (font 15,782, value 5,961, align 5,671, format 3,403, border 1,433, layout 531, fill 456, comment 304) - the T20+T21 phase changes. Regenerate: `golden_diff.py docs/t20_golden/base/v2 docs/t21_check/p8_gold/v2 --match "regular|as_printed"`.

## HELD OUT (61 documents), T20 -> T21, As Printed / Organized
I1 1/1 -> 0/0; I2 5/5 -> 0/0; I3 1/20 -> 0/0; I4 21/7 -> 13/1; I7 4/4 -> 0/0; I9 1/1 -> 0/0; I10 5/4 -> 0/0; I14 0/9 -> 0/0; I18 26/16 -> 20/7; I19 27/21 -> 18/17; I21 277/114 -> 12/7; I22 0/15 -> 0/0.
WORSE than T20 (gaps in generality, NOT fixed; Phase 8 was limited to verification by the owner):
1. **I5 Organized 12 -> 39**, all in long_scan_25pg (8 -> 39). Cause: on a report grouped by vendor, the vendor id and name are written on EVERY row of the group, including its total row and the page-header lines the scan puts inside the group (`CHECK DATE:`, `Report generated:`, `user:`, `program ID:`). The checker anchors the id to the line it is printed on (the group's first line), so each later row reads as up to 15 rows off. Part is the repeated key (a checker reading of a filled-down key), part is TRUE: page-header lines of a scanned page sit inside a vendor's records carrying the vendor's key. Scan class -> T22 scan parity.
2. **I15 As Printed 15 -> 16**: long_scan_25pg H600 `05/24/2026` written as text. Scan class -> T22.
3. **I17 2151 -> 2490**: long_scan_25pg 408 -> 631 (scan), long_digital_25pg 1228 -> 1286, and the five IS-* statements 0 -> 11 each. IS-* cause (found): the page-2 footer `Prepared by: | Meridian & Associates CPA | Unaudited unless accompanied by auditor's report.` was ONE joined cell in T20 Organized. Phase 3 split joined facts, so the sentence became its own cell and is left out as a paragraph; what is left (`Prepared by:` and the firm's name, no figure) then meets the T15 text-only-page rule and leaves Organized too (listed on Layout check, kept in As Printed). This is a TRUE completeness fault: a label/value pair is not prose. The fix (the text-only-page rule must keep a cell pair `label:` + value) is general and small, but it is an engine change needing a full DEV + held rebuild and a golden; not done in Phase 8.

## Full backend suite
Run once (run 112, 71 min, docs/t21_check/p8_suite.log): **8,295 passed, 2 failed, 2 errors**, 64 skipped, 22 xfailed, 1 deselected (live). The 4 non-passes are exactly the KNOWN CI failures of run 103 (owner, being fixed on branch fix/ci-red2, not fixed here): errors `tests/test_s3a_party_fit.py::test_engie_customer_email_is_low_and_says_whose_it_is` and `::test_no_other_engie_value_is_demoted_by_the_rule` (replay); failed `tests/test_t21_p1_sentences.py::test_a_scanned_word_is_not_moved_to_the_line_beside_it` and `tests/test_t15_l2_indent.py::test_label_and_value_side_by_side_stay_two_columns`. No other failure.

## Not fixed (and why)
- I5 tail (7B closed by the owner): As Printed 14 (true 4: fidelity_brokerage 3 two statement pages side by side, boa 1 callout guide; checker errors 1-2: fiserv, mcguire; scans 8), Organized 4 (checker errors 2, scans 2). Details: progress entry "PHASE 7B - CLOSED BY OWNER".
- True faults no invariant counts: utah `1. Student's name` callout over two rows; arco `13.100 $1.999` in one cell; `Date Transaction Description` (acu) / `Date Security` (fidelity) in one cell; fidelity `Total Taxes Withheld` under `Date Security`; fdic `Cast List / Darryl / Terri`; a total outside the column it adds up.
- I14 worse on DEV (INT-AUD C17, wells C77).
- Scan / OCR presentation (job 279: garbled labels, wrong digits, furniture and page numbers as values, split labels, blank-line junk; badge words `MEMBER`/`FDIC` kept): the next work item, **T22 scan parity**.
- Switches built, tested and shipped OFF: CENTRED_HEAD, FLUSH_RIGHT_RUNS, REFOLD_AFTER_LINES (N8), SECTION_SLIDE_LEFT, C31_CORE_LEVEL (checker), DERIVE_INTO_PRINTED_HEADER.

## NEEDS OWNER
- N1: lint on the viewer files before deploying 069c9a7 (command at the top of docs/T21_PROGRESS.md).
- N3: one live re-record (cents): `python -m tests.harness.round2 --run run9_engie_BR4 --mode record`.
- N4: the template download / Download Excel give the model `[ ]` for push buttons (2 DEV documents); fixing needs a re-record.
- N6: ten-scan load test needs Docker: `tools\t18_load.py --image <image> --memory 2g --scans 10` (T18: 1,105 s / 778 MB).
- N7: browser e2e needs the local stack (command in the progress file).
- N8: letterhead facts separated by printed `|`: own columns (today) or stacked one per row (1-2 columns fewer on 14 documents, nothing lost)?
- The IS-* footer fault above: approve one more engine run to fix it (text-only page keeps a `label:` + value pair).

## Check any new document
`python tools\fidelity_check.py <source file> <workbook>`

## By eye on staging
View button on a 6-page and a 25-page PDF (with and without a template); a page with side-by-side panels; a bank statement; a payslip; a W-2; a scan and a phone photo; a fillable form; an invoice with a middle block of values; the three downloads of one document (template download unchanged).
