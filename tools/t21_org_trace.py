"""RUN T21 P1: Organized, one real document - the page's perception lines that
hold a text, and the laid-out cells of some sheet rows after `place_page` and
at the end (row, col, span, role, region, x, text).

    backend\\.venv\\Scripts\\python.exe tools\\t21_org_trace.py --index-dir docs\\t21_check\\dev0
        --doc <key prefix> --page 3 --text Others [--around 3]
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT))

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", required=True)
ap.add_argument("--page", type=int, required=True)
ap.add_argument("--text", required=True)
ap.add_argument("--around", type=int, default=2)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel

from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
import structure_engine as S  # noqa: E402
from app.services.excel_organized import structure_result  # noqa: E402


def show(tag, cells):
    hit = sorted({c["row"] for c in cells if a.text in str(c.get("text") or "")
                  and c.get("page", a.page) == a.page})
    print(f"--- {tag}: rows {hit[:6]}")
    for c in sorted(cells, key=lambda c: (c["row"], c["col"])):
        if hit and hit[0] - a.around <= c["row"] <= hit[0] + a.around and c.get("page", a.page) == a.page:
            x = c.get("x0")
            print(f"r{c['row']} c{c['col']}+{c.get('colspan', 1)} {c.get('role')!s:13} "
                  f"reg={c.get('region')!s:5} x={x if x is None else round(x)} "
                  f"{[k for k in ('header', 'label', 'tier') if c.get(k)]} {str(c.get('text'))[:44]!r}")


place, layout = S.place_page, S.layout_document


def place_page(page, plan, *args, **kw):
    out = place(page, plan, *args, **kw)
    if page["page"] == a.page:
        print("lines:")
        for i, ln in enumerate(page.get("lines") or []):
            if a.text in " ".join(str(w) for w in [ln.get("text", "")]):
                print("  ", i, {k: (round(v, 1) if isinstance(v, float) else v)
                                for k, v in ln.items() if k in ("text", "top", "bottom", "x0", "x1", "id")})
        for r in (plan or {}).get("regions") or []:
            print("  region", {k: str(v)[:70] for k, v in r.items() if k not in ("cells",)})
        show("after place_page", out.get("cells") or [])
    return out


S.place_page = place_page
_seen = [None]


def wrap(name):
    """Print the cells after each page pass that changed the rows shown."""
    fn = getattr(S, name)

    def run(cells, *args, **kw):
        out = fn(cells, *args, **kw)
        if not any(a.text == str(c.get("value") or c.get("text") or "").strip() for c in cells):
            return out
        now = sorted((c["row"], c["col"], str(c.get("text") or c.get("value"))[:24]) for c in cells)
        if now != _seen[0]:
            _seen[0] = now
            r0 = min(r for r, _k, t in now if a.text in t)
            print(f"--- after {name}")
            for t in now:
                if r0 - a.around <= t[0] <= r0 + a.around:
                    print("  ", t)
        return out
    setattr(S, name, run)


for _n in ("_page_grid", "_fold_card_records", "_pack_header_block", "_pack_form_page", "_snap_totals",
           "_snap_periods", "_two_sides", "_amount_levels", "_derive_headers", "_no_two_cells_in_one_place"):
    wrap(_n)
wb, _n, _m = structure_result([(src.name, None, str(src))], renderer="regular")[:3]
ws = wb.worksheets[0]
for row in ws.iter_rows():
    if any(a.text == str(c.value or "").strip() for c in row):
        for r in range(max(1, row[0].row - a.around), row[0].row + a.around + 1):
            print("sheet", r, [(c.column, str(c.value)[:24]) for c in ws[r] if c.value is not None])
        break
