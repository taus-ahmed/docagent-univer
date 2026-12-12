r"""RUN T21 7B (run 101): one-off - with the panel switches and NESTED_GAP_PANELS
ON, for every gap panel of the matching DEV documents: its word count and
x range, and what `_gap_bands` says about its own words (the band's panels,
or for the best candidate x why it was refused).

    backend\.venv\Scripts\python.exe tools\t21_r101_nested_dbg.py REGEX OUT_DIR
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import t20_dev_build as B  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
B._boot()
import structure_engine as S  # noqa: E402

for n in ("OUTER_REACH", "GAP_FIGURE_OWN_LINE", "PANEL_COUNTED_IDS", "PANEL_PROSE_TAIL",
          "NESTED_GAP_PANELS"):
    setattr(S, n, True)
LOG = sys.__stdout__
orig_pp = S._place_panel
orig_gb = S._gap_bands
orig_pw = S._place_with_panels


def place_panel(sub, p, order, depth):
    ws = [w for w in sub["words"] if str(w.get("text", "")).strip()]
    print(f"== panel depth={depth} gap={p.get('_gap')} words={len(ws)} "
          f"x={min(w['x0'] for w in ws):.0f}-{max(w['x1'] for w in ws):.0f} "
          f"y={min(w['top'] for w in ws):.0f}-{max(w['bottom'] for w in ws):.0f}", file=LOG)
    inner = orig_gb(sub, one_way=True)
    if len(sys.argv) > 3:
        x = float(sys.argv[3])
        gap = max(S.G.gutter(sub), 8.0)
        cw = [(w["text"], round(w["x0"]), round(w["x1"]), round(w["top"])) for w in ws
              if w["x0"] < x - 0.5 and w["x1"] > x - gap]
        rules = [tuple(map(float, e[:3])) for e in (sub.get("edges") or {}).get("h") or []]
        for b in sub.get("boxes") or []:
            rules += [(float(b["x0"]), float(b["x1"]), float(b[k])) for k in ("top", "bottom")]
        cr = sorted(round(y) for x0, x1, y in rules if x0 < x - gap and x1 > x)
        print(f"   at x={x}: gap={gap} crossing words {cw[:12]} rules y {cr[:30]}", file=LOG)
        L = [w for w in ws if w["x1"] <= x - gap]
        R = [w for w in ws if w["x0"] >= x - 0.5]
        print(f"   left {len(L)} words, right {len(R)}", file=LOG)
    print("   inner bands:", [[(round(q["x0"]), round(q["x1"]), len(q["word_ids"])) for q in b]
                              for b in inner], file=LOG)
    out = orig_pp(sub, p, order, depth)
    print(f"   -> {len(out['cells'])} cells, excluded {len(out['excluded'])}", file=LOG)
    return out


def place_with_panels(page, bands, *a, **k):
    out = orig_pw(page, bands, *a, **k)
    print(f"   place_with_panels depth={k.get('depth', 0)} -> {len(out['cells'])} cells", file=LOG)
    return out


S._place_panel = place_panel
S._place_with_panels = place_with_panels
split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
for rel in dev:
    if not re.search(sys.argv[1], rel):
        continue
    p = B.resolve(rel)
    print(rel, flush=True)
    x = out / f"{B.key_of(p)}.regular.xlsx"
    print(B.build_one({"rel": rel, "rend": "regular", "xlsx": str(x)}), flush=True)
