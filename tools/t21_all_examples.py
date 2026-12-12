r"""RUN T21 P5: EVERY example of one invariant for one workbook (the checker
keeps only the first 6). Source path from the build folder's index.json.

    backend\.venv\Scripts\python.exe tools\t21_all_examples.py BUILD_DIR DOC_PART KIND INV [CACHE_DIR]
    KIND: regular | as_printed"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
import fidelity_check as FC  # noqa: E402

build, part, kind, inv = sys.argv[1:5]
if len(sys.argv) > 5:
    FC.CACHE = Path(sys.argv[5])
FC.boot()
import fidelity_invariants as FI  # noqa: E402

_orig = FI._ex
FI._ex = lambda d, k, s, n=6: _orig(d, k, s, n=10 ** 6)
idx = json.loads((Path(build) / "index.json").read_text(encoding="utf-8"))
for key, src in idx.items():                  # stem -> source path
    if part not in key:
        continue
    wbp = Path(build) / f"{key}.{kind}.xlsx"
    res, _wb = FC.check_file([Path(src)], wbp)
    for e in res[inv]["examples"]:
        print(e)
    break
