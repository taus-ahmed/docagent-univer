"""RUN T20 P10: a fresh reading of one source (as structure_result reads it) vs the checker's cached
reading: the words matching a pattern on each."""
import contextlib
import io
import re
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fidelity_check as FC
FC.boot()
import perception as P
sys.stdout.reconfigure(encoding="utf-8")
src, pat = Path(sys.argv[1]), re.compile(sys.argv[2])
with contextlib.redirect_stdout(io.StringIO()):
    perc = P.read_document(src)
    if any(p.get("needs_ocr") for p in perc["pages"]):
        P.ocr_pages(perc, src)
for name, pages in (("fresh", perc["pages"]), ("cached", FC.pages_of(src))):
    for p in pages:
        for w in p.get("words") or []:
            if pat.search(str(w.get("text") or "")):
                print(name, p["page"], repr(w["text"]), round(w["x0"]), round(w["top"]), w.get("origin"))
for p in perc["pages"]:
    print("fresh page", p["page"], "words", len(p.get("words") or []), "needs_ocr", p.get("needs_ocr"))
