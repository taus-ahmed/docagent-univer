"""RUN T21 Phase 4: the drawn box (as_printed._word_box) each word of one page
whose text matches REGEX falls in, from a page cache.

    backend\\.venv\\Scripts\\python.exe tools\\t21_word_boxes.py CACHE_DIR PDF PAGE REGEX
"""
import hashlib
import pickle
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()
import as_printed as AP  # noqa: E402

cache, pdf, page, pat = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], re.compile(sys.argv[4])
h = hashlib.sha256(pdf.read_bytes()).hexdigest()[:24]
got = sorted(cache.glob(f"{h}_v*_r*.pkl")) or sorted(cache.glob(f"{h}_v*.pkl"))
for p in pickle.loads(got[-1].read_bytes())["pages"]:
    if str(p.get("page")) != page:
        continue
    boxes = p.get("boxes") or []
    print("boxes on page", len(boxes))
    for w in p.get("words") or []:
        if pat.search(str(w.get("text"))):
            b = AP._word_box(boxes, w)
            bb = None if b is None else tuple(round(b[k], 1) for k in ("x0", "top", "x1", "bottom"))
            print(f"{w['text']:12} x{w['x0']:.1f}-{w['x1']:.1f} y{w['top']:.1f}  box {bb} fill {b.get('fill') if b else None}")
