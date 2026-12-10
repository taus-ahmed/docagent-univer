# RUN T21 run 10: the E1 engine guard, NOT committed (saved for the next run)

Where: `backend/engine/as_printed.py`, inside `_fold_unsupported_columns`, after `_text_only`;
`_apart(ca, cb)` starts with `if _under_left_heading(ca, cb): return True`.

```python
    row_cells = {}
    for c in out_cells:
        row_cells.setdefault((c["page"], c["row"]), []).append(c)

    def _under_left_heading(ca, cb):
        # RUN T21 (P1, E1): a column of figures that all END clearly left of
        # where a heading on a heading line ABOVE them (same page, same table
        # region) STARTS belongs to a heading left of it. Folding it into the
        # column that heading starts in moves every figure one heading right.
        # Decided from printed x only (never from solver spans).
        figs = [c for c in ca if CF.figure_text(c.get("text")) and "x1" in c]
        if len(figs) < COLUMN_MIN_SUPPORT:
            return False
        fig_rows = set((c["page"], c["row"]) for c in figs)
        for h2 in cb:
            key = (h2["page"], h2["row"])
            if key in fig_rows or CF.figure_text(h2.get("text")):
                continue
            if not any(c is not h2 and c["col"] < h2["col"] and c.get("x1", 0) <= h2["x0"]
                       and not CF.figure_text(c.get("text"))
                       for c in row_cells.get(key, ())):
                continue
            mine_ = [c for c in figs if c["page"] == h2["page"] and c["row"] > h2["row"]
                     and (h2.get("region") is None or c.get("region") == h2.get("region"))]
            if len(mine_) >= COLUMN_MIN_SUPPORT and \
                    all(c["x1"] <= h2["x0"] - slack for c in mine_):
                return True
        return False
```

Unit test (fails without the guard, passes with it): two copies of a table
Date Submitted (cols 0-1) / Fees (centre, cols 1-2) / Amount Processed (right,
cols 3-4); an `ACH` text cell in col 1 on a figure row (so col 2 cannot fold
left); Fees figures x 440-457 in col 2; Amount figures in col 4; grid
`[50, 400, 438, 460, 500, 560]`; assert the Fees figures' column != Amount
Processed's column after `_fold_unsupported_columns(cells, [grid], [{1}])`.

Measured (As Printed):
- fiserv_merchant_5pg SUMMARY BY DAY: every figure in its own heading's last column (was one right).
- jitter tests (`test_t20_p1_columns.py`) 22/22.
- 40-doc changed-only sample vs dev0: no-loss 40/40 equal; wider 2 (isu_paycheck 11 -> 12, unm_paystub.scan 10 -> 12);
  WORSE: unm_paystub_scan I4 0 -> 2, isu_paycheck I4 0 -> 1 and I18 0 -> 2, scan_carson_bank_6pg I21 1 -> 6;
  I5, I11, I22, I2, I7 unchanged. Without the vertical/region condition also cfpb H25B I4 1 -> 2 (ratchet).
- Next: classify the 3 worse documents (TRUE improvement made visible, or the guard firing where the
  figures really belong under the next heading), tighten by a stated property, re-measure.
