"""RUN T21: merge several JSON document lists (order kept, duplicates once).

    backend\\.venv\\Scripts\\python.exe tools\\t21_merge_lists.py OUT.json A.json B.json ...
"""
import json
import sys
from pathlib import Path

out, *ins = sys.argv[1:]
docs = []
for p in ins:
    docs += json.loads(Path(p).read_text(encoding="utf-8"))
docs = list(dict.fromkeys(docs))
Path(out).write_text(json.dumps(docs, indent=1), encoding="utf-8")
print(len(docs))
