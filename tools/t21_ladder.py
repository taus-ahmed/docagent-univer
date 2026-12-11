"""RUN T21 Phase 2: the LADDER table - for every document and download, N (the
columns the page itself supports: distinct column edges that at least 2 printed
lines share, text by its left edge and figures by their right edge), the items
the widest printed line holds side by side, the columns at T20 and now.

    backend\\.venv\\Scripts\\python.exe tools\\t21_ladder.py NOW_DIR [--before DIR] [--json OUT] [--all]

A sheet above N + 2 (or a sheet wider than before) is printed; the rest are
counted. N is taken per page and the widest page counts: one sheet holds every
page, so the pages' own edges are never added up in its favour."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import fidelity_check as FC  # noqa: E402


def supported(pages):
    """(N, the most items side by side on one printed line)."""
    import fidelity_invariants as FI
    best = most = 0
    for p in pages:
        lab, amt, _edges, _blocks = FI.page_levels(p)
        best = max(best, lab + amt)
        ws = [w for w in p.get("words") or [] if str(w.get("text") or "").strip()]
        if ws:
            cw = FI.char_width(ws)
            most = max([most] + [len(FI.segments(ln, cw)) for ln in FI.page_lines(ws)])
    return best, most


def columns(path):
    """(used columns of the widest document sheet, of its widest block)."""
    import fidelity_invariants as FI
    import openpyxl
    wb = openpyxl.load_workbook(path)
    out = (0, 0, 0)
    for ws in FI.doc_sheets(wb):
        cells = FI.used_cells(ws)
        n = len({c.column for c in cells})
        block = max((len({c.column for c in b}) for b in FI.sheet_blocks(ws)), default=0)
        facts = max(Counter(c.row for c in cells).values(), default=0)
        out = max(out, (n, block, facts))
    return out


def one(k, rel, now, before):
    FC.boot()
    n, most = supported(FC.pages_of(Path(rel)))
    row = {"doc": k, "N": n, "line": most}
    for kind in ("as_printed", "regular"):
        p = Path(now) / (k + "." + kind + ".xlsx")
        if p.exists():
            row[kind], row[kind + "_block"], row[kind + "_facts"] = columns(p)
        q = Path(before) / p.name
        if q.exists():
            row[kind + "_t20"] = columns(q)[0]
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("now")
    ap.add_argument("--before", default=str(ROOT / "docs/t21_check/dev0"))
    ap.add_argument("--index-dir", default=str(ROOT / "docs/t21_check/dev0"))
    ap.add_argument("--json", default="")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--cache-dir", default=str(FC.CACHE), help="the page readings to use")
    a = ap.parse_args()
    FC.CACHE = Path(a.cache_dir)
    sys.stdout.reconfigure(encoding="utf-8")
    ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
    rows = [one(k, r if Path(r).is_absolute() else str(ROOT / r), a.now, a.before)
            for k, r in sorted(ix.items())]
    if a.json:
        Path(a.json).write_text(json.dumps(rows, indent=0), encoding="utf-8")
    for kind in ("as_printed", "regular"):
        tally = Counter()
        print("== " + kind + ": doc, N, widest line, T20, now, widest block, fullest row")
        for r in rows:
            if kind not in r:
                continue
            c, n, t = r[kind], r["N"], r.get(kind + "_t20", 0)
            step = "<=N" if c <= n else "N+" + str(c - n) if c <= n + 2 else ">N+2"
            wider = bool(t and c > t)
            tally[step] += 1
            tally["wider than T20"] += wider
            tally["all columns"] += c
            tally["columns above the fullest row"] += c - r[kind + "_facts"]
            tally["block > N+2"] += r[kind + "_block"] > n + 2
            if a.all or step == ">N+2" or wider:
                print("%-48s %3d %3d %3d %3d %3d %3d %s%s" % (
                    r["doc"][:48], n, r["line"], t, c, r[kind + "_block"], r[kind + "_facts"],
                    step, " WIDER" if wider else ""))
        print(dict(tally))


if __name__ == "__main__":
    main()
