"""RUN T20 P2 (resumed): which fold decision makes SampleBill's jitter case
differ. Prints the grid line counts with and without the drawn-line guard,
and the guard's decisions that differ between the plain and jittered page."""
import copy
import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend" / "engine"), str(ROOT / "tests"), str(ROOT)]

import perception as P  # noqa: E402
import as_printed as AP  # noqa: E402
import column_fold as CF  # noqa: E402
from test_t20_p1_columns import _build, _jitter  # noqa: E402

rel = sys.argv[1] if len(sys.argv) > 1 else "tests/test_pdfs/round2/SampleBill.pdf"
with contextlib.redirect_stdout(io.StringIO()):
    perc = P.read_document(ROOT / rel)

log = []
orig = CF.fold_columns


def spy(cells, ncols, on_merge=None, **kw):
    ap = kw.get("apart")
    if ap is not None:
        def wrapped(ca, cb):
            r = ap(ca, cb)
            if r:
                log.append((tuple(sorted(c["text"][:12] for c in ca))[:3],
                            tuple(sorted(c["text"][:12] for c in cb))[:3]))
            return r
        kw["apart"] = wrapped
    return orig(cells, ncols, on_merge, **kw)


CF.fold_columns = spy
res = {}
for name, pp in (("plain", copy.deepcopy(perc)), ("jit", _jitter(perc))):
    log.clear()
    ld = _build(pp, name)
    res[name] = (len(ld["sheets"][0]["grid_x"]), set(log))
print("lines plain", res["plain"][0], "jitter", res["jit"][0])
only_a = res["plain"][1] - res["jit"][1]
only_b = res["jit"][1] - res["plain"][1]
print("guard plain:", len(res["plain"][1]), list(res["plain"][1])[:6])
print("guard only plain:", len(only_a), list(only_a)[:4])
print("guard only jitter:", len(only_b), list(only_b)[:4])

# the same with this run's two changes switched off (fold -> indent, guard)
_ind = AP._indent_columns
AP._indent_columns = lambda oc, g, dp, body, folded=None: _ind(oc, g, dp, body, None)
CF.fold_columns = lambda cells, ncols, on_merge=None, **kw: orig(cells, ncols, on_merge, **dict(kw, apart=None))
n = [len(_build(copy.deepcopy(perc), "p")["sheets"][0]["grid_x"]),
     len(_build(_jitter(perc), "j")["sheets"][0]["grid_x"])]
print("changes off: lines plain", n[0], "jitter", n[1])

# one change at a time: guard back on, indent seeding still off
CF.fold_columns = orig
n = [len(_build(copy.deepcopy(perc), "p")["sheets"][0]["grid_x"]),
     len(_build(_jitter(perc), "j")["sheets"][0]["grid_x"])]
print("guard on, fold-indent off: lines plain", n[0], "jitter", n[1])

# the jittered sheet's first columns: which cells hold them
ldj = _build(_jitter(perc), "j")
ldp = _build(copy.deepcopy(perc), "p")
for nm, ld in (("plain", ldp), ("jit", ldj)):
    s = ld["sheets"][0]
    print(nm, s["grid_x"][:4])
    cells = [c for b in s.get("blocks") or [] for c in b.get("cells") or []] or s.get("cells") or []
    for k in (0, 1):
        cs = [c for c in cells if c["col"] == k]
        print("  col", k, len(cs), sorted(set((round(c["x0"]), c["row"], str(c["text"])[:14]) for c in cs))[:5])

# every guard call, plain vs jitter: (left column texts, right column texts, result)
calls = {}
for nm, pp in (("plain", copy.deepcopy(perc)), ("jit", _jitter(perc))):
    seen = []

    def spy2(cells, ncols, on_merge=None, seen=seen, **kw):
        ap = kw.get("apart")
        if ap is not None:
            def w(ca, cb):
                r = ap(ca, cb)
                seen.append((len(ca), len(cb), r))
                return r
            kw["apart"] = w
        return orig(cells, ncols, on_merge, **kw)
    CF.fold_columns = spy2
    _build(pp, nm)
    calls[nm] = seen
print("calls", len(calls["plain"]), len(calls["jit"]))
for i, (a, b) in enumerate(zip(calls["plain"], calls["jit"])):
    if a != b:
        print("first difference at call", i, a, b)
        break
