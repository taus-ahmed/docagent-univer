"""RUN T20 P2 debug: rows and columns of the T13 panel probe (unit-test input).

    backend\\.venv\\Scripts\\python.exe tools\\t20_p2_t13_debug.py OUTDIR"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()
if len(sys.argv) > 2:                     # a folder with the previous as_printed.py
    import importlib.util
    spec = importlib.util.spec_from_file_location("as_printed", Path(sys.argv[2]) / "as_printed.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["as_printed"] = mod
    spec.loader.exec_module(mod)
from tests.test_t12_as_printed import build  # noqa: E402

items = [("t", 40, 760, 14, "Summary", "B"),
         ("t", 80, 712, 9, "Account balance", "B"),
         ("b", 60, 640, 260, 62),
         ("t", 80, 684, 10, "Premium Checking", "R"),
         ("t", 230, 684, 10, "1,234.56", "R"),
         ("t", 80, 660, 10, "Regular Savings", "R"),
         ("t", 230, 660, 10, "5,271.10", "R"),
         ("t", 40, 600, 10, "Other text at the margin", "R"),
         ("t", 60, 580, 10, "Footnote one", "R"),
         ("t", 80, 560, 10, "Prepared by the bank", "R")]
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
perc, ld, cells = build(out, items)
print("grid", ld["sheets"][0]["grid_x"])
for c in sorted(cells, key=lambda c: (c["row"], c["col"])):
    print(c["row"], c["col"], c.get("indent", 0), repr(c["text"]))
for ln in sorted(perc["pages"][0]["lines"], key=lambda l: l["top"]):
    print("line", round(ln["top"], 1), round(ln["bottom"], 1), ln.get("size"))
