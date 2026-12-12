r"""RUN T21 P3: where structure_engine._one_height_rows merges built lines of
a document (the route's own path): the rows of each region it shortened,
before and after (pieces with their left edge).

    backend\.venv\Scripts\python.exe tools\t21_oneh_probe.py --index-dir docs\t21_check\dev86 --doc AUD-2024-001"""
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
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
    import structure_engine as S
real, got = S._one_height_rows, []


def show(pieces):
    return " || ".join(f"{' '.join(w['text'] for w in p)}@{min(w['x0'] for w in p):.0f}"
                       for p, _r in pieces if p)[:170]


def spy(rows):
    out = real(rows)
    if len(out) < len(rows):
        got.append(out)
    return out


S._one_height_rows = spy
with contextlib.redirect_stdout(io.StringIO()):
    from app.services.excel_organized import structure_result
    structure_result([(src.name, None, str(src))], renderer="regular")
n = 0
for out in got:
    for _ln, ps in out:
        s = show(ps)
        n += 1
        print("  ", s)
    print("--")
print("regions merged:", len(got))
