r"""RUN T21 P3: does structure_engine._centred_lines fire on a document, and on
which lines (the route's own path, as the build reads it).

    backend\.venv\Scripts\python.exe tools\t21_fire_probe.py --index-dir docs\t21_check\dev80 --doc 99cents"""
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
real = S._centred_lines


def spy(by_row):
    got = real(by_row)
    if got:
        lines = []
        for r in sorted(by_row):
            lines.append("   " + " | ".join(" ".join(w["text"] for w in c["_ws"])[:30] for c in by_row[r]))
        out.append("FIRED on %d lines:\n%s" % (len(by_row), "\n".join(lines)))
    return got


S._centred_lines = spy
with contextlib.redirect_stdout(io.StringIO()):
    from app.services.excel_organized import structure_result
    structure_result([(src.name, None, str(src))], renderer="regular")
print("\n".join(out) or "no fire")
