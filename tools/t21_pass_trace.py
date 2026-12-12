r"""RUN T21 P2: which pass of Organized moves the cells of some sheet rows: the
columns of those rows after every column pass that changed them.

    python tools\t21_pass_trace.py --index-dir docs\t21_check\dev43 --doc irs_w2_2012 --page 1 --rows 3,7"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", required=True)
ap.add_argument("--page", type=int, default=1)
ap.add_argument("--rows", default="0,1,2")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
    import column_fold as CF
    import column_ladder as CL
    import perception as P
    import ruled_heading as RH
    import structure_engine as S
want, at, last, out = [int(r) for r in a.rows.split(",")], [0], [None], []


def spy(mod, name, first=False):
    real = getattr(mod, name)

    def f(cells, *r, **k):
        if first:
            at[0] += 1
        got = real(cells, *r, **k)
        mine = got if first else cells
        if isinstance(mine, dict):
            return got
        doc = any(c.get("page") is not None for c in mine)
        pick = [c for c in mine if c["row"] in want and (c.get("page") == a.page - 1 if doc else at[0] == a.page)]
        if pick:
            now = "\n".join("   r%d  " % r + "  ".join(
                "%d:%s" % (c["col"], str(c.get("text") or c.get("value"))[:14]) for c in sorted(
                    (c for c in pick if c["row"] == r), key=lambda c: c["col"])) for r in want)
            if now != last[0]:
                out.append("%s\n%s" % (name, now))
                last[0] = now
        return got
    setattr(mod, name, f)


spy(S, "_page_grid", True)
for n in ("_fold_card_records", "_pack_header_block", "_pack_form_page", "_snap_totals", "_snap_periods",
          "_two_sides", "_amount_levels", "_derive_headers", "_no_two_cells_in_one_place"):
    spy(S, n)
for n in ("totals_run_on", "one_edge_one_column", "years_over_figures", "headings_over_years", "drop_unprinted"):
    spy(CL, n)
spy(CF, "fold_columns")
spy(RH, "stand")
with contextlib.redirect_stdout(io.StringIO()):
    # the route's own path (photos, OCR, the perception passes), as the build does
    from app.services.excel_organized import structure_result
    structure_result([(src.name, None, str(src))], renderer="regular")
print("\n".join(out))
