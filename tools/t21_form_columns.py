r"""RUN T21 P2: why a boxed form's fields got no shared sheet columns: the rows
`structure_engine._form_field_columns` is given (each field's left edge, width
and first words), its answer, and the rows whose edges fall in one group.

    python tools\t21_form_columns.py --index-dir docs\t21_check\dev42 [--doc irs_w2_2012]

Without --doc: one line per document that has a form, answered or not."""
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
ap.add_argument("--doc", default="")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
    import perception as P
    import structure_engine as S
real, calls = S._form_field_columns, []


def spy(plans):
    got = real(plans)
    calls.append((plans, got))
    return got


S._form_field_columns = spy
for key, rel in sorted(ix.items()):
    if not key.startswith(a.doc) or "scan" in key or not str(rel).lower().endswith(".pdf"):
        continue
    src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
    calls.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        S.layout_document(P.read_document(src))
    if not calls:
        continue
    if not a.doc:
        print(f"{key[:50]:52} forms {len(calls)} without columns {sum(1 for _p, g in calls if g is None)}", flush=True)
        continue
    for plans, got in calls:
        print(key, "ANSWERED" if got is not None else "NONE")
        for prow in plans:
            xs = [x for *_r, x in prow]
            bad = any(q - p <= S.FORM_EDGE_TOL for p, q in zip(xs, xs[1:]))
            print("  <<" if bad else "    ", [(round(x, 1), w, " ".join(t["text"] for t in (labs or vals)[:3]))
                                             for f, labs, vals, parts, pieces, w, x in prow])
