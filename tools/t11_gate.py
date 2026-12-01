"""Run T11 gate: every item in docs/RUN_T11_ITEMS.txt needs a line
`ITEM <id>: DONE - <evidence>` or `ITEM <id>: NOT DONE - <reason>` in
docs/RUN_T11_PROGRESS.md. Prints every id that is missing, NOT DONE, or
DONE without evidence; prints ALL DONE only when none is left.
The LAST line for an id wins, so an item can be re-opened by a later line."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ITEMS = ROOT / "docs" / "RUN_T11_ITEMS.txt"
PROGRESS = ROOT / "docs" / "RUN_T11_PROGRESS.md"
LINE = re.compile(r"^\s*ITEM\s+([A-Z]\d+)\s*:\s*(DONE|NOT DONE)\s*(?:-\s*(.*))?$")


def main() -> int:
    ids = [l.strip() for l in ITEMS.read_text(encoding="utf-8").splitlines() if l.strip()]
    state = {}
    if PROGRESS.exists():
        for line in PROGRESS.read_text(encoding="utf-8").splitlines():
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
