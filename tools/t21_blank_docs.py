"""RUN T21 Phase 4: the DEV documents whose page reading holds a line to write
on typed as underscores (engine/write_on_lines), written as a build list.

    backend\.venv\Scripts\python.exe tools\t21_blank_docs.py CACHE_DIR OUT.json"""
import hashlib
import json
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import fidelity_check as F  # noqa: E402

F.boot()
import perception as P  # noqa: E402
import write_on_lines as W  # noqa: E402

split = json.loads((ROOT / "docs/t20_check/split.json").read_text(encoding="utf-8"))
out = []
for rel in split["dev"]:
    rel = rel if isinstance(rel, str) else rel.get("rel") or rel.get("path")
    f = ROOT / rel
    if not f.exists():
        continue
    cp = Path(sys.argv[1]) / f"{hashlib.sha256(f.read_bytes()).hexdigest()[:24]}_v{P.PERCEPTION_VERSION}.pkl"
    if cp.exists():
        perc = pickle.loads(cp.read_bytes())
        if W.drop(perc) is not perc:
            out.append(rel)
Path(sys.argv[2]).write_text(json.dumps(out, indent=1), encoding="utf-8")
print(len(out), "documents")
