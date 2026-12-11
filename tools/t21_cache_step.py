"""RUN T21 Phase 4: carry the checker's page cache over a perception version
that only reads the pictures of a page (41 -> 42): a document without such a
picture is the same reading, so its files are copied (the second reading
too); one with a picture is read again by whoever asks. Lists the documents
that have one. The new cache is a folder of its own: nothing is deleted.

    backend\\.venv\\Scripts\\python.exe tools\\t21_cache_step.py CACHE_DIR OLD NEW OUT_LIST.json NEW_DIR"""
import hashlib
import json
import pickle
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import fidelity_check as F  # noqa: E402

F.boot()
import pdfplumber  # noqa: E402
import picture_text  # noqa: E402

cache, old, new, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3], []
to = Path(sys.argv[5])
to.mkdir(parents=True, exist_ok=True)
copied = 0
for rel in json.loads((ROOT / "docs/t20_check/split.json").read_text(encoding="utf-8"))["dev"]:
    rel = rel if isinstance(rel, str) else rel.get("rel") or rel.get("path")
    f = ROOT / rel
    if not f.exists():
        continue
    h = hashlib.sha256(f.read_bytes()).hexdigest()[:24]
    cp = cache / f"{h}_v{old}.pkl"
    if not cp.exists():
        print("not in the cache", rel)
        continue
    perc, found = pickle.loads(cp.read_bytes()), 0
    if f.suffix.lower() == ".pdf":
        with pdfplumber.open(f) as pdf:
            for p in perc["pages"]:
                q = p.get("quality") or {}
                if q.get("source") == "text" and not q.get("overlay"):
                    found += len(picture_text.areas(pdf.pages[p["page"] - 1], p["words"]))
    if found:
        out.append(rel)
        print(found, "pictures", rel)
        continue
    for x in cache.glob(f"{h}_v{old}*.pkl"):
        shutil.copy2(x, to / x.name.replace(f"_v{old}", f"_v{new}"))
    copied += 1
Path(sys.argv[4]).write_text(json.dumps(out, indent=1), encoding="utf-8")
print(copied, "copied,", len(out), "to read again")
