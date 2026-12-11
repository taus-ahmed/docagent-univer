r"""RUN T21: form boxes whose label words stand in side-by-side columns of two or
more lines (`structure_engine._label_columns`), over the built documents.

    python tools\t21_box_columns.py --index-dir docs\t21_check\dev9 [--match w2]
"""
import argparse
import contextlib
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--match", default="")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import structure_engine as S  # noqa: E402
from app.services.excel_organized import structure_result  # noqa: E402

seen = []
real = S._label_columns


def spy(words):
    got = real(words)
    if got:
        seen.append([" ".join(w["text"] for w in p) for p in got])
    return got


S._label_columns = spy
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
for k, rel in sorted(ix.items()):
    if not re.search(a.match, k):
        continue
    src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
    seen.clear()
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            structure_result([(src.name, None, str(src))])
    except Exception as e:  # noqa: BLE001 - one file, never the run
        print(k, type(e).__name__, str(e)[:120])
        continue
    for s in {str(x): x for x in seen}.values():
        print(k[:40], s)
