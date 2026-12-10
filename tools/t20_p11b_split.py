"""T20 P11b: the t9 page-fidelity column_split examples of one test PDF.
Usage: python tools/t20_p11b_split.py NAME.pdf [--old]
--old loads docs/t20_check/p11b_old/as_printed.py (the T19 code) instead."""
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()
if "--old" in sys.argv:
    spec = importlib.util.spec_from_file_location(
        "as_printed", ROOT / "docs" / "t20_check" / "p11b_old" / "as_printed.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["as_printed"] = mod
    spec.loader.exec_module(mod)
import openpyxl  # noqa: E402
import as_printed as AP  # noqa: E402
import page_fidelity as PF  # noqa: E402
import perception as P  # noqa: E402
from app.services.excel_as_printed import write_as_printed  # noqa: E402

perc = P.read_document(ROOT / "tests" / "test_pdfs" / sys.argv[1])
ld = AP.build(perc, "x")
wb = openpyxl.Workbook()
write_as_printed(wb.active, ld)
r = PF.check(perc, ld, wb.active, 1000)
print({k: r[k] for k in PF.CHECKS + ("total",)})
for e in (r.get("examples") or {}).get("column_split") or []:
    print(e)
