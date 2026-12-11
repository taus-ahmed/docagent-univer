r"""RUN T21: breaches in one --dump-all JSON (t21_i5_sample.py) and not in another.

    python tools\t21_dump_diff.py BEFORE.json AFTER.json
"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
a, b = (json.loads(Path(p).read_text(encoding="utf-8")) for p in sys.argv[1:3])
for kind in a:
    x = {(r[0], r[3]) for r in a[kind]}
    y = {(r[0], r[3]) for r in b.get(kind, [])}
    for tag, only in (("gone", x - y), ("new ", y - x)):
        for name, e in sorted(only):
            print(kind[:3], tag, name[:34], e.split("!")[-1])
