"""Is every value of the truth printed on its page? Only for a --try set: it
opens the documents. Never on the sealed set.

    backend\.venv\Scripts\python.exe tools\blindset\v3\check.py FOLDER"""
import json
import re
import sys
from pathlib import Path

import pdfplumber

d = Path(sys.argv[1])
if d.name == "blindset_v3":
    sys.exit("sealed")
sq = lambda s: re.sub(r"\s", "", str(s))
for m in json.loads((d / "manifest.json").read_text(encoding="utf-8")):
    t = json.loads((d / f"{m['id']}.json").read_text(encoding="utf-8"))
    p = d / f"{m['id']}.native.pdf"
    with pdfplumber.open(p if p.exists() else d / f"{m['id']}.pdf") as pdf:
        # a cell that wraps is not one run of the page's text: words, each on its own
        text = sq("".join(pg.extract_text() or "" for pg in pdf.pages))
    vals = [f["text"] for f in t["fields"]] + [c["text"] for tb in t["tables"] for r in tb["rows"] for c in r if c] + [h for tb in t["tables"] for h in tb["columns"]]
    miss = [v for v in vals if sq(v) not in text and not all(sq(w) in text for w in str(v).split())]
    print(m["id"], m["variant"], m["template"], m["pages"], len(vals), "MISSING " + str(miss[:6]) if miss else "")
