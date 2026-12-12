r"""RUN T21 P3: write the source paths of a build's index.json as a --list file
for t20_dev_build.py.

    backend\.venv\Scripts\python.exe tools\t21_index_list.py docs\t21_check\dev81s docs\t21_check\r53_sample.json"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ix = json.loads((Path(sys.argv[1]) / "index.json").read_text(encoding="utf-8"))
Path(sys.argv[2]).write_text(json.dumps(sorted(ix.values()), indent=1), encoding="utf-8")
print(len(ix), "paths")
