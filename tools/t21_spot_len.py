"""RUN T21 Phase 4: how many readings of each engine a stored spot carries
(can the ladder's steps be told apart from the stored readings?).

    backend\.venv\Scripts\python.exe tools\t21_spot_len.py OUT_DIR
"""
import collections
import json
import sys
from pathlib import Path

c = collections.Counter()
for f in sorted(Path(sys.argv[1]).glob("*.json")):
    for q in json.loads(f.read_text(encoding="utf-8")):
        for _i, reads in q["spots"].items():
            n = collections.Counter(r[2] for r in reads)
            c[(n.get("rapid", 0), n.get("tesseract", 0))] += 1
for k, v in c.most_common(15):
    print(k, v)
