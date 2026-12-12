r"""RUN T21 7B (run 102): one-off - with the panel switches and NESTED_GAP_PANELS
ON, build the matching DEV documents (Organized) and print, for every
`_level_rows` call of two panels, each panel's (own row, y of its first word,
first cell text) and the band row each own row gets. Also prints every
nested `_place_with_panels` result's (row, col, text).

    backend\.venv\Scripts\python.exe tools\t21_r102_level_trace.py REGEX OUT_DIR [NESTED=1]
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

nested = len(sys.argv) <= 3 or sys.argv[3] != "0"
for n in ("OUTER_REACH", "GAP_FIGURE_OWN_LINE", "PANEL_COUNTED_IDS", "PANEL_PROSE_TAIL"):
    setattr(S, n, True)
S.NESTED_GAP_PANELS = nested
LOG = sys.__stdout__
orig_lr = S._level_rows
orig_pw = S._place_with_panels


def level_rows(panels, by_word):
    out = orig_lr(panels, by_word)
    if len(panels) == 2:
        print("== level_rows", file=LOG)
        for k, cells in enumerate(panels):
            m = out[id(cells)]
            rows = {}
            for c in cells:
                rows.setdefault(c["row"], []).append(c)
            for r in sorted(rows):
                cs = sorted(rows[r], key=lambda c: c["col"])
                ys = [by_word[i]["bottom"] for c in cs for i in (c.get("word_ids") or [])[:1]
                      if i in by_word]
                txt = " | ".join(str(c.get("text") or c.get("value"))[:28] for c in cs)
                print(f"  P{k} own {r:3d} -> {m.get(r)!s:>4} y={min(ys) if ys else None!s:>7.7} {txt[:90]}",
                      file=LOG)
    return out


def place_with_panels(page, bands, *a, **k):
    out = orig_pw(page, bands, *a, **k)
    find = sys.argv[4] if len(sys.argv) > 4 else None
    if find:
        hit = [(c["row"], c["col"], c.get("colspan"), c.get("kind")) for c in out["cells"]
               if find in str(c.get("text") or c.get("value"))]
        print(f"== FIND depth={k.get('depth', 0)} page={page.get('page')} {find!r}: {hit}", file=LOG)
    if k.get("depth", 0):
        print(f"== nested place_with_panels depth={k['depth']} -> {len(out['cells'])} cells, "
              f"excluded {len(out['excluded'])}", file=LOG)
        for c in sorted(out["cells"], key=lambda c: (c["row"], c["col"])):
            print(f"   r{c['row']:3d} c{c['col']:2d} {str(c.get('text') or c.get('value'))[:60]}", file=LOG)
        for e in out["excluded"]:
            print(f"   EXCL {e.get('reason')} {e.get('word_ids', [])[:4]} {e.get('line_id')}", file=LOG)
    return out


def watch(name, mod=S):
    f = getattr(mod, name)

    def g(cells, *a, **k):
        r = f(cells, *a, **k)
        find = sys.argv[4] if len(sys.argv) > 4 else None
        if find:
            hit = [(c["row"], c["col"]) for c in cells if find in str(c.get("text") or c.get("value"))]
            if hit and name.startswith("_no_two"):
                print("   row:", [(c["col"], c.get("colspan"), str(c.get("value"))[:20]) for c in cells
                                  if c["row"] == hit[0][0]], file=LOG)
            print(f"   after {name}: {hit}" + (f" -> {list(r)[:3]}" if name.startswith("_no_two") else ""),
                  file=LOG)
        return r
    setattr(mod, name, g)


import broken_figures as _BR  # noqa: E402
import title_lines as _TL  # noqa: E402
watch("join", _BR)
watch("join", _TL)
watch("_page_grid")
for _n in ("_fold_card_records", "_pack_header_block", "_pack_form_page", "_snap_totals",
           "_snap_periods", "_two_sides", "_amount_levels", "_derive_headers",
           "_no_two_cells_in_one_place"):
    watch(_n)
from app.services import excel_organized as EO, excel_align as EA, excel_fit as EF  # noqa: E402
import checkboxes as CB  # noqa: E402


def ws_watch(mod, name):
    f = getattr(mod, name)

    def g(*a, **k):
        find = sys.argv[4] if len(sys.argv) > 4 else None
        if find and name == "tidy_cells":
            print("   writer before tidy:", [(c["row"], c["col"]) for c in a[0]
                                              if find in str(c.get("value"))], file=LOG)
        r = f(*a, **k)
        find = sys.argv[4] if len(sys.argv) > 4 else None
        if find:
            if name == "tidy_cells":
                hit = [(c["row"], c["col"]) for c in r if find in str(c.get("value"))]
            else:
                ws = a[0]
                hit = [c.coordinate for row in ws.iter_rows() for c in row
                       if c.value is not None and find in str(c.value)]
            print(f"   writer after {name}: {hit}", file=LOG)
        return r
    setattr(mod, name, g)


ws_watch(CB, "tidy_cells")
ws_watch(EA, "normalise")
ws_watch(EO, "_separate_touching")
ws_watch(EO, "_fit")
ws_watch(EF, "finish")
S._level_rows = level_rows
S._place_with_panels = place_with_panels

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
