r"""RUN T21 P1: the drawn tables that hold text only (`drawn_table.text_tables`)
on every DEV document: the heading line and how many lines stand under it.

    python tools\t21_text_tables.py --index-dir docs\t21_check\dev14
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import drawn_table as DT  # noqa: E402
import letter_spacing as LS  # noqa: E402

for name, srcs, _wbs in F.dev_items(index_dir=a.index_dir):
    for p in F.pages_of(Path(srcs[0])):
        p = LS.join_page(p)
        for head, rows in DT.text_tables(p, p.get("lines") or []):
            print(f"{name[:40]:40} p{p['page']} y{head['top']:.0f} {len(rows)} lines: {head['text'][:90]}")
            print("      first row:", rows[0]["text"][:100])
