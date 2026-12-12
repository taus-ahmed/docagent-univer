r"""RUN T21 7B (run 101): one-off - for the matching DEV documents (the five
run 96-97 panel switches ON), every `fallback_plan` call whose page holds a
line containing TEXT: the page's blocks, and for each line its top/bottom,
x0, features (segs, digits, n_amounts, head, pair, prose) and whether
`starts_table` / `is_row_line` / `is_header_line` hold; then the regions
the plan returns (kind and first line).

    backend\.venv\Scripts\python.exe tools\t21_r101_block_trace.py REGEX TEXT OUT_DIR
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
import structure_geometry as G  # noqa: E402

for n in ("OUTER_REACH", "GAP_FIGURE_OWN_LINE", "PANEL_COUNTED_IDS", "PANEL_PROSE_TAIL"):
    setattr(S, n, True)
LOG = sys.__stdout__
NEEDLE = sys.argv[2]


def txt(page, ln):
    return " ".join(w["text"] for w in G._words_of(page, ln))


orig = G.fallback_plan


def fallback_plan(page, prev_table=None, known_furniture=None):
    hit = any(NEEDLE in txt(page, ln) for ln in page["lines"])
    out = orig(page, prev_table, known_furniture)
    if not hit:
        return out
    gut = G.gutter(page)
    print(f"== fallback_plan page={page.get('page')} lines={len(page['lines'])} "
          f"gut={gut:.1f} pitch={G.pitch(page['lines']):.1f}", file=LOG)
    for bi, blk in enumerate(G.blocks(page)):
        fs = [G.features(page, ln, gut) for ln in blk]
        G.mark_figure_heads(blk, fs)
        G.mark_grid_rows(blk, fs)
        print(f" -- block {bi}", file=LOG)
        for i, (ln, f) in enumerate(zip(blk, fs)):
            st = G.starts_table(page, blk, fs, i, gut)
            print(f"   t={ln['top']:.1f} b={ln['bottom']:.1f} x0={ln['x0']:.0f} "
                  f"segs={len(f['segs'])} dig={int(bool(f['digits']))} amt={f['n_amounts']} "
                  f"head={int(bool(f.get('head')))} pair={int(bool(f['pair']))} "
                  f"prose={int(bool(f['prose']))} H={int(G.is_header_line(f))} "
                  f"R={int(G.is_row_line(f))} ST={int(st)} | {txt(page, ln)[:70]}", file=LOG)
    by = {ln["id"]: ln for ln in page["lines"]}
    for r in out["regions"]:
        ids = r.get("line_ids") or []
        first = txt(page, by[ids[0]])[:40] if ids and ids[0] in by else ""
        last = txt(page, by[ids[-1]])[:40] if ids and ids[-1] in by else ""
        print(f"   region {r['id']} {r['kind']} n={len(ids)} first={first!r} last={last!r}",
              file=LOG)
    return out


G.fallback_plan = fallback_plan
S.G.fallback_plan = fallback_plan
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
