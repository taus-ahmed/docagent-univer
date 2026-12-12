r"""RUN T21 7B (run 95): why the checker reports ONE I5 cell - at the moment
the breach is written, print the cell's text, the line it was tied to, every
other printed line holding the text (page, top, the sheet rows read from it)
and the rows near the cell.

    python tools\t21_r95_i5_trace.py --cache docs\t21_check\cache26 WORKBOOK SOURCE CELL --kind regular
"""
import argparse
import inspect
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "backend"))
sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("workbook")
ap.add_argument("source")
ap.add_argument("cell")
ap.add_argument("--cache", default="")
ap.add_argument("--kind", default="as_printed")
a = ap.parse_args()
if a.cache:
    os.environ["T21_PERC_CACHE"] = str(Path(a.cache).resolve())
import fidelity_check as F  # noqa: E402
F.boot()
import fidelity_invariants as FI  # noqa: E402

orig = FI._ex


def ex(d, k, s, n=6):
    if k == "I5" and f"!{a.cell} " in s:
        fr = inspect.currentframe().f_back
        L = fr.f_locals
        c, lid, home = L.get("c"), L.get("lid"), L.get("home")
        lines_by_id, line_rows, i5_lines = L["lines_by_id"], L["line_rows"], L["i5_lines"]
        t = FI.norm(c.value if isinstance(c.value, str) else str(c.value))
        print("BREACH", s)
        print("  text", repr(c.value)[:80])
        ln = lines_by_id[lid]
        print(f"  tied line p{lid[0]} top {ln['top']:.1f}: {ln['compact'][:80]!r} rows {sorted(line_rows.get(lid, ()))}")
        for pg, l in i5_lines:
            if t in l["compact"] and (pg, id(l)) != lid:
                print(f"  other  p{pg} top {l['top']:.1f}: {l['compact'][:80]!r} rows {sorted(line_rows.get((pg, id(l)), ()))}")
        print("  full text norm:", t)
        for pg, l in i5_lines:
            if t[:15] in l["compact"] or (pg != lid[0] and any(
                    w in l["compact"] for w in (t[-12:], t[20:32]))):
                print(f"  start p{pg} top {l['top']:.1f}: {l['compact']!r}")
        rt = L["row_txt"]
        for r in (home, c.row):
            print(f"  row {r}:", [m[:30] for _o, m in rt.get(r, [])])
        print("  other_print:", L["other_print"](c, home, lid), "printed_apart:", L["printed_apart"](c, lid, t))
        # C19's walk, printed step by step, over EVERY page
        raw = str(c.value).split()
        toks = [FI.norm(q) for q in raw] if len(raw) > 1 else list(FI.norm(raw[0]))
        on_line = {id(w) for w in ln["words"]}
        for pg in sorted({p for p, _l in i5_lines}):
            wsx = [w for p, l in i5_lines if p == pg for w in l["words"] if id(w) not in on_line]
            for w0 in wsx:
                if FI.norm(w0["text"]) != toks[0]:
                    continue
                at, n = w0, 1
                for q in toks[1:]:
                    nxt = [w for w in wsx if FI.norm(w["text"]) == q]
                    if not nxt:
                        break
                    b = min(nxt, key=lambda w: abs(w["x0"] - at["x1"]) + 3 * abs(w["top"] - at["top"]))
                    h = max(at["bottom"] - at["top"], b["bottom"] - b["top"], 1.0)
                    dy = max(at["top"], b["top"]) - min(at["bottom"], b["bottom"])
                    dx = max(at["x0"], b["x0"]) - min(at["x1"], b["x1"])
                    if not (dy <= 0.8 * h and (dx <= h or b["top"] > at["top"] + 0.4 * h and dx <= 8 * h)):
                        print(f"    walk p{pg} x{w0['x0']:.0f} top {w0['top']:.1f}: stops at {q!r} "
                              f"(after {at['text']!r} x{at['x1']:.0f} top {at['top']:.1f}; next x{b['x0']:.0f} top {b['top']:.1f})")
                        break
                    at, n = b, n + 1
                else:
                    print(f"    walk p{pg} x{w0['x0']:.0f} top {w0['top']:.1f}: WHOLE ({n} words)")
        for o in L["mapped"][lid]:
            print(f"    tied cell {o.coordinate}: {str(o.value)[:90]!r}")
        print("  sheet cells equal:", [o.coordinate for cs0 in rt.values() for o, m in cs0 if m == t])
    return orig(d, k, s, n)


FI._ex = ex
F.check_file([Path(a.source)], Path(a.workbook), a.kind)
