r"""RUN T21 P1: Organized - which label/value regions lose their column stacks
because two cells of one line fall in one stack (`_stack_columns` then keeps
the order on the line for the WHOLE region), and on which line.

    backend\.venv\Scripts\python.exe tools\t21_stack_trace.py --index-dir docs\t21_check\dev4 [--doc regex] [--max 30]
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.harness import bootstrap as bs  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", default=".")
ap.add_argument("--max", type=int, default=30)
a = ap.parse_args()
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
sys.stdout.reconfigure(encoding="utf-8")
import structure_engine as S  # noqa: E402
from app.services.excel_organized import structure_result  # noqa: E402

index = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
real, found = S._stack_columns, []


def spy(cells, gut):
    before = [c["_col"] for c in cells]
    r = real(cells, gut)
    rows = {}
    for c in cells:
        rows.setdefault(c["_r"], []).append(c)
    lone = [cs[0] for cs in rows.values() if len(cs) == 1]
    xs = sorted({round(c["_ws"][0]["x0"]) for c in lone})
    apart = [c for c in lone if c["_col"] == 0 and c["_ws"][0]["x0"] > min(xs) + 150]
    if apart and [c["_col"] for c in cells] == before and max(before) > 0:
        wide = max(rows.values(), key=len)
        found.append((len(cells), len(apart), " ".join(w["text"] for w in apart[0]["_ws"])[:40],
                      " | ".join(" ".join(w["text"] for w in c["_ws"])[:22] for c in wide)))
    return r


S._stack_columns = spy
n = shown = 0
for key, rel in sorted(index.items()):
    if not re.search(a.doc, key):
        continue
    src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
    found.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        structure_result([(src.name, None, str(src))], renderer="regular")
    for f in found:
        n += 1
        if shown < a.max:
            shown += 1
            print(key[:34], f)
print("regions whose right-hand lines stay in column A after a collision:", n)
