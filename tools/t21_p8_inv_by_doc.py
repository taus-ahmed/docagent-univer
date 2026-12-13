"""RUN T21 Phase 8: per-document counts of one invariant in two checker .md
reports (before, after), worst changes first.

    backend\\.venv\\Scripts\\python.exe tools\\t21_p8_inv_by_doc.py BEFORE.md AFTER.md I5 [organized|as_printed]"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")


def counts(path, inv, kind):
    out, doc = {}, None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"^== (\S+) (\S+)", line)
        if m:
            doc = m.group(1) if m.group(2) == kind else None
            continue
        m = re.match(rf"^\s+{re.escape(inv)}\s+(\d+)\s+(.*)", line)
        if m and doc:
            out[doc] = (int(m.group(1)), m.group(2)[:160])
    return out


def main():
    before, after, inv = sys.argv[1:4]
    kind = sys.argv[4] if len(sys.argv) > 4 else "organized"
    b, a = counts(before, inv, kind), counts(after, inv, kind)
    rows = sorted(set(b) | set(a), key=lambda d: -(a.get(d, (0,))[0] - b.get(d, (0,))[0]))
    tb = ta = 0
    for d in rows:
        nb, na = b.get(d, (0, ""))[0], a.get(d, (0, ""))[0]
        tb, ta = tb + nb, ta + na
        if nb != na:
            print(f"{nb:4} -> {na:4}  {d}  | {a.get(d, b.get(d))[1]}")
    print(f"total {tb} -> {ta}")


if __name__ == "__main__":
    main()
