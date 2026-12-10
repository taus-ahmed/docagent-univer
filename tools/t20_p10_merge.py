"""RUN T20 P10: merge coverage_check JSONs (one per download kind) into one.

    python tools/t20_p10_merge.py OUT.json A.json B.json"""
import json
import sys
from pathlib import Path

out = {"totals": {}, "files": {}}
for p in sys.argv[2:]:
    d = json.loads(Path(p).read_text(encoding="utf-8"))
    out["totals"].update(d["totals"])
    out["files"].update(d["files"])
Path(sys.argv[1]).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
