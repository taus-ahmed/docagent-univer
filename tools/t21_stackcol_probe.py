r"""RUN T21 P3: the cells `structure_engine._stack_columns` gets for one document
(row, role, x0..x1, text) and the column each one leaves with.

    backend\.venv\Scripts\python.exe tools\t21_stackcol_probe.py --index-dir docs\t21_check\dev80 --doc RCP-2024-0031"""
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
ap.add_argument("--max", type=int, default=40)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
    import structure_engine as S
out = []
real = S._stack_columns


def spy(cells, gut, *r, **k):
    before = {id(c): c["_col"] for c in cells}
    got = real(cells, gut, *r, **k)
    out.append("-- region: %d cells, gut %.1f" % (len(cells), gut))
    for c in sorted(cells, key=lambda c: (c["_r"], c["_ws"][0]["x0"]))[: a.max]:
        t = " ".join(w["text"] for w in c["_ws"])
        out.append("  r%-3d %-6s x%6.1f-%6.1f col %d->%d  %r" % (
            c["_r"], c["_role"], c["_ws"][0]["x0"], c["_ws"][-1]["x1"], before[id(c)], c["_col"], t[:40]))
    return got


S._stack_columns = spy
with contextlib.redirect_stdout(io.StringIO()):
    from app.services.excel_organized import structure_result
    structure_result([(src.name, None, str(src))], renderer="regular")
print("\n".join(out))
