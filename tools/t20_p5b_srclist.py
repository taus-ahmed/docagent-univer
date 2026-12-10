"""RUN T20 P5 attempt 2: source paths (for t20_dev_build.py --list) of the keys
in docs/t20_check/p5b_affected.json, from the DEV index."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
ix = json.loads((ROOT / "docs/t20_check/dev/index.json").read_text(encoding="utf-8"))
keys = json.loads((ROOT / "docs/t20_check/p5b_affected.json").read_text(encoding="utf-8"))
src = [ix[k] for k in keys]
(ROOT / "docs/t20_check/p5b_affected_src.json").write_text(json.dumps(src, indent=1), encoding="utf-8")
print(len(src), "sources")
