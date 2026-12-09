"""Print the I4 / I11 / I17 / I18 entries of a fidelity_check JSON for the
result keys containing a pattern.

    backend\\.venv\\Scripts\\python.exe tools\\t20_job_inv.py RESULT.json PATTERN
"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")
d = json.load(open(sys.argv[1], encoding="utf-8"))["files"]
for k, v in d.items():
    if sys.argv[2] not in k:
        continue
    if k.endswith("I17"):
        print(k, v["breaches"], v["examples"][-3:])
        continue
    for i in ("I4", "I11", "I18"):
        if i in v and v[i]["breaches"]:
            print(k, i, v[i]["breaches"], v[i]["examples"][:2])
