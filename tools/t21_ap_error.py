r"""RUN T21: the full traceback of a page pass that fails for one document (the
download itself says only `could not be laid out (AttributeError)`).

    python tools\t21_ap_error.py --index-dir docs\t21_check\dev12 --doc NAME [--renderer as_printed]
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", required=True)
ap.add_argument("--renderer", default="as_printed")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
from app.services.excel_organized import structure_result  # noqa: E402

said = []


def watch(frame, event, arg):
    """Keep the innermost traceback of every AttributeError / KeyError / TypeError in engine code."""
    if event == "exception" and "engine" in frame.f_code.co_filename and \
            issubclass(arg[0], (AttributeError, KeyError, TypeError, IndexError, ValueError)):
        t = "".join(traceback.format_exception(*arg))[-700:]
        if not said or said[-1] != t:
            said.append(t)
    return watch


sys.settrace(watch)
with contextlib.redirect_stderr(io.StringIO()):
    res = structure_result([(src.name, None, str(src))], renderer=a.renderer)
sys.settrace(None)
for t in said[-4:]:
    print(t, "\n----")
print(res[2])
