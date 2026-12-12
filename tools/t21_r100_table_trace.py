r"""RUN T21 7B (run 100): one-off - for the matching DEV documents (all five
run 96-97 switches ON), every `_place_table` call whose region's lines hold
TEXT: the region's columns (x0-x1), its lines (page line index + text), and
the `_column_positions` result (sheet column of each table column) for that
call; plus every `_slide_left` call with the row it sees.

    backend\.venv\Scripts\python.exe tools\t21_r100_table_trace.py REGEX TEXT OUT_DIR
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

for n in ("SECTION_SLIDE_LEFT", "OUTER_REACH", "GAP_FIGURE_OWN_LINE",
          "PANEL_COUNTED_IDS", "PANEL_PROSE_TAIL"):
    setattr(S, n, True)
LOG = sys.__stdout__
NEEDLE = sys.argv[2]
STATE = {"on": False}


def txt(ws):
    return " ".join(w["text"] if isinstance(w, dict) else str(w) for w in ws)


orig_pt = S._place_table


def place_table(region, page, lines, row0, order, body, prev_tables):
    texts = [txt(S.G._words_of(page, ln)) for ln in lines]
    hit = any(NEEDLE in t for t in texts)
    STATE["on"] = hit
    if hit:
        print(f"== _place_table row0={row0} kind={region.get('kind')} "
              f"labels={region.get('labels')}", file=LOG)
        print("   cols:", [(round(c['x0']), round(c['x1'])) for c in
                           sorted(region.get('columns') or [], key=lambda c: c['x0'])], file=LOG)
        for ln, t in zip(lines, texts):
            ws = S.G._words_of(page, ln)
            x0 = round(min(w["x0"] for w in ws)) if ws else None
            print(f"   line y={round(ln.get('top', 0))} x0={x0}: {t[:110]}", file=LOG)
    out = orig_pt(region, page, lines, row0, order, body, prev_tables)
    if hit:
        print("   -> cells:", [(c.get("row"), c.get("col"), (c.get("text") or "")[:25])
                               for c in (out[0] if isinstance(out, tuple) else out or [])
                               if isinstance(c, dict)][:60], file=LOG)
    STATE["on"] = False
    return out


orig_cp = S._column_positions


def column_positions(*a):
    r = orig_cp(*a)
    if STATE["on"]:
        print("   _column_positions ->", r, file=LOG)
    return r


orig_sl = S._slide_left


def slide_left(row, ci, fits=None):
    before = {c: txt(v) for c, v in sorted(row.items()) if isinstance(c, int)}
    r = orig_sl(row, ci, fits)
    if STATE["on"]:
        print(f"   slide ci={ci} before={before}", file=LOG)
    return r


S._place_table = place_table
S._column_positions = column_positions
S._slide_left = slide_left
split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
out = Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
for rel in dev:
    if not re.search(sys.argv[1], rel):
        continue
    p = B.resolve(rel)
    print(rel, flush=True)
    x = out / f"{B.key_of(p)}.regular.xlsx"
    print(B.build_one({"rel": rel, "rend": "regular", "xlsx": str(x)}), flush=True)
