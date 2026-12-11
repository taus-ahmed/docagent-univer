r"""RUN T21 P2: every printed line of a DEV document that holds a text, and every
workbook cell that holds it (value, format), to judge an I26 / I27 report.

    backend\.venv\Scripts\python.exe tools\t21_figure_lines.py DOC TEXT INDEX_DIR CACHE_DIR [WORKBOOK_DIR ...]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402


def main(doc, text, index_dir, cache_dir, *dirs) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    F.CACHE = Path(cache_dir)
    F.boot()
    import openpyxl
    import fidelity_invariants as FI
    want = re.sub(r"\D", "", text)
    for name, srcs, _w in F.dev_items(index_dir=index_dir):
        if doc.lower() not in name.lower():
            continue
        for p in F.pages_of(Path(srcs[0])):
            for ln in FI.page_lines(p.get("words") or [], bounded=True):
                if any(want == re.sub(r"\D", "", str(w["text"])) for w in ln["words"]):
                    print(name[:24], f"p{p['page']} y{ln['top']:.0f}",
                          " ".join(f"{w['text']}@{w['x0']:.1f}-{w['x1']:.1f}" for w in ln["words"])[:400])
        for d in dirs or (index_dir,):
            for f in sorted(Path(d).glob(name + "*.xlsx")):
                wb = openpyxl.load_workbook(f)
                for ws in FI.doc_sheets(wb):
                    for c in FI.used_cells(ws):
                        shown = FI.display(c.value, c.number_format)
                        if want in re.sub(r"\D", "", shown):
                            row = [FI.display(x.value, x.number_format) for x in ws[c.row] if x.value is not None]
                            print("  ", f.name[-22:], c.coordinate, repr(c.value)[:40], "|", " | ".join(row)[:200])
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
