r"""RUN T21 7B (run 96, one-off): what `structure_engine._gap_bands` and the
other band finders return on each page of the matching DEV documents, with
engine switches set in this process only.

    python tools\t21_r96_gap_ret.py --match fidelity_brokerage [--set structure_engine.X=True]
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
ap.add_argument("--set", action="append", default=[])
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
add_legend, structure_result, _ign = B._boot()
import structure_engine as SE  # noqa: E402

for s in a.set:
    name, val = s.split("=", 1)
    mod, attr = name.rsplit(".", 1)
    setattr(importlib.import_module(mod), attr, val.strip() == "True")
_gap, _pan, _grid, _within = SE._gap_bands, SE._panel_bands, SE._grid_bands, SE._bands_within
seen = {}


def desc(bands):
    return [[(round(q["x0"]), round(q["x1"]), round(q["top"]), round(q["bottom"]), len(q["word_ids"]))
             for q in b] for b in bands or []]


def gap(page, furniture=()):
    r = _gap(page, furniture)
    seen.setdefault(page["page"], {})["gap"] = desc(r)
    return r


def pan(page, *k, **kw):
    r = _pan(page, *k, **kw)
    seen.setdefault(page["page"], {})["panel"] = desc(r)
    return r


def grid(page, *k, **kw):
    r = _grid(page, *k, **kw)
    seen.setdefault(page["page"], {})["grid"] = desc(r)
    return r


def within(bands, panels):
    r = _within(bands, panels)
    seen.setdefault("within", []).append(r)
    return r


_pwp = SE._place_with_panels


def pwp(page, bands, *k, **kw):
    """each panel alone, as `_place_with_panels` lays it: the words it misses"""
    by_word = {w["id"]: w for w in page["words"]}
    for bi, band in enumerate(bands):
        for pi, p in enumerate(band):
            sub = SE._sub_page(page, [by_word[i] for i in p["word_ids"] if i in by_word], f"b{bi}x{pi}",
                               keep_removed=False)
            got = SE.place_page(sub, SE.G.fallback_plan(sub, None, known_furniture=set()), k[0], [])
            placed = {i for c in got["cells"] for i in c.get("word_ids") or []}
            by_l = {ln["id"]: ln for ln in sub["lines"]}
            for e in got["excluded"]:
                placed.update(e.get("word_ids") or (by_l.get(e.get("line_id")) or {}).get("word_ids") or [])
            miss = [by_word[i] for i in p["word_ids"] if i not in placed and str(by_word[i]["text"]).strip()]
            print(f"  page {page['page']} band {bi} panel {pi}: {len(p['word_ids'])} words, missed {len(miss)}:",
                  [(w["text"], round(w["x0"]), round(w["top"])) for w in miss[:12]])
            for w in miss[:3]:
                near = [c for c in got["cells"] if any(
                    abs(by_word[i]["top"] - w["top"]) < 4 for i in c.get("word_ids") or [] if i in by_word)]
                print("    cells level with it:", [(c["row"], c["col"], c.get("text") or c.get("value"),
                                                     c.get("kind")) for c in near])
                sl = [ln for ln in sub["lines"] if w["id"] in ln["word_ids"]]
                print("    its line:", [(ln["id"], " ".join(by_word[i]["text"] for i in ln["word_ids"])) for ln in sl])
    in_panel = {i for band in bands for p in band for i in p["word_ids"]}
    main = SE._sub_page(page, [w for w in page["words"] if w["id"] not in in_panel], "m", keep_lines=page["lines"])
    order, prev_tables, prev_fb, known, strip, header_keys, plan = k
    import copy
    mplan = SE.G.fallback_plan(main, None, known_furniture=known)
    if strip:
        mplan = SE._strip_furniture_from_plan(mplan, main, strip, set(header_keys))
    placed = SE.place_page(main, mplan, order, copy.deepcopy(prev_tables))
    whole = SE.place_page(page, plan, order, copy.deepcopy(prev_tables))

    def left(pl, lines):
        ids = set()
        for e in pl["excluded"]:
            ids.update(e.get("word_ids") or [])
            if e.get("word_id"):
                ids.add(e["word_id"])
            if e.get("line_id"):
                ln = next((x for x in lines if x["id"] == e["line_id"]), None)
                ids.update(ln["word_ids"] if ln else [])
        return ids
    extra = left(placed, main["lines"]) - left(whole, page["lines"])
    print(f"  main sub-page leaves out {len(extra)} more:",
          " ".join(by_word[i]["text"] for i in sorted(extra, key=lambda i: (by_word[i]["top"], by_word[i]["x0"])))[:400])
    for e in placed["excluded"]:
        ids = set(e.get("word_ids") or []) | ({e["word_id"]} if e.get("word_id") else set())
        if e.get("line_id"):
            ln = next((x for x in main["lines"] if x["id"] == e["line_id"]), None)
            ids |= set(ln["word_ids"] if ln else [])
        if ids & extra:
            print("    excluded as", {kk: v for kk, v in e.items() if kk not in ("word_ids",)})
            ln = next((x for x in page["lines"] if set(x["word_ids"]) & extra), None)
            prev = [x for x in page["lines"] if ln and x["bottom"] < ln["top"] + 1 and x["top"] > ln["top"] - 25]
            for x in prev + [ln]:
                ws = set(x["word_ids"])
                print(f"    line {x['id']} y{x['top']:.0f}: {' '.join(by_word[i]['text'] for i in x['word_ids'])[:90]}")
                for nm, pl in (("whole", whole), ("main", placed)):
                    cs = [(c["row"], c["col"], (c.get("text") or c.get("value") or "")[:60]) for c in pl["cells"]
                          if ws & set(c.get("word_ids") or [])]
                    print(f"      {nm}: {cs}")
    return _pwp(page, bands, *k, **kw)


SE._gap_bands, SE._panel_bands, SE._grid_bands, SE._bands_within = gap, pan, grid, within
SE._place_with_panels = pwp
split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
for rel in dev:
    p = B.resolve(rel)
    if re.search(a.match, B.key_of(p)):
        seen.clear()
        structure_result([(p.name, None, str(p))], renderer="regular")
        print(p.name)
        for k, v in seen.items():
            print(" ", k, v)
