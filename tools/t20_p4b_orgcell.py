"""RUN T20 P4 (attempt 2): the Organized cell records (before the writer)
whose value matches PATTERN, with their style keys - to see why a cell
has no printed size / bold. python tools/t20_p4b_orgcell.py PDF PATTERN"""
import contextlib
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()
from app.services import excel_organized as EO  # noqa: E402

pdf, pat = Path(sys.argv[1]), re.compile(sys.argv[2])
import checkboxes  # noqa: E402

_orig = checkboxes.tidy_cells
found = []


def spy(cells, notes):
    out = _orig(cells, notes)
    for c in out:
        if isinstance(c.get("value"), str) and pat.search(c["value"]):
            found.append({k: c.get(k) for k in ("row", "col", "value", "role", "kind", "bold", "pt",
                                                "page_bold", "size", "_derived_header", "header")}
                         | {"n_words": len(c.get("word_ids") or [])})
    return out


checkboxes.tidy_cells = spy
with contextlib.redirect_stdout(io.StringIO()):
    EO.structure_result([(pdf.name, None, str(pdf))], renderer="regular")
for f in found[:20]:
    print(f)
