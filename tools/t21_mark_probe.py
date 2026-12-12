r"""RUN T21 P3: where does structure_engine._texts_at_marks cut a text piece, and
which cut pieces does the ladder lift put on a row of their own (the route's own
path, as the build reads it).

    backend\.venv\Scripts\python.exe tools\t21_mark_probe.py --index-dir docs\t21_check\dev84 --doc 201403_cfpb_loan"""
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
out = []
real_cut = S._texts_at_marks
real_stack = S._stack_columns


def _t(ws):
    return " ".join(w["text"] for w in ws)


def spy_cut(pieces):
    got = real_cut(pieces)
    if len(got) != len(pieces):
        w0 = pieces[0][0][0] if pieces and pieces[0][0] else {}
        out.append("CUT p%s y%.0f: %s  ->  %s" % (
            w0.get("page", "?"), w0.get("top", -1),
            " || ".join(_t(ws) for ws, _r in pieces)[:90],
            " || ".join("%s:%s" % (r, _t(ws)) for ws, r in got)[:140]))
    return got


def spy_stack(cells, gut):
    n0 = len(cells)
    before = [(c["_r"], c["_col"], c["_role"], _t(c["_ws"])[:20], bool(c["_ws"][0].get("_sep_ids")))
              for c in cells]
    try:
        added = real_stack(cells, gut)
    except Exception as e:                       # print the region that fails
        out.append("FAILED %r on region:\n  " % e + "\n  ".join(map(str, sorted(before))))
        raise
    if added:
        out.append("LIFT added %d rows in a region of %d cells; first cells: %s" % (
            added, n0, " || ".join(_t(c["_ws"])[:24] for c in cells[:6])))
    return added


S._texts_at_marks = spy_cut
S._stack_columns = spy_stack
with contextlib.redirect_stdout(io.StringIO()):
    from app.services.excel_organized import structure_result
    structure_result([(src.name, None, str(src))], renderer="regular")
print("\n".join(out) or "no cut")
