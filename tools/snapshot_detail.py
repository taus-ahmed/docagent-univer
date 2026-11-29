"""RUN T7: the cell-level difference of two layout snapshots for one or more
documents (what tools/layout_snapshot.py diff only counts).

    backend\.venv\Scripts\python.exe tools\snapshot_detail.py A.json B.json NAME_SUBSTRING [...]
"""
import io
import json
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
a = json.load(open(sys.argv[1], encoding="utf-8"))
b = json.load(open(sys.argv[2], encoding="utf-8"))
docs_a = a.get("docs", a)
docs_b = b.get("docs", b)
for name in sorted(docs_b):
    if not any(s in name for s in sys.argv[3:]):
        continue
    ca = docs_a.get(name, {}).get("cells", [])
    cb = docs_b.get(name, {}).get("cells", [])
    sa = {tuple(x) if isinstance(x, list) else json.dumps(x, sort_keys=True) for x in ca}
    sb = {tuple(x) if isinstance(x, list) else json.dumps(x, sort_keys=True) for x in cb}
    print("==", name)
    for x in sorted(sa - sb, key=str)[:40]:
        print("  -", x)
    for x in sorted(sb - sa, key=str)[:40]:
        print("  +", x)
    ea = {json.dumps(x, sort_keys=True) for x in docs_a.get(name, {}).get("excluded", [])}
    eb = {json.dumps(x, sort_keys=True) for x in docs_b.get(name, {}).get("excluded", [])}
    for x in sorted(ea - eb):
        print("  ex-", x[:150])
    for x in sorted(eb - ea):
        print("  ex+", x[:150])
