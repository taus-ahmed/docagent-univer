"""RUN T21 Phase 4: carry the checker's page cache over a perception version
that only MARKS the pictures of a page (41 -> 42): a document without such a
picture is the same reading, so its file is copied; one with a picture is
read again by whoever asks. Lists the documents that have one.

    backend\\.venv\\Scripts\\python.exe tools\\t21_cache_step.py CACHE_DIR OLD NEW OUT_LIST.json"""
import hashlib
import json
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import fidelity_check as F  # noqa: E402

F.boot()
import pdfplumber  # noqa: E402
import picture_text  # noqa: E402

cache, old, new, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3], []
copied = 0
for rel in json.loads((ROOT / "docs/t20_check/split.json").read_text(encoding="utf-8"))["dev"]:
    rel = rel if isinstance(rel, str) else rel.get("rel") or rel.get("path")
    f = ROOT / rel
    if not f.exists():
        continue
    h = hashlib.sha256(f.read_bytes()).hexdigest()[:24]
    cp = cache / f"{h}_v{old}.pkl"
    if not cp.exists():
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
        (cache / f"{h}_v{new}.pkl").unlink(missing_ok=True)   # a copy made before the picture counted
        print(found, "pictures", rel)
    else:
        perc["version"] = int(new)
        (cache / f"{h}_v{new}.pkl").write_bytes(pickle.dumps(perc))
        copied += 1
Path(sys.argv[4]).write_text(json.dumps(out, indent=1), encoding="utf-8")
print(copied, "copied,", len(out), "to read again")
