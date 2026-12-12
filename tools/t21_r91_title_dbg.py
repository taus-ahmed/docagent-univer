r"""RUN T21 7B (run 91, one-off): what `level_rows` sees on one DEV document's
pages - region kinds and, per sheet row, the region and text of each cell.

    python tools\t21_r91_title_dbg.py --match irs_1099int_mod12 --find "Interest Income"
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import t20_dev_build as B  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--match", required=True)
ap.add_argument("--find", default="")
ap.add_argument("--rows", type=int, default=16)
ap.add_argument("--on", action="store_true")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
add_legend, structure_result, _ign = B._boot()
import level_rows as LR  # noqa: E402

orig = LR.join_level_rows


def spy(page, cells, regions, gut):
    if a.find and not any(a.find in str(c.get("text")) for c in cells):
        return orig(page, cells, regions, gut)
    kinds = {r.get("id"): r.get("kind") for r in regions}
    print("page", page.get("page"), "regions", kinds)
    for r in sorted({c["row"] for c in cells})[: a.rows]:
        print(" r", r, [(c["col"], kinds.get(c.get("_rid")), c.get("_rid"), str(c.get("text"))[:24],
                        len(c.get("word_ids") or [])) for c in cells if c["row"] == r])
    n = orig(page, cells, regions, gut)
    print(" joined", n)
    return n


LR.join_level_rows = spy
if a.on:
    LR.TITLE_BESIDE_FORM = True
import structure_engine as SE  # noqa: E402

for _name in ("_page_grid", "_fold_card_records", "_pack_header_block", "_pack_form_page",
              "_snap_totals", "_snap_periods", "_two_sides", "_amount_levels", "_derive_headers",
              "_no_two_cells_in_one_place"):
    _f = getattr(SE, _name)

    def _wrap(*args, _f=_f, _name=_name, **kw):
        res = _f(*args, **kw)
        cells = res if _name == "_page_grid" else args[0]
        try:
            hit = [(c.get("row"), c.get("col"), c.get("span")) for c in cells
                   if a.find and a.find in str(c.get("text"))]
        except Exception:
            hit = "?"
        try:
            width = max(int(c.get("col") or 0) + int(c.get("span") or 1) for c in cells)
        except Exception:
            width = "?"
        print("  after", _name, hit, "width", width)
        return res
    setattr(SE, _name, _wrap)
split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
for rel in dev:
    p = B.resolve(rel)
    if re.search(a.match, B.key_of(p)):
        structure_result([(p.name, None, str(p))], renderer="regular")
