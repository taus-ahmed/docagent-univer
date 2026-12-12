"""RUN T21 7B (run 98, one-off): the I5 examples of the C27 test fixture."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import openpyxl  # noqa: E402
import test_t21_7b_checker_c27 as T  # noqa: E402
import fidelity_invariants as FI  # noqa: E402

pages = [{"page": 1, "words": T._page(), "width": 612, "height": 792}]
wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Doc"
for r, vals in enumerate(T._sheet(), 1):
    for k, v in enumerate(vals, 1):
        if v is not None:
            ws.cell(r, k, v)
res = FI.measure(pages, wb, kind="organized")["I5"]
print(res.get("breaches"), str(res.get("examples"))[:900])
