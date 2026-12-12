r"""RUN T21 P5: the examples of one invariant on one document that differ
between two checker JSONs (what was added, what went).

    backend\.venv\Scripts\python.exe tools\t21_ex_delta.py A.json B.json DOC_KEY_PART INV"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")
a, b, part, inv = sys.argv[1:5]


def ex(p):
    files = json.load(open(p, encoding="utf-8"))["files"]
    return {k: set((v.get(inv) or {}).get("examples") or []) for k, v in files.items() if part in k}


A, B = ex(a), ex(b)
for k in sorted(set(A) | set(B)):
    for e in sorted(B.get(k, set()) - A.get(k, set())):
        print("ADDED", k[:50], e[:200])
    for e in sorted(A.get(k, set()) - B.get(k, set())):
        print("GONE ", k[:50], e[:200])
