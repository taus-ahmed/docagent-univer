"""RUN T20 P3: total and widest column width per page sheet, old dir vs new
dir, for the workbooks both hold.  python tools/t20_p3_widths.py OLD NEW [glob]"""
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
from fidelity_invariants import SYSTEM_SHEETS, _widths  # noqa: E402

old, new = Path(sys.argv[1]), Path(sys.argv[2])
pat = sys.argv[3] if len(sys.argv) > 3 else "*.xlsx"
grew = 0
for p in sorted(new.glob(pat)):
    q = old / p.name
    if not q.exists():
        continue
    out = []
    for path in (q, p):
        wb = openpyxl.load_workbook(path)
        ws = [s for s in wb.worksheets if s.title not in SYSTEM_SHEETS]
        w = [_widths(s) for s in ws]
        out.append((round(sum(sum(x.values()) for x in w)),
                    round(max((max(x.values(), default=0) for x in w), default=0))))
    grew += out[1][0] > out[0][0] * 1.5
    print(f"{p.name[:50]:50} total {out[0][0]}->{out[1][0]}  widest {out[0][1]}->{out[1][1]}")
print("sheets wider by more than half:", grew)
