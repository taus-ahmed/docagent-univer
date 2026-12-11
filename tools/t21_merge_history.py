r"""RUN T21: merged ranges of one workbook name in each build folder, to find the
run that changed them.

    python tools\t21_merge_history.py cfpb_handout_755073d4.regular.xlsx dev0 dev9 dev18
"""
import sys
from pathlib import Path

import openpyxl

BASE = Path(__file__).resolve().parent.parent / "docs" / "t21_check"
for d in sys.argv[2:]:
    f = BASE / d / sys.argv[1]
    if f.exists():
        ws = openpyxl.load_workbook(f).worksheets[0]
        print(f"{d:6} {len(ws.merged_cells.ranges):4} merges", sorted(str(m) for m in ws.merged_cells.ranges)[:8])
