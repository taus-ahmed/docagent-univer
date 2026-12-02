"""Run T11/T12 gate: every item in docs/RUN_T11_ITEMS.txt (or the ids given
with --ids A1,A2,...) needs a line `ITEM <id>: DONE - <evidence>` or
`ITEM <id>: NOT DONE - <reason>` in docs/RUN_T11_PROGRESS.md or
docs/RUN_T12_PROGRESS.md or docs/RUN_T13_PROGRESS.md or docs/RUN_T14_PROGRESS.md. Prints every id that is missing, NOT DONE, or
DONE without evidence; prints ALL DONE only when none is left.
The LAST line for an id wins (T11 file read first, then T12, T13, T14), so an item can
be re-opened or closed by a later line."""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ITEMS = ROOT / "docs" / "RUN_T11_ITEMS.txt"
PROGRESS = [ROOT / "docs" / "RUN_T11_PROGRESS.md", ROOT / "docs" / "RUN_T12_PROGRESS.md",
            ROOT / "docs" / "RUN_T13_PROGRESS.md", ROOT / "docs" / "RUN_T14_PROGRESS.md"]
LINE = re.compile(r"^\s*ITEM\s+([A-Z]\d+[a-z]?|[A-Z]{3})\s*:\s*(DONE|NOT DONE)\s*(?:-\s*(.*))?$")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", default="", help="comma-separated ids to check (default: all in RUN_T11_ITEMS.txt)")
    args = ap.parse_args()
    if args.ids:
        ids = [i.strip() for i in args.ids.split(",") if i.strip()]
    else:
        ids = [l.strip() for l in ITEMS.read_text(encoding="utf-8").splitlines() if l.strip()]
    state = {}
    for path in PROGRESS:
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                m = LINE.match(line)
                if m:
                    state[m.group(1)] = (m.group(2), (m.group(3) or "").strip())
    open_items = []
    for i in ids:
        if i not in state:
            open_items.append(f"{i}: missing")
        elif state[i][0] == "NOT DONE":
            open_items.append(f"{i}: NOT DONE - {state[i][1] or '(no reason given)'}")
        elif len(state[i][1]) < 10:
            open_items.append(f"{i}: DONE without evidence")
    for line in open_items:
        print(line)
    if not open_items:
        print("ALL DONE")
        return 0
    print(f"{len(open_items)} of {len(ids)} open")
    return 1


if __name__ == "__main__":
    sys.exit(main())
