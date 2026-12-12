r"""RUN T21 7B (run 96, one-off; run 95 + the later tests): why `structure_engine._gap_bands` finds no
white-gap panels on one page - for each candidate left edge x in the middle
of the page, each height run, the first test it fails.

    python tools\t21_r95_gap_why.py --match fidelity_brokerage --page 2 [--x 200-430]
"""
import argparse
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import t20_dev_build as B  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--match", required=True)
ap.add_argument("--page", type=int, required=True)
ap.add_argument("--x", default="")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
add_legend, structure_result, _ign = B._boot()
import structure_engine as SE  # noqa: E402

xr = tuple(map(float, a.x.split("-"))) if a.x else None
_orig = SE._gap_bands


def named(p, q, tol):
    import printed_rows as PR

    def lines_of(ws):
        out = []
        for y in sorted(w["bottom"] for w in ws):
            if not out or y - out[-1] > 3:
                out.append(y)
        return out
    said = [w for w in q if any(ch.isalpha() for ch in str(w["text"]))]
    own = [w for w in p if any(ch.isalpha() for ch in str(w["text"]))]
    for y in lines_of(p):
        ln = [w for w in p if abs(w["bottom"] - y) <= 3]
        if any(ch.isdigit() for w in ln for ch in str(w["text"])) and not any(
                ch.isalpha() for w in ln for ch in str(w["text"])):
            beside = [w["text"] for w in said if PR.same_line(w, ln[0])]
            above = any(w["bottom"] <= ln[0]["top"] + tol for w in own)
            if beside or not above:
                return f"{[w['text'] for w in ln]} y{y:.0f} beside {beside[:3]} above {above}"
    return None


def why(page, furniture=()):
    if page.get("page") != a.page:
        return _orig(page, furniture)
    off = {i for ln in page.get("lines") or [] if ln["id"] in furniture for i in ln["word_ids"]}
    words = [w for w in page.get("words") or [] if str(w.get("text", "")).strip() and w["id"] not in off]
    gap = max(SE.G.gutter(page), 8.0)
    x_lo, x_hi = min(w["x0"] for w in words), max(w["x1"] for w in words)
    print(f"words {len(words)} gap {gap:.1f} x {x_lo:.0f}-{x_hi:.0f} ocr {bool(page.get('ocr'))}")
    rules = [tuple(map(float, e[:3])) for e in (page.get("edges") or {}).get("h") or []]
    for b in page.get("boxes") or []:
        rules += [(float(b["x0"]), float(b["x1"]), float(b[k])) for k in ("top", "bottom")]
    tol = max(1.5, 0.2 * statistics.median([float(w.get("size") or (w["bottom"] - w["top"])) for w in words]))

    def lines_of(ws):
        out = []
        for y in sorted(w["bottom"] for w in ws):
            if not out or y - out[-1] > 3:
                out.append(y)
        return out

    def uneven(p, q):
        q = [y for y in q if p[0] - 20 <= y <= p[-1] + 20] or q
        near = [min((z - y for z in q), key=abs) for y in p if q[0] - 20 <= y <= q[-1] + 20]
        if len(near) < SE.GAP_PANEL_LINES:
            return False, len(near), 0
        tilt = statistics.median(near)
        k = sum(1 for d in near if abs(d - tilt) > tol)
        return 2 * k >= len(near), len(near), k
    for x in sorted({round(w["x0"], 1) for w in words}):
        if not x_lo + 0.2 * (x_hi - x_lo) <= x <= x_hi - 0.2 * (x_hi - x_lo):
            continue
        if xr and not xr[0] <= x <= xr[1]:
            continue
        cross = sorted([(w["top"], w["bottom"]) for w in words if w["x0"] < x - 0.5 and w["x1"] > x - gap]
                       + [(y, y) for x0, x1, y in rules if x0 < x - gap and x1 > x])
        edges = [0.0] + [v for t in cross for v in t] + [1e9]
        runs = []
        for top, bot in zip(edges[::2], edges[1::2]):
            inside = [w for w in words if w["top"] >= top - 1 and w["bottom"] <= bot + 1]
            left = [w for w in inside if w["x1"] <= x - gap]
            right = [w for w in inside if w["x0"] >= x - 0.5]
            if len(left) + len(right) < 20:
                continue
            if not left or not right:
                runs.append(f"[{top:.0f}-{bot:.0f}] one side empty")
                continue
            start = max(min(w["top"] for w in left), min(w["top"] for w in right)) - 2
            left = [w for w in left if w["top"] >= start]
            right = [w for w in right if w["top"] >= start]
            la, lb = lines_of(left), lines_of(right)
            u1, u2 = uneven(la, lb), uneven(lb, la)
            extra = ""
            if u1[0] and u2[0] and min(len(la), len(lb)) >= SE.GAP_PANEL_LINES:
                al = [sum(any(ch.isalpha() for ch in str(w["text"])) for w in ws) for ws in (left, right)]
                extra = f" alpha {al} named L->R {named(left, right, tol)} R->L {named(right, left, tol)}"
            runs.append(f"[{top:.0f}-{bot:.0f}] lines {len(la)}/{len(lb)} uneven L{u1} R{u2}{extra}")
        if runs:
            crossers = [w["text"] for w in words if w["x0"] < x - 0.5 and w["x1"] > x - gap][:6]
            print(f"x {x}: crossing {crossers} | " + "; ".join(runs[:3]))
    return _orig(page, furniture)


SE._gap_bands = why
split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
for rel in dev:
    p = B.resolve(rel)
    if re.search(a.match, B.key_of(p)):
        structure_result([(p.name, None, str(p))], renderer="regular")
