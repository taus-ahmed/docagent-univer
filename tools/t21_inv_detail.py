r"""RUN T21 7B: one invariant's entry for one document key in a checker JSON
(breach count and examples), at most 40 lines.

    python tools\t21_inv_detail.py CHECK.json KEY-PART INVARIANT
"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
files = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["files"]
for key, v in files.items():
    if sys.argv[2] in key and isinstance(v, dict) and sys.argv[3] in v:
        text = json.dumps(v[sys.argv[3]], ensure_ascii=False, indent=1)
        print(key)
        print("\n".join(text.splitlines()[:40]))
