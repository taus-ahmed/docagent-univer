"""RUN T21 Phase 4: which golden v2 documents a perception change of pictures or
scans can touch - a picture to read on a page of text, or a page read by OCR.
Reads the files without OCR (cheap); prints the ids and writes them as a regex.

    backend\\.venv\\Scripts\\python.exe tools\\t21_v2_touched.py OUT.txt"""
import contextlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import fidelity_check as F  # noqa: E402

F.boot()
import perception as P  # noqa: E402

v2 = ROOT / "local_docs" / "blindset_v2"
hit = []
for m in json.loads((v2 / "manifest.json").read_text(encoding="utf-8")):
    with contextlib.redirect_stdout(io.StringIO()):
        d = P.read_document(v2 / f"{m['id']}.pdf", ocr=False)
    pics = sum(len(p.get("pictures") or []) for p in d["pages"])
    scan = sum(bool(p.get("needs_ocr") or p.get("ocr")) for p in d["pages"])
    if pics or scan:
        hit.append(m["id"])
        print(m["id"], "pictures", pics, "scanned pages", scan)
print(len(hit), "touched")
Path(sys.argv[1]).write_text("^(" + "|".join(hit) + ")$" if hit else "", encoding="utf-8")
