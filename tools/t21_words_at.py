"""RUN T21 Phase 4: the words of the scans (all DEV, or the named ones) that
match a pattern, with their place, height against the page's body and
confidence, from a page cache.

    backend\\.venv\\Scripts\\python.exe tools\\t21_words_at.py CACHE_DIR REGEX [NAME]"""
import hashlib
import json
import pickle
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8")
cache, pat, only = Path(sys.argv[1]), re.compile(sys.argv[2]), (sys.argv[3] if len(sys.argv) > 3 else "")
for rel in json.loads((ROOT / "docs/t20_check/split.json").read_text(encoding="utf-8"))["dev"]:
    f = ROOT / rel
    if only not in rel or not f.exists():
        continue
    h = hashlib.sha256(f.read_bytes()).hexdigest()[:24]
    got = sorted(cache.glob(f"{h}_v*_r*.pkl"))
    for p in pickle.loads(got[-1].read_bytes())["pages"] if got else []:
        ws = [w for w in p.get("words") or [] if w.get("origin") == "ocr"]
        if not ws:
            continue
        body = statistics.median(w["bottom"] - w["top"] for w in ws)
        for w in ws:
            if pat.search(str(w["text"])):
                print(f"{Path(rel).stem[:26]:26} p{p['page']} x{w['x0']:.0f}-{w['x1']:.0f} y{w['top']:.0f}-{w['bottom']:.0f}"
                      f" h{(w['bottom'] - w['top']) / body:.1f} conf{float(w.get('conf') or 0):.0f} {w['text']}"
                      + (f"  (read as {w['read_as']})" if w.get("read_as") else ""))
