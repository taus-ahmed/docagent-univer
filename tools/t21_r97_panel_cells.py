r"""RUN T21 7B (run 97, one-off): the cells each gap panel's own layout gives
(`_place_with_panels` -> `place_page` on the panel's sub-page), with engine
switches set in this process only. Prints cells whose text matches --grep,
plus every cell on the same panel rows.

    python tools\t21_r97_panel_cells.py --match fidelity_brokerage --grep "Year-to|Foreign" ^
        --set structure_engine.GAP_FIGURE_OWN_LINE=True ...
"""
import argparse
import importlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import t20_dev_build as B  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--match", required=True)
ap.add_argument("--grep", required=True)
ap.add_argument("--set", action="append", default=[])
ap.add_argument("--lines", action="store_true")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
add_legend, structure_result, _ign = B._boot()
import structure_engine as SE  # noqa: E402

for s in a.set:
    name, val = s.split("=", 1)
    mod, attr = name.rsplit(".", 1)
    setattr(importlib.import_module(mod), attr, val.strip() == "True")

_pp = SE.place_page


def pp(page, *k, **kw):
    got = _pp(page, *k, **kw)
    tags = {re.sub(r"l\d+$", "", str(ln["id"]))[len(f"p{page.get('page')}"):] for ln in page.get("lines") or []}
    pid = f"{page.get('page')}:" + ",".join(sorted(t for t in tags if re.fullmatch(r"b\d+x\d+", t)))
    if not pid.endswith(":"):              # a panel's sub-page
        by_word = {w["id"]: w for w in page["words"]}
        hit = [c for c in got["cells"] if re.search(a.grep, str(c.get("text") or c.get("value") or ""))]
        rows = {c["row"] for c in hit}
        if rows:
            print(f"panel {pid}: width {max(c['col'] for c in got['cells']) + 1}")
        for c in sorted((c for c in got["cells"] if c["row"] in rows), key=lambda c: (c["row"], c["col"])):
            ws = [by_word[i] for i in c.get("word_ids") or [] if i in by_word]
            box = (round(min(w["x0"] for w in ws)), round(max(w["x1"] for w in ws)),
                   round(min(w["top"] for w in ws), 1), round(max(w["bottom"] for w in ws), 1)) if ws else None
            reg = next((r for r in got.get("regions") or [] if r.get("id") == c.get("_rid")), {})
            print(f"  r{c['row']} c{c['col']} {c.get('kind')} {str(c.get('text') or c.get('value'))[:50]!r} box={box}"
                  f" region={reg.get('kind')}:{reg.get('id')} words={[by_word[i]['text'] for i in c.get('word_ids') or [] if i in by_word][:6]}")
        if rows and a.lines:
            for ln in page["lines"]:
                if any(re.search(a.grep, by_word[i]["text"]) for i in ln["word_ids"] if i in by_word):
                    print("   line", ln["id"], [(by_word[i]["text"], round(by_word[i]["x0"]), round(by_word[i]["top"], 1))
                                             for i in ln["word_ids"]][:12])
    return got


SE.place_page = pp
split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
for rel in dev:
    p = B.resolve(rel)
    if re.search(a.match, B.key_of(p)):
        structure_result([(p.name, None, str(p))], renderer="regular")
        print(p.name)
