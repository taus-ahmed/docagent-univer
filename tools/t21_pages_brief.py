"""RUN T21: the pages the checker reads for one source file (page number, words,
origin, picture box) and the words matching a pattern with their place and
first reading.

    backend\\.venv\\Scripts\\python.exe tools\\t21_pages_brief.py SOURCE CACHE_DIR [REGEX]"""
import os
import re
import sys
from pathlib import Path

os.environ["T21_PERC_CACHE"] = sys.argv[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
pat = re.compile(sys.argv[3]) if len(sys.argv) > 3 else None
for p in F.pages_of(Path(sys.argv[1])):
    ws = p.get("words") or []
    print("page", p["page"], len(ws), "words", sum(w.get("origin") == "ocr" for w in ws), "ocr",
          "picture", p.get("picture"), "doubt", len(p.get("doubt") or []))
    for w in ws if pat else []:
        if pat.search(str(w["text"])):
            print("   ", w["id"], repr(w["text"]), "read as", w.get("read_as"), "conf", w.get("conf"),
                  [round(w[k]) for k in ("x0", "top", "x1", "bottom")])
    for d in p.get("doubt") or []:
        if pat and pat.search(str(d.get("text"))):
            print("    doubt", d)
