r"""RUN T21 7B (run 101): one-off - `_gap_bands`' tests for ONE candidate x on
every gap panel of the matching DEV documents (panel switches + NESTED ON):
per run between crossings, the lines each side, uneven both ways, letters
each side, named_across both ways. A copy of the function's body with
prints; the engine is not changed.

    backend\.venv\Scripts\python.exe tools\t21_r101_gap_why.py REGEX OUT_DIR X
"""
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import t20_dev_build as B  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
B._boot()
import structure_engine as S  # noqa: E402
import printed_rows as PR  # noqa: E402

for n in ("OUTER_REACH", "GAP_FIGURE_OWN_LINE", "PANEL_COUNTED_IDS", "PANEL_PROSE_TAIL",
          "NESTED_GAP_PANELS"):
    setattr(S, n, True)
LOG = sys.__stdout__
X = float(sys.argv[3])
orig_pp = S._place_panel


def alpha(w):
    return any(ch.isalpha() for ch in str(w["text"]))


def why(page):
    G = S.G
    words = [w for w in page.get("words") or [] if str(w.get("text", "")).strip()]
    gap = max(G.gutter(page), 8.0)
    tol = max(1.5, 0.2 * statistics.median(
        [float(w.get("size") or (w["bottom"] - w["top"])) for w in words]))

    def lines_of(ws):
        out = []
        for y in sorted(w["bottom"] for w in ws):
            if not out or y - out[-1] > 3:
                out.append(y)
        return out

    def uneven(p, q):
        if not p or not q:
            return "empty"
        q = [y for y in q if p[0] - 20 <= y <= p[-1] + 20] or q
        near = [min((z - y for z in q), key=abs) for y in p if q[0] - 20 <= y <= q[-1] + 20]
        if len(near) < S.GAP_PANEL_LINES:
            return "near %d < lines" % len(near)
        tilt = statistics.median(near)
        n = sum(1 for d in near if abs(d - tilt) > tol)
        return "%d/%d uneven -> %s" % (n, len(near), 2 * n >= len(near))

    def named_across(p, q):
        said = [w for w in q if alpha(w)]
        own = [w for w in p if alpha(w)]
        for y in lines_of(p):
            ln = [w for w in p if abs(w["bottom"] - y) <= 3]
            if any(ch.isdigit() for w in ln for ch in str(w["text"])) and not any(alpha(w) for w in ln):
                if any(PR.same_line(w, x) for w in own for x in ln):
                    continue
                if any(PR.same_line(w, ln[0]) for w in said) or not any(
                        w["bottom"] <= ln[0]["top"] + tol for w in own):
                    return [w["text"] for w in ln]
        return None
    rules = [tuple(map(float, e[:3])) for e in (page.get("edges") or {}).get("h") or []]
    for b in page.get("boxes") or []:
        rules += [(float(b["x0"]), float(b["x1"]), float(b[k])) for k in ("top", "bottom")]
    x = min((w["x0"] for w in words if abs(w["x0"] - X) < 1.0), default=X)
    cross = sorted([(w["top"], w["bottom"]) for w in words if w["x0"] < x - 0.5 and w["x1"] > x - gap]
                   + [(y, y) for x0, x1, y in rules if x0 < x - gap and x1 > x])
    edges = [0.0] + [v for t in cross for v in t] + [1e9]
    for top, bot in zip(edges[::2], edges[1::2]):
        inside = [w for w in words if w["top"] >= top - 1 and w["bottom"] <= bot + 1]
        left = [w for w in inside if w["x1"] <= x - gap]
        right = [w for w in inside if w["x0"] >= x - 0.5]
        if not left or not right:
            continue
        start = max(min(w["top"] for w in left), min(w["top"] for w in right)) - 2
        left = [w for w in left if w["top"] >= start]
        right = [w for w in right if w["top"] >= start]
        a, b = lines_of(left), lines_of(right)
        print("   run %.0f-%.0f start %.0f: lines L%d R%d uneven LR %s RL %s letters L%d R%d "
              "named L->R %s R->L %s" % (
                  top, bot, start, len(a), len(b), uneven(a, b), uneven(b, a),
                  sum(map(alpha, left)), sum(map(alpha, right)),
                  named_across(left, right), named_across(right, left)), file=LOG)


def place_panel(sub, p, order, depth):
    print("== panel depth=%d words=%d" % (depth, len(sub["words"])), file=LOG)
    try:
        why(sub)
    except Exception:
        import traceback
        traceback.print_exc(file=LOG)
    return orig_pp(sub, p, order, depth)


S._place_panel = place_panel
split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
for rel in dev:
    if not re.search(sys.argv[1], rel):
        continue
    p = B.resolve(rel)
    print(rel, flush=True)
    print(B.build_one({"rel": rel, "rend": "regular",
                       "xlsx": str(out / ("%s.regular.xlsx" % B.key_of(p)))}), flush=True)
