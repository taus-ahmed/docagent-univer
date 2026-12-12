r"""RUN T21 7B (run 95, one-off): per page of one DEV document, what the
Organized panel finders return (`_panel_bands`, `_grid_bands`, `_gap_bands`)
and whether the page is placed with panels.

    python tools\t21_r95_panels_dbg.py --match fidelity_brokerage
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
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
add_legend, structure_result, _ign = B._boot()
import structure_engine as SE  # noqa: E402


def _show(bands):
    return [[(round(p["x0"]), round(p["x1"]), round(p["top"]), round(p["bottom"]), len(p.get("word_ids") or []))
             for p in b] for b in bands]


for _name in ("_panel_bands", "_grid_bands", "_gap_bands"):
    _f = getattr(SE, _name)

    def _wrap(page, *args, _f=_f, _name=_name, **kw):
        res = _f(page, *args, **kw)
        print(f"page {page.get('page')} {_name}: {_show(res) if res else res}")
        return res
    setattr(SE, _name, _wrap)
_pw = SE._place_with_panels


def _pwrap(page, bands, *args, **kw):
    print(f"page {page.get('page')} PLACED WITH PANELS: {len(bands)} band(s)")
    return _pw(page, bands, *args, **kw)


SE._place_with_panels = _pwrap
split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
for rel in dev:
    p = B.resolve(rel)
    if re.search(a.match, B.key_of(p)):
        structure_result([(p.name, None, str(p))], renderer="regular")
