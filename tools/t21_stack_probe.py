r"""RUN T21 P3: the cells `column_ladder.stack_lone_column` sees on some rows of
a document (row, col, span, table marks), through the route's own path.

    backend\.venv\Scripts\python.exe tools\t21_stack_probe.py --index-dir docs\t21_check\dev80 --doc RCP-2024-0031 --rows 2,3,4,5"""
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
ap.add_argument("--rows", default="0,1,2,3,4,5")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
want = {int(r) for r in a.rows.split(",")}
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
    import column_ladder as CL
out = []
real = CL.stack_lone_column


def show(pages, tag):
    for pi, pg in enumerate(pages):
        for c in sorted(pg, key=lambda c: (c["row"], c["col"])):
            if c["row"] in want:
                out.append("%s p%d r%d c%d span%s role=%s rk=%s panel=%s %r" % (
                    tag, pi, c["row"], c["col"], c.get("colspan", 1), c.get("role"), c.get("_rk"),
                    bool(c.get("_panel")), str(c.get("value"))[:30]))


def spy(pages):
    show(pages, "in ")
    n = real(pages)
    out.append("stacked %d" % n)
    if n:
        show(pages, "out")
    return n


CL.stack_lone_column = spy
with contextlib.redirect_stdout(io.StringIO()):
    from app.services.excel_organized import structure_result
    structure_result([(src.name, None, str(src))], renderer="regular")
print("\n".join(out) or "not called")
