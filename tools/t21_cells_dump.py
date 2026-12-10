"""RUN T21 P1: build one document's As Printed download and print the engine's
cells on some sheet rows, before the column passes (`_unify_columns`) and after
`_settle`: row, col, colspan, region, role, align, x0-x1, text.

    backend\\.venv\\Scripts\\python.exe tools\\t21_cells_dump.py --index-dir docs\\t21_check\\dev0
        --doc <key prefix> --rows 33-40
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT))

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", required=True)
ap.add_argument("--rows", required=True)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
r0, r1 = (int(x) for x in a.rows.split("-"))
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel

from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
import as_printed as AP  # noqa: E402
from app.services.excel_organized import structure_result  # noqa: E402


def show(tag, cells):
    print(f"--- {tag}")
    for c in sorted(cells, key=lambda c: (c["row"], c["col"])):
        if r0 <= c["row"] + 1 <= r1:
            print(f"r{c['row'] + 1} c{c['col'] + 1}+{c.get('colspan', 1)} "
                  f"reg={c.get('region')!s:6} role={c.get('role')!s:14} al={c.get('align')!s:6} "
                  f"x{c['x0']}-{c['x1']} {c.get('text')!r:.50}")


PASSES = ["_unify_columns", "_headings_over_columns", "_one_column_figures",
          "_drop_empty_columns", "_fold_unsupported_columns", "_indent_columns", "_settle"]
_first = [True]


def wrap(name):
    fn = getattr(AP, name)

    def run(cells, *args, **kw):
        if _first[0]:
            show("before column passes", cells)
            _first[0] = False
        out = fn(cells, *args, **kw)
        show(f"after {name}", cells)
        return out
    return run


for _n in PASSES:
    setattr(AP, _n, wrap(_n))
with contextlib.redirect_stderr(io.StringIO()):
    structure_result([(src.name, None, str(src))], renderer="as_printed")
