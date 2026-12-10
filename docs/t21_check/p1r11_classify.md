# RUN T21 run 11: the 3 documents the E1 guard made worse, classified

Guard as in p1r10_e1_guard.md (tried again this run, then reverted; engine at HEAD).

- isu_paycheck (I4 0->1, I18 0->2, 11->12 cols): TRUE IMPROVEMENT. dev0 writes TOTAL DEDUCTIONS 535.90
  under `NET PAY` (J32 'NET PAY' over J33 535.9); guard writes I32:J32 'TOTAL DEDLCTIONS' over J33 535.9 and
  K32:L32 'NET PAY' over L33 379.92. The extra column is the cost of that fix (ladder N+1, reason recorded).
- unm_paystub.scan (I4 0->2, 10->12 cols): TRUE IMPROVEMENT in block r7 (dev0 puts 398.18 and 4,313.54 of
  `Current Amount` under `YTD Amount`; guard puts them under the H:J `Current Amount` span). Block r8
  (Employee/Employer) correct in both. Block r4: left-aligned `Gross` now spans J:K unmerged with its figure in
  K (runs on, reads acceptably; dev0 had one column). +2 columns = ladder N+2 with reason.
- scan_carson_bank_6pg (I21 1->6): TRUE REGRESSION. The guard fires correctly in the transactions table
  (page 1 row 36: credit figures must not fold under `Balance`, debit figures not under `Credits`), but the
  column it keeps apart is PAGE-WIDE, so the DAILY BALANCE table's third panel (`Date` / dates) is split:
  the dates land one column right of their `Date` heading (J131.. vs I130).
- Tightening tried: heading must be in a table region and figures in the same region (no `region is None`
  wildcard). Carson unchanged (the firing heading IS a table heading, region r10). Not the cause.

CAUSE: fold decisions are page-wide. A column pair that must stay apart for table A must fold for table B.
NEXT: region-local folding (prompt item 2, panel/block column runs): decide `_apart` per table region and let
a region whose cells need the fold fold its own cells only (or give each region its own column run, joined
by the ladder). The guard then applies inside its region only. Needs care: the grid is shared by the page.
