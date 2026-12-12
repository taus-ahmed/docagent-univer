r"""RUN T21 P3: every file of a check json with breaches of one invariant, and
its examples.

    backend\.venv\Scripts\python.exe tools\t21_inv_list.py CHECK.json I22 [organized|as_printed]"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")
files = json.load(open(sys.argv[1], encoding="utf-8"))["files"]
kind = sys.argv[3] if len(sys.argv) > 3 else ""
for key, res in sorted(files.items()):
    r = res.get(sys.argv[2])
    if r and r["breaches"] and key.endswith(kind):
        print(f"{key[:70]} {r['breaches']}: " + " ;; ".join(r["examples"][:4])[:400])
