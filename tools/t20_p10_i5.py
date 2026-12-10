"""RUN T20 P10: I5 examples of one source, with the typographic-minus format rule on and off."""
import contextlib
import io
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fidelity_check as FC
FC.boot()
import openpyxl
import fidelity_invariants as FI
import as_printed as AP
from app.services.excel_organized import structure_result
from app.services import excel_ignore
sys.stdout.reconfigure(encoding="utf-8")
src = Path(sys.argv[1])
pages = FC.pages_of(src)
real = AP.printed_format
_orig_ex = FI._ex
FI._ex = lambda d, k, s, n=6: _orig_ex(d, k, s, n=10000)
seen = {}
def off(text, value, fmt, order=None):
    t = str(text or "").strip()
    return real(("-" + t[1:]) if t[:1] in "−–" else t, value, fmt, order)
for name, fn in (("on", real), ("off", off)):
    AP.printed_format = fn
    for rend in ("as_printed", "regular"):
        with contextlib.redirect_stdout(io.StringIO()):
            wb, n, _m = structure_result([(src.name, None, str(src))], renderer=rend)
        buf = io.BytesIO(); excel_ignore.save(wb, buf); buf.seek(0)
        wb = openpyxl.load_workbook(buf)
        r = FI.measure(pages, wb, names=[src.name], kind="as_printed" if rend == "as_printed" else "organized")
        ex = [e for e in r["I5"]["examples"]]
        print(name, rend, "I5", r["I5"]["breaches"], "I2", r["I2"]["breaches"])
        seen[(name, rend)] = set(ex)
for rend in ("as_printed", "regular"):
    for e in sorted(seen[("on", rend)] - seen[("off", rend)]):
        print("new", rend, e[:200])
    for e in sorted(seen[("off", rend)] - seen[("on", rend)]):
        print("gone", rend, e[:200])
