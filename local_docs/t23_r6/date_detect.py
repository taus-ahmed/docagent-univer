"""R6 run 2 detector (generality proof c, S1.3): live read of every twin SCAN
member; at `_by_the_dates` the rule is run with DATE_ORDER off (T22) and on
on copies of the page; every date whose result differs is printed (HIT).
Every doubtful date the reader leaves is listed too (DOUBT), acted on or not.
Optional: --set NAME=value (self_check / two_readers constant), --only key."""
import contextlib
import copy
import io
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from tests.harness import bootstrap as bs
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
import self_check as C
import two_readers as TR

args = sys.argv[1:]
for i, a in enumerate(args):
    if a == "--set":
        k, v = args[i + 1].split("=")
        mod = C if hasattr(C, k) else TR
        old = getattr(mod, k)
        setattr(mod, k, type(old)(float(v)) if not isinstance(old, int) else int(round(float(v))))
        print("set", k, getattr(mod, k), flush=True)
only = args[args.index("--only") + 1] if "--only" in args else ""
_orig = TR._by_the_dates
DOC = [""]


def dates(p, bad):
    ws = {w["id"]: w for w in p.get("words") or []}
    for b in bad:
        if C.a_date(str(b["text"]).strip()):
            w = ws.get(b["id"]) or {}
            print(f"DOUBT {DOC[0]} p{p['page']} {b['id']}: {b['text']!r} why={b.get('why')} "
                  f"x0={w.get('x0', 0):.0f} top={w.get('top', 0):.0f}", file=sys.__stdout__, flush=True)
    res = {}
    for flag in (False, True):
        q, b2 = copy.deepcopy(p), copy.deepcopy(bad)
        TR.DATE_ORDER = flag
        _orig(q, b2)
        res[flag] = {w["id"]: w["text"] for w in q.get("words") or []}
    TR.DATE_ORDER = True
    for k, t in res[True].items():
        if res[False].get(k) != t:
            print(f"HIT {DOC[0]} p{p['page']} {k}: OFF {res[False].get(k)!r} -> ON {t!r}",
                  file=sys.__stdout__, flush=True)
    return _orig(p, bad)


TR._by_the_dates = dates
from app.services.excel_organized import structure_result

man = json.loads(Path("docs/twins.json").read_text(encoding="utf-8"))
seen = set()
for ent in man["pairs"]:
    rel = ent["scan"]
    if rel in seen or (only and only not in rel):
        continue
    seen.add(rel)
    DOC[0] = Path(rel).name
    src = rel
    if not src.lower().endswith(".pdf"):
        from app.services.excel_organized import _image_as_pdf
        src = _image_as_pdf(src)
    t0 = time.time()
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            structure_result([(Path(rel).name, None, src)], renderer="regular")
        print(f"done {DOC[0]} {time.time() - t0:.0f}s", flush=True)
    except Exception as e:
        print(f"FAIL {DOC[0]} {type(e).__name__}: {e}", flush=True)
