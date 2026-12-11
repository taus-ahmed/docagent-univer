r"""RUN T21 P1: what drawn_table.hold_columns sees, per heading row a page draws:
the drawn columns, how many cells each holds and in which sheet columns.

    python tools\t21_drawn_trace.py --index-dir docs\t21_check\dev11 --doc NAME
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", required=True)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
import drawn_table as DT  # noqa: E402
from app.services.excel_organized import structure_result  # noqa: E402

said = []
DT.TRACE = lambda page, head, drawn, inside, over, start: said.append(
    (page["page"], head["text"][:60], [(round(x), round(y)) for x, y in drawn],
     [dict(Counter(c["col"] for c in cs)) for cs in inside], [(i, c["col"], str(c["text"])[:12]) for i, _j, c in over][:8],
     start))
with contextlib.redirect_stderr(io.StringIO()):
    structure_result([(src.name, None, str(src))], renderer="as_printed")
for q in said:
    print(*q, sep="\n   ")
