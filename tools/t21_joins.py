r"""RUN T21 P1: As Printed - every join of two printed lines into one cell that
`_wrapped_cells`, `_wrapped_in_boxes` and `_wrapped_headings` make in the
documents of an index, with the pitch, the size and the next pieces on the same
left edge (is it a wrapped text, or two entries of a list?).

    backend\.venv\Scripts\python.exe tools\t21_joins.py --index-dir docs\t21_check\dev18 [--doc prefix] [--fn _wrapped_in_boxes]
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
ap.add_argument("--doc", default="")
ap.add_argument("--fn", default="")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))

from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
import as_printed as P  # noqa: E402
from app.services.excel_organized import structure_result  # noqa: E402

KEY = [""]


def wrap(name):
    fn = getattr(P, name)

    def run(segs, *args, **kw):
        before = [dict(s) for s in segs]
        out = fn(segs, *args, **kw)
        old = {s["text"] for s in before}
        for s in out:
            if "\n" in s["text"] and s["text"] not in old:
                near = sorted((round(o["baseline"] - s["baseline"], 1), o["text"][:24]) for o in before
                              if abs(o["x0"] - s["x0"]) <= 3 and -40 < o["baseline"] - s["baseline"] < 60)
                print(f"{KEY[0][:26]:26} {name:18} size {s['size']:.1f} box {s.get('box') is not None} "
                      f"{s['role']} {s['text'][:70]!r} edge {near[:7]}")
        return out
    setattr(P, name, run)


for n in ("_wrapped_cells", "_wrapped_in_boxes", "_wrapped_headings"):
    if not a.fn or a.fn == n:
        wrap(n)
for k, rel in sorted(ix.items()):
    if k.startswith(a.doc):
        KEY[0] = k
        src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
        structure_result([(src.name, None, str(src))], renderer="as_printed")
