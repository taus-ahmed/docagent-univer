"""RUN T20 debug: Organized layout of one page of a real PDF - the column
runs, the tables found, and per figure cell its key, x0, x1.

    backend\\.venv\\Scripts\\python.exe tools\\t20_org_cells.py FILE [--page 1] [--max 30]
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--page", type=int, default=1)
    ap.add_argument("--max", type=int, default=30)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    from tests.test_fidelity_invariants import _boot
    _boot()
    import pdfplumber
    import organized_layout as O
    with pdfplumber.open(a.file) as pdf:
        page = pdf.pages[a.page - 1]
        anchors = []
        cells, why = O.page_cells(page, set(), None, anchors_out=anchors, finalize=False)
        print("why:", why, "anchors:", len(anchors))
        print("runs:", [(round(lo), round(hi)) for lo, hi in O._columns(anchors, 11.0)])
        n = 0
        for c in cells:
            if O._is_figure(c["text"]) or c["kind"] in ("value", "header"):
                print(c["row"], c["key"], c["kind"], c["text"][:20])
                n += 1
                if n >= a.max:
                    break


main()
