r"""RUN T21: the pieces `title_lines` sees on a document and why they do not join.

    python tools\t21_title_trace.py SOURCE.pdf "Pensions|Retirement"
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

F.boot()
sys.stdout.reconfigure(encoding="utf-8")
import title_lines as TL  # noqa: E402
from app.services.excel_organized import structure_result  # noqa: E402

real = TL.join


def spy(cells, page):
    by = {w["id"]: w for w in page["words"]}
    ps = TL._titles(cells, page, by)
    for c in cells:
        if re.search(sys.argv[2], str(c.get("text"))):
            p = next((p for p in ps if p["cell"] is c), None)
            print(c["row"], c["col"], c.get("role"), c.get("header"), repr(str(c["text"])[:40]),
                  "not a title piece" if p is None else (
                      round(p["x0"]), round(p["x1"]), p["first"], p["size"], p["bold"],
                      "box" if p["box"] else "no box",
                      TL._alone(p, page, page.get("boxes") or [], p, p)))
    return real(cells, page)


TL.join = spy
structure_result([("x", None, sys.argv[1])])
