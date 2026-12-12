r"""RUN T21 phase 7 item 1: compare two `t21_p7_typed_dump.py` outputs per file:
texts typed (a multiset, row positions ignored), texts lost / added, and files
whose rows only moved.

    backend\.venv\Scripts\python.exe tools\t21_p7_typed_cmp.py <before.txt> <after.txt>
"""
from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from pathlib import Path


def load(p):
    per = defaultdict(list)
    for line in Path(p).read_text(encoding="utf-8").splitlines():
        f = line.split(" ", 1)[0]
        per[f].append(line[len(f) + 1:])
    return per


def strip(line):
    line = re.sub(r"\] \d+,(\d+): ", r"] c\1: ", line)
    return re.sub(r"REGION r\d+-\d+ ", "REGION ", line)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a, b = load(sys.argv[1]), load(sys.argv[2])
    for f in sorted(set(a) | set(b)):
        if a.get(f) == b.get(f):
            continue
        ca, cb = Counter(map(strip, a.get(f, []))), Counter(map(strip, b.get(f, [])))
        lost, added = ca - cb, cb - ca
        print(f"{f}: lost {sum(lost.values())}, added {sum(added.values())}"
              + ("" if lost or added else " (rows moved only)"))
        for x in list(lost)[:6]:
            print("  -", x[:90])
        for x in list(added)[:6]:
            print("  +", x[:90])


if __name__ == "__main__":
    main()
