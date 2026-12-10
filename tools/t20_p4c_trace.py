"""RUN T20 P4 (attempt 3): which structure_engine function first returns a
cell/piece whose words come from two printed lines that do not overlap and
whose x ranges do not overlap either (words joined from separate places).
Wraps every module-level function of structure_engine and inspects lists of
dicts / (words, role) tuples it returns. Prints the first function names and
the joined text. python tools/t20_p4c_trace.py PDF PATTERN"""
import contextlib
import functools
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
import structure_engine as SE  # noqa: E402

pdf, pat = Path(sys.argv[1]), re.compile(sys.argv[2])
hits = []


def texts_in(obj, depth=0):
    if depth > 3:
        return
    if isinstance(obj, dict):
        v = obj.get("value")
        if isinstance(v, str):
            yield v
        return
    if isinstance(obj, (list, tuple)):
        if obj and all(isinstance(w, dict) and "text" in w and "x0" in w for w in obj):
            yield " ".join(w["text"] for w in obj)
            return
        for x in obj:
            yield from texts_in(x, depth + 1)


def wrap(name, fn):
    @functools.wraps(fn)
    def inner(*a, **k):
        r = fn(*a, **k)
        try:
            for t in texts_in(r):
                if pat.search(" ".join(t.split())):
                    if not any(h[0] == name for h in hits):
                        hits.append((name, " ".join(t.split())[:120]))
        except Exception:
            pass
        return r
    return inner


for n, f in list(vars(SE).items()):
    if callable(f) and getattr(f, "__module__", "") == SE.__name__ and isinstance(f, type(wrap)):
        setattr(SE, n, wrap(n, f))

with contextlib.redirect_stdout(io.StringIO()):
    EO.structure_result([(pdf.name, None, str(pdf))], renderer="regular")
for h in hits[:20]:
    print(h)
