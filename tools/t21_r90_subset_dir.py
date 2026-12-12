"""RUN T21 7B (run 90): copy the workbooks of the documents whose key starts
with a prefix from one build folder to a new one, with their index entries.

    backend\\.venv\\Scripts\\python.exe tools\\t21_r90_subset_dir.py SRC_DIR DST_DIR PREFIX
"""
import json
import shutil
import sys
from pathlib import Path

src, dst, prefix = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
dst.mkdir(parents=True, exist_ok=True)
ix = json.loads((src / "index.json").read_text(encoding="utf-8"))
keep = {k: v for k, v in ix.items() if k.startswith(prefix)}
(dst / "index.json").write_text(json.dumps(keep, indent=1), encoding="utf-8")
n = 0
for f in src.glob(prefix + "*.xlsx"):
    shutil.copy2(f, dst / f.name)
    n += 1
print(len(keep), "index entries,", n, "workbooks")
