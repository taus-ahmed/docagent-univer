r"""RUN T21 7B (run 103): one-off - with the panel switches (and NESTED_GAP_PANELS
unless the 3rd argument is 0) ON, build the matching DEV documents (Organized)
and print (1) every `_outer_figures` call that moves a cell, (2) the cells of
every NESTED panel's own layout (`_place_panel` at depth >= 1) with their
printed x span and region.

    backend\.venv\Scripts\python.exe tools\t21_r103_outer_trace.py REGEX OUT_DIR [NESTED=1]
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

LOG = sys.__stdout__
nested = len(sys.argv) <= 3 or sys.argv[3] != "0"
for n in ("OUTER_REACH", "GAP_FIGURE_OWN_LINE", "PANEL_COUNTED_IDS", "PANEL_PROSE_TAIL"):
    setattr(S, n, True)
S.NESTED_GAP_PANELS = nested
orig = S._outer_figures


def traced(cells, by_word):
    before = {id(c): c["col"] for c in cells}
    n = orig(cells, by_word)
    if n:
        print(f"== _outer_figures moved {n}", file=LOG)
        for c in cells:
            if c["col"] != before[id(c)]:
                ws = [by_word[i] for i in c.get("word_ids") or [] if i in by_word]
                x1 = max((w["x1"] for w in ws), default=None)
                print(f"   r{c['row']:3d} {before[id(c)]} -> {c['col']} x1={x1} {c.get('text')!r}", file=LOG)
    return n


S._outer_figures = traced
orig_pp = S._place_panel


def traced_pp(sub, p, order, depth):
    got = orig_pp(sub, p, order, depth)
    if depth >= 1:
        bw = {w["id"]: w for w in sub["words"]}
        print(f"== _place_panel depth={depth} cells={len(got['cells'])}", file=LOG)
        for c in sorted(got["cells"], key=lambda c: (c["row"], c["col"])):
            ws = [bw[i] for i in c.get("word_ids") or [] if i in bw]
            x0 = min((w["x0"] for w in ws), default=0)
            x1 = max((w["x1"] for w in ws), default=0)
            print(f"   r{c['row']:3d} c{c['col']} [{x0:.0f}-{x1:.0f}] {c.get('_rk')}:{c.get('_rid')}"
                  f" {str(c.get('text'))[:40]!r}", file=LOG)
    return got


S._place_panel = traced_pp
split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
for rel in dev:
    if not re.search(sys.argv[1], rel):
        continue
    print("#####", rel, file=LOG)
    p = B.resolve(rel)
    x = out / f"{B.key_of(p)}.regular.xlsx"
    print(x.name, B.build_one({"rel": rel, "rend": "regular", "xlsx": str(x)}), file=LOG)
