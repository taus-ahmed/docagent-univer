"""RUN T20 P4: the ratchet subset's breaches of the named invariants with
every example. python tools/t20_p4_subset.py [I6,I12] [match]"""
import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from tests import test_fidelity_invariants as T  # noqa: E402

invs = (sys.argv[1] if len(sys.argv) > 1 else "I6").split(",")
match = sys.argv[2] if len(sys.argv) > 2 else ""
T._boot()
import openpyxl  # noqa: E402
import perception as P  # noqa: E402
import fidelity_invariants as FI  # noqa: E402
from app.services.excel_cells import _add_review_legend  # noqa: E402
from app.services.excel_organized import structure_result  # noqa: E402

_orig = FI._ex
FI._ex = lambda out, k, s, n=6: _orig(out, k, s, n=200)
for rel in T.SUBSET:
    if match not in rel:
        continue
    p = ROOT / rel
    with contextlib.redirect_stdout(io.StringIO()):
        pages = P.read_document(p)["pages"]
    for rend, kind in (("regular", "organized"), ("as_printed", "as_printed")):
        with contextlib.redirect_stdout(io.StringIO()):
            wb, _n, _m = structure_result([(p.name, None, str(p))], renderer=rend)
            _add_review_legend(wb, [])
        buf = io.BytesIO()
        wb.save(buf)
        wb = openpyxl.load_workbook(io.BytesIO(buf.getvalue()))
        res = FI.measure(pages, wb, names=[p.name], kind=kind)
        for k in invs:
            print(p.name[:30], kind, k, res[k]["breaches"])
            for e in res[k]["examples"][:15]:
                print("    ", e)
