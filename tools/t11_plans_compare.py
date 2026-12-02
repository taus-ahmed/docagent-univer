"""RUN T11 S4: per page, the Regular layout from the RECORDED model plan
(local_docs/t11/results/<probe>.record_plans.json) against the layout from
the geometry plan - and whether the geometry plan validates.

    backend\\.venv\\Scripts\\python.exe tools\\t11_plans_compare.py [OUT.json]

Per page: geometry plan errors (structure_engine.validate), and for each
plan: cells, words left out (excluded), flags, and the share of the page's
words placed. A page is SKIPPABLE when its geometry plan validates and the
geometry layout places at least as many words with no more flags than the
model plan's layout."""
import contextlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))
RES = ROOT / "local_docs" / "t11" / "results"
#: RUN T14 M2: which recording to read (record_plans = T11, record_t14m2 = T14)
import os  # noqa: E402
TAGS = os.environ.get("T11_PLANS_TAGS", "_plans").split(",")


def _per_page(lay):
    pages = sorted(lay.get("plan_source") or {})
    out = {}
    for pi, cells in enumerate(lay["pages"]):
        pg = pages[pi] if pi < len(pages) else pi + 1
        placed = {i for c in cells for i in (c.get("word_ids") or [])}
        out[pg] = {"cells": len(cells), "placed_words": len(placed)}
    for e in lay.get("excluded") or []:
        pg = e.get("page")
        if pg in out:
            out[pg]["excluded"] = out[pg].get("excluded", 0) + 1
    for f in lay.get("flags") or []:
        for pg in out:
            if str(f).startswith(f"page {pg}"):
                out[pg]["flags"] = out[pg].get("flags", 0) + 1
    return out


def main():
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    import perception as P
    import structure_engine as S
    import structure_geometry as G
    sys.path.insert(0, str(ROOT / "tools"))
    from t9_record import DOCS, PROBES
    rows = {}
    for rel in PROBES:
        name = rel.split("/")[-1]
        f = next((RES / f"{name}.record{t}.json" for t in TAGS
                  if (RES / f"{name}.record{t}.json").exists()), None)
        if f is None:
            continue
        plans = json.loads(f.read_text(encoding="utf-8")).get("plans") or {}
        if not plans:
            continue
        with contextlib.redirect_stdout(io.StringIO()):
            perc = P.read_document(DOCS / f"{rel}.pdf")
            geo = _per_page(S.layout_document(perc))
            lay_m = S.layout_document(perc, plans=S.stored_plans({"plans": plans}))
            mod = _per_page(lay_m)
            lay_g = S.layout_document(perc)
        for page in perc["pages"]:
            n = page["page"]
            src = (plans.get(str(n)) or {}).get("source")
            errs = S.validate(G.fallback_plan(page), page)
            g, m = geo.get(n, {}), mod.get(n, {})
            ok = (not errs and src == "model"
                  and g.get("placed_words", 0) >= m.get("placed_words", 0)
                  and g.get("flags", 0) <= m.get("flags", 0))
            ci = sorted(lay_g.get("plan_source") or {}).index(n) if n in (lay_g.get("plan_source") or {}) else None
            same = None
            if ci is not None and ci < len(lay_g["pages"]) and ci < len(lay_m["pages"]):
                key = lambda cs: {(c["row"], c["col"], str(c.get("text"))) for c in cs}  # noqa: E731
                same = key(lay_g["pages"][ci]) == key(lay_m["pages"][ci])
            ok = ok or (not errs and same is True)
            rows[f"{name} p{n}"] = {"model_plan": src, "geometry_errors": len(errs),
                                    "identical_layout": same,
                                    "model_plan_used": (lay_m.get("plan_source") or {}).get(n),
                                    "geometry": g, "model": m, "skippable": ok}
            print(f"{name:32} p{n} model={src} geo_err={len(errs)} "
                  f"geo placed {g.get('placed_words', 0)} flags {g.get('flags', 0)} | "
                  f"model placed {m.get('placed_words', 0)} flags {m.get('flags', 0)} "
                  f"same={same} used={(lay_m.get('plan_source') or {}).get(n)} -> {'SKIP' if ok else 'ask'}")
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(sum(1 for r in rows.values() if r["skippable"]), "of", len(rows), "pages skippable")


if __name__ == "__main__":
    main()
