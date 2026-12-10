"""RUN T20 P6 attempt 3: totals of a t20_p7_cmp run where some documents were
rebuilt again (a second t20_p7_cmp output against the SAME old folders): the
second run's numbers replace the first's for its documents.

    backend\\.venv\\Scripts\\python.exe tools\\t20_p6c_merge_cmp.py FIRST.txt SECOND.txt"""
from __future__ import annotations

import re
import sys
from collections import Counter

LINE = re.compile(r"^(\S+) (as_printed|regular): (.*)$")
PAIR = re.compile(r"(I\d+) (\d+)->(\d+)")
TOTAL = re.compile(r"^TOTAL (.*)$")


def read(path):
    docs, total = {}, {}
    for ln in open(path, encoding="utf-8"):
        m = LINE.match(ln.strip())
        if m:
            docs[(m.group(1), m.group(2))] = {k: (int(a), int(b)) for k, a, b in PAIR.findall(m.group(3))}
        t = TOTAL.match(ln.strip())
        if t:
            total = {k: (int(a), int(b)) for k, a, b in PAIR.findall(t.group(1))}
    return docs, total


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    d1, t1 = read(sys.argv[1])
    d2, _t2 = read(sys.argv[2])
    after = Counter({k: b for k, (_a, b) in t1.items()})
    for key, ch2 in d2.items():
        ch1 = d1.get(key, {})
        for inv in set(ch1) | set(ch2):
            base = (ch1.get(inv) or ch2.get(inv))[0]
            a1 = ch1[inv][1] if inv in ch1 else base
            a2 = ch2[inv][1] if inv in ch2 else base
            after[inv] += a2 - a1
    print("TOTAL " + " ".join(f"{k} {t1[k][0]}->{after[k]}" for k in sorted(t1, key=lambda x: int(x[1:]))))
    for key in sorted(set(d1) | set(d2)):
        ch = d2.get(key, d1.get(key)) if key in d2 else d1[key]
        moved = {k: v for k, v in ch.items() if v[0] != v[1]}
        if moved:
            print(key[0], key[1], " ".join(f"{k} {a}->{b}" for k, (a, b) in sorted(moved.items())))


if __name__ == "__main__":
    main()
