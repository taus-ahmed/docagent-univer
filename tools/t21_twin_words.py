r"""RUN T21: every word only one download of a document shows, with its cell.

    python tools\t21_twin_words.py ORG.xlsx AP.xlsx
"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

F.boot()
import fidelity_invariants as FI  # noqa: E402
import openpyxl  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")


def read(p):
    out = []
    for ws in FI.doc_sheets(openpyxl.load_workbook(p)):
        for c in FI.used_cells(ws):
            v = c.value if isinstance(c.value, str) else FI.display(c.value, c.number_format)
            out.append((f"{ws.title[:12]}!{c.coordinate}", str(v)))
    return out


a, b = read(sys.argv[1]), read(sys.argv[2])
ba, bb = (Counter(t for _, v in x for t in v.split()) for x in (a, b))
for name, cells, d in (("ONLY IN ORGANIZED", a, ba - bb), ("ONLY IN AS PRINTED", b, bb - ba)):
    print(name, sum(d.values()), str(dict(d))[:600])
    for ref, v in cells:
        hit = [t for t in v.split() if d.get(t)]
        if hit:
            print("  ", ref, repr(v[:110]), hit[:6])
