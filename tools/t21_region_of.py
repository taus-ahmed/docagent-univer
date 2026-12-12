r"""RUN T21 P3: which region (kind, line count, sheet row) of Organized holds a
line matching a pattern (the route's own path, as the build reads it).

    backend\.venv\Scripts\python.exe tools\t21_region_of.py --index-dir docs\t21_check\dev86 --doc FORM-CT3 --pat "Prepared by" """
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
ap.add_argument("--pat", required=True)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
    import structure_engine as S
pat = re.compile(a.pat)
out = []
real = S.place_region


def spy(region, page, row0, *rest):
    by_line = {ln["id"]: ln for ln in page["lines"]}
    by_word = {w["id"]: w for w in page["words"]}
    lines = [by_line[i] for i in region.get("line_ids") or [] if i in by_line]
    texts = [" ".join(by_word[i]["text"] for i in ln["word_ids"] if i in by_word) for ln in lines]
    if any(pat.search(t) for t in texts):
        keys = sorted(k for k in region if not k.startswith("_"))
        out.append("kind=%s row0=%s lines=%d keys=%s" % (region.get("kind"), row0, len(lines), keys))
        for t in texts[:12]:
            out.append("   | " + t[:120])
    return real(region, page, row0, *rest)


S.place_region = spy
with contextlib.redirect_stdout(io.StringIO()):
    from app.services.excel_organized import structure_result
    structure_result([(src.name, None, str(src))], renderer="regular")
print("\n".join(out) or "not found")
