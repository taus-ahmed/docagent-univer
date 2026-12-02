"""RUN T14 (AUD): is a layout constant tuned to one document? Move it by
-25% and +25% and list the documents whose output changes, both layouts
(Regular: structure_engine.layout_document; As Printed: as_printed.build).

    backend\\.venv\\Scripts\\python.exe tools\\t14_sensitivity.py OUT.json

A constant whose move changes nothing, or changes many documents of
different kinds, is not fitted to one file; one that changes exactly one
document deserves a look. Perceptions come from the cache (no model, no
key); perception-level constants (rendering thresholds) are not moved here
- they need a perception rebuild per value and are reported from their own
census (tools/t14_not_drawn.py)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

CONSTANTS = [("structure_engine", n) for n in (
    "FORM_EDGE_TOL", "LABEL_STYLE_SIZE_RATIO", "PANEL_MIN_HEIGHT", "PANEL_EDGE_TOL",
    "PANEL_SIDE_MIN_HEIGHT", "PANEL_MIN_ROWS", "FURNITURE_MIN_PAGES")] + [
    ("as_printed", n) for n in ("COPY_MIN_TEXTS", "COPY_MIN_WIDTH", "COPY_MIN_SHARE",
                                "DOUBLE_GAP", "WHITE", "MIN_COL_CHARS")] + [
    ("page_types", "HEAD_WORDS")]


def _sig(obj) -> str:
    return json.dumps(obj, sort_keys=True, default=str)


def run_all(S, AP, percs) -> dict:
    import copy
    out = {}
    for name, perc in percs:
        try:
            rg = S.layout_document(copy.deepcopy(perc))
            rg = [[(c["row"], c["col"], str(c.get("text"))) for c in p] for p in rg.get("pages", [])]
        except Exception as e:
            rg = type(e).__name__
        try:
            ap = AP.build(copy.deepcopy(perc), name)
            # as_printed.build returns {"sheets", "excluded", "flags"}: all of it
            ap = _sig(ap)
        except Exception as e:
            ap = type(e).__name__
        out[name] = (_sig(rg), ap)
    return out


def main(out: Path) -> None:
    import importlib
    import layout_snapshot as LS
    percs = [(n, p) for n, p, e in LS.perceptions() if not e]
    import structure_engine as S
    import as_printed as AP
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else []
    todo = [(m, n) for m, n in CONSTANTS if not only or m in only or n in only]
    mods = {m: importlib.import_module(m) for m, _ in todo}
    base = run_all(S, AP, percs)
    res = []
    for m, n in todo:
        mod = mods[m]
        if not hasattr(mod, n):
            res.append({"constant": f"{m}.{n}", "error": "missing"})
            continue
        v0 = getattr(mod, n)
        row = {"constant": f"{m}.{n}", "value": v0}
        for f in (0.75, 1.25):
            v = type(v0)(round(v0 * f)) if isinstance(v0, int) else v0 * f
            if isinstance(v0, int) and v == v0:
                v = v0 - 1 if f < 1 else v0 + 1
            if n == "WHITE":
                v = min(1.0, v0 * (0.98 if f < 1 else 1.0101))
            setattr(mod, n, v)
            try:
                got = run_all(S, AP, percs)
            finally:
                setattr(mod, n, v0)
            ch_rg = sorted(k for k in base if got[k][0] != base[k][0])
            ch_ap = sorted(k for k in base if got[k][1] != base[k][1])
            row[f"x{f}"] = {"value": v, "regular": ch_rg, "as_printed": ch_ap}
            print(f"{m}.{n} {v0} -> {v}: regular {len(ch_rg)} {ch_rg[:4]}; "
                  f"as printed {len(ch_ap)} {ch_ap[:4]}", flush=True)
        res.append(row)
    out.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
