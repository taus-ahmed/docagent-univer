"""RUN T7 Stage 1: the technology spike, measured on the corpus.

    backend\\.venv\\Scripts\\python.exe tools\\t7_tech_spike.py counts OUT.json
    backend\\.venv\\Scripts\\python.exe tools\\t7_tech_spike.py tables

`counts`: per corpus document and page, words / lines / boxes (filled,
ruled) / drawn edges, from the PageModel (perception v6).

`tables`: for every `table:` heading line of the 13 answer keys, does a
method put each printed heading of that line in its OWN cell of ONE row?
Methods: pdfplumber find_tables (lines strategy = lattice), pdfplumber
find_tables (text strategy = stream), the PageModel boxes. The existing
geometry (structure_engine) is measured by tools/position_check.py.
"""
from __future__ import annotations

import io
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").casefold())


def counts(out):
    import layout_snapshot as LS
    import page_model as PM
    res = {}
    for name, perc, err in LS.perceptions():
        if perc is None:
            res[name] = {"error": err}
            continue
        res[name] = [dict(PM.counts(p), page=p["page"]) for p in perc["pages"]]
    Path(out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    tot = {"docs": 0, "pages": 0, "words": 0, "boxes": 0, "filled": 0, "ruled": 0,
           "with_boxes": 0, "ocr_pages": 0}
    for name, pages in res.items():
        if isinstance(pages, dict):
            continue
        tot["docs"] += 1
        for c in pages:
            tot["pages"] += 1
            for k in ("words", "boxes", "filled", "ruled"):
                tot[k] += c[k]
            tot["with_boxes"] += c["boxes"] > 0
            tot["ocr_pages"] += c["origin"] == "ocr"
    print(json.dumps(tot))


def _key_tables():
    import position_check as PC
    for k in PC.load_keys("all"):
        pdf = PC.DOCS / k["file"]
        for pg, items in k["pages"].items():
            heads, cur = [], []
            for it in items:
                if it["kind"] == "header":
                    cur.append(it["text"])
                elif cur:
                    heads.append(cur)
                    cur = []
            if cur:
                heads.append(cur)
            for h in heads:
                if len(h) >= 2:
                    yield k["name"], pdf, pg, h


def _cells_separate(rows_of_cells, heads):
    """True when one row has every heading in a distinct cell (text of the
    cell contains the heading)."""
    want = [_norm(h) for h in heads]
    for row in rows_of_cells:
        texts = [_norm(t) for t in row if t]
        used, ok = set(), True
        for w in want:
            hit = next((i for i, t in enumerate(texts) if i not in used and w and w in t
                        and len(t) <= len(w) + 12), None)
            if hit is None:
                ok = False
                break
            used.add(hit)
        if ok:
            return True
    return False


def tables():
    import pdfplumber
    import page_model as PM
    import perception as P
    stats = {m: [0, 0, 0.0] for m in ("lattice", "stream", "boxes")}
    perc_cache, lines = {}, []
    for name, pdf, pg, heads in _key_tables():
        if not pdf.exists():
            continue
        with pdfplumber.open(str(pdf)) as d:
            page = d.pages[pg - 1]
            for m, settings in (("lattice", {}),
                                ("stream", {"vertical_strategy": "text",
                                            "horizontal_strategy": "text"})):
                t0 = time.time()
                try:
                    rows = [r for t in page.extract_tables(settings) for r in t]
                except Exception:
                    rows = []
                stats[m][2] += time.time() - t0
                ok = _cells_separate(rows, heads)
                stats[m][0] += ok
                stats[m][1] += 1
                lines.append(f"{m:8} {'OK ' if ok else 'no '} {name} p{pg} {heads[:4]}")
        t0 = time.time()
        if pdf not in perc_cache:
            perc_cache[pdf] = P.read_document(pdf)
        p = perc_cache[pdf]["pages"][pg - 1]
        bx = PM.boxes_of(p)
        # one row of boxes per distinct box top; a box's text = words inside it
        rows = {}
        for b in bx:
            ws = [w["text"] for w in p["words"]
                  if b["x0"] - 1 <= (w["x0"] + w["x1"]) / 2 <= b["x1"] + 1
                  and b["top"] - 1 <= (w["top"] + w["bottom"]) / 2 <= b["bottom"] + 1]
            rows.setdefault(round(b["top"]), []).append(" ".join(ws))
        stats["boxes"][2] += time.time() - t0
        ok = _cells_separate(list(rows.values()), heads)
        stats["boxes"][0] += ok
        stats["boxes"][1] += 1
        lines.append(f"{'boxes':8} {'OK ' if ok else 'no '} {name} p{pg} {heads[:4]}")
    for ln in lines:
        print(ln)
    for m, (ok, n, t) in stats.items():
        print(f"TOTAL {m}: {ok}/{n} keyed heading lines in their own cells, {t:.1f}s")


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    sys.path.insert(0, str(ROOT / "backend" / "engine"))
    sys.path.insert(0, str(ROOT / "backend"))
    if sys.argv[1] == "counts":
        counts(sys.argv[2])
    else:
        tables()
