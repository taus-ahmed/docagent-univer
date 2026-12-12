r"""RUN T21 7B (run 85): Organized, one real document - the cells that reach
`structure_engine._prose_out` whose text matches a regex (page index, row,
col, size, x0/x1, word ids, text), and whether `_prose_out` removed them.

    python tools\t21_prose_probe.py --index-dir DIR --doc PREFIX --rx REGEX
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", required=True)
ap.add_argument("--rx", required=True)
ap.add_argument("--rows", default="", help="PAGE_INDEX,ROW0,ROW1: print the cells kept there")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
import structure_engine as S  # noqa: E402
from app.services.excel_organized import structure_result  # noqa: E402
rx = re.compile(a.rx)
orig = S._prose_out


def probe(out, *args, **kw):
    before = [(pi, c) for pi, cells in enumerate(out["pages"]) for c in cells
              if rx.search(str(c.get("text") or ""))]
    pages_before = [list(cells) for cells in out["pages"]]
    orig(out, *args, **kw)
    left = {id(c) for cells in out["pages"] for c in cells}
    for pi, c in before:
        ws = c.get("word_ids") or []
        print(f"p{pi} r{c['row']} c{c['col']} size={c.get('size')} x0={c.get('x0')} "
              f"x1={c.get('x1')} words={ws[:1]}..{ws[-1:]} "
              f"{'KEPT' if id(c) in left else 'GONE'} {str(c.get('text'))[:50]!r}")
    if before:
        print("   keys", sorted(k for k in before[0][1] if k not in ("text", "value")))
    if a.rows:
        pi, r0, r1 = (int(x) for x in a.rows.split(","))
        for c in sorted(pages_before[pi], key=lambda c: (c["row"], c["col"])):
            if r0 <= c["row"] <= r1:
                ws = c.get("word_ids") or []
                print(f"  r{c['row']} c{c['col']} size={c.get('size')} {ws[:1]} "
                      f"{'kept' if id(c) in left else 'gone'} "
                      f"{str(c.get('text') or c.get('value'))[:46]!r}")


S._prose_out = probe
structure_result([(src.name, None, str(src))], renderer="regular")
