r"""RUN T21 7B (run 77): build one document's As Printed download and print
what `_centred_head_lines` sees: the head rows (above the first figure or
table cell of the document's first page) with each cell's baseline, x and
value type, and the page text's middle.

    python tools\t21_centred_probe.py --index-dir docs\t21_check\dev103 --doc BS-2024-Q2
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", required=True)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel

from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
import as_printed as AP  # noqa: E402
from app.services.excel_organized import structure_result  # noqa: E402

orig = AP._centred_head_lines


def probe(out_cells, src_cells, grids, doc_pages, excluded, perc):
    for g, pages in zip(grids, doc_pages):
        first = min(pages)
        idx = [i for i, c in enumerate(out_cells) if c["page"] == first]
        figs = [out_cells[i]["row"] for i in idx if AP.is_figure_value(out_cells[i].get("value"))
                or str(out_cells[i].get("role") or "").startswith("table")]
        stop = min(figs, default=None)
        x0b = min(src_cells[i]["x0"] for i in idx)
        x1b = max(src_cells[i]["x1"] for i in idx)
        print(f"doc pages {sorted(pages)} cols {len(g) - 1} stop row {stop} text x {x0b:.1f}-{x1b:.1f} "
              f"mid {(x0b + x1b) / 2:.1f}")
        for i in sorted(idx, key=lambda i: (out_cells[i]["row"], out_cells[i]["col"])):
            c, s = out_cells[i], src_cells[i]
            if stop is not None and c["row"] < stop:
                print(f"  r{c['row'] + 1} c{c['col'] + 1}+{c.get('colspan', 1)} base {s['bottom']:.1f} "
                      f"x {s['x0']:.1f}-{s['x1']:.1f} mid {(s['x0'] + s['x1']) / 2:.1f} "
                      f"{type(c.get('value')).__name__} role={c.get('role')} fill={c.get('fill')} "
                      f"{c['text']!r:.40}")
    seps = [x for x in excluded if x.get("reason") == AP.SEPARATOR_REASON]
    print("separators excluded:", len(seps), "with id:", sum("id" in x for x in seps))
    return orig(out_cells, src_cells, grids, doc_pages, excluded, perc)


AP._centred_head_lines = probe
with contextlib.redirect_stderr(io.StringIO()):
    structure_result([(src.name, None, str(src))], renderer="as_printed")
