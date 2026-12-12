r"""RUN T21 phase 7 item 1, checker error (a): list the heading-row candidates of
a workbook whose sheets carry NO heading style (no bold, no solid fill), as
`tools/t19_import_check.heading_rows(..., unstyled=True)` sees them, with the
import's table count, so each candidate can be judged by eye.

    backend\.venv\Scripts\python.exe tools\t21_p7_unstyled_heads.py <folder or file.xlsx> [--glob *_results.xlsx]
"""
from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--glob", default="*_results.xlsx")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    import openpyxl
    import app.services.paths  # noqa: F401
    import t19_import_check as chk
    p = Path(a.path)
    files = [p] if p.is_file() else sorted(p.rglob(a.glob))
    for f in files:
        wb = openpyxl.load_workbook(io.BytesIO(f.read_bytes()))
        found = []
        at, seen = chk.heading_rows(wb, found=found)
        v, _got = chk.check(f)
        ok, det = v["1 one table per heading row"]
        print(f"== {f.name}: {'pass' if ok else 'FAIL'} ({det})")
        for sheet, r, texts in found[:12]:
            print(f"   {sheet[:20]} r{r}: " + " | ".join(t[:18] for t in texts))


if __name__ == "__main__":
    main()
