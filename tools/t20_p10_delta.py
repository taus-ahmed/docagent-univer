"""RUN T20 P10: per file and invariant, the breach counts that differ between two checker JSONs."""
import json
import sys
from pathlib import Path
a, b = (json.loads(Path(p).read_text(encoding="utf-8"))["files"] for p in sys.argv[1:3])
for k in sorted(set(a) | set(b)):
    ra, rb = a.get(k, {}), b.get(k, {})
    for i in sorted(set(ra) | set(rb)):
        x = ra.get(i, {}).get("breaches", 0) if isinstance(ra.get(i), dict) else 0
        y = rb.get(i, {}).get("breaches", 0) if isinstance(rb.get(i), dict) else 0
        if x != y:
            print(f"{k[:60]:60} {i:4} {x} -> {y}")
