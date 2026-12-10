"""T20 P11b: a DEV subset list (source paths) for tools/t20_dev_build.py --list:
every DEV document whose stem holds one of the given substrings.
Usage: python tools/t20_p11b_list.py OUT.json SUB [SUB ...]"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
idx = json.loads((ROOT / "docs" / "t20_check" / "dev_p10" / "index.json").read_text(encoding="utf-8"))
subs = [s.lower() for s in sys.argv[2:]]
pick = sorted(set(src for stem, src in idx.items() if any(s in stem.lower() for s in subs)))
Path(sys.argv[1]).write_text(json.dumps(pick, indent=1), encoding="utf-8")
print(len(pick), "documents")
