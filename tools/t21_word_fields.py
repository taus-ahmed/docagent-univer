"""RUN T21 Phase 4: every field of the words of one document page whose text
matches REGEX, from a page cache (the last perception file of the document).

    backend\\.venv\\Scripts\\python.exe tools\\t21_word_fields.py CACHE_DIR PDF PAGE REGEX
"""
import hashlib
import pickle
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
cache, pdf, page, pat = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], re.compile(sys.argv[4])
h = hashlib.sha256(pdf.read_bytes()).hexdigest()[:24]
got = sorted(cache.glob(f"{h}_v*_r*.pkl")) or sorted(cache.glob(f"{h}_v*.pkl"))
print("cache file", got[-1].name if got else None)
for p in pickle.loads(got[-1].read_bytes())["pages"] if got else []:
    if str(p.get("page")) != page:
        continue
    for w in p.get("words") or []:
        if pat.search(str(w.get("text"))):
            print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in w.items()
                   if k not in ("chars",)})
