"""RUN T20 P9: DEV documents whose page words include a word made ONLY of
unreadable glyphs (private-use icon, U+FFFD, (cid:n)) - the only documents
the P9 fold rule can change. Prints the DEV keys, one per line, and a count.

    backend\\.venv\\Scripts\\python.exe tools\\t20_p9_glyphs.py"""
import contextlib
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
G = re.compile(r"\(cid:\d+\)|[�-]|\s")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    import fidelity_check as FC
    ix = json.loads((ROOT / "docs" / "t20_check" / "dev" / "index.json").read_text(encoding="utf-8"))
    hits = []
    for k, rel in sorted(ix.items()):
        p = Path(rel) if Path(rel).is_absolute() else ROOT / rel
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                pages = FC.pages_of(p)
        except Exception as e:                      # noqa: BLE001 - a debug list
            print(f"ERR {k}: {e}")
            continue
        n = sum(1 for pg in pages for w in pg.get("words") or []
                if str(w.get("text") or "").strip() and not G.sub("", str(w.get("text"))))
        if n:
            hits.append((k, n))
    for k, n in hits:
        print(f"{k} {n}")
    print(f"{len(hits)} of {len(ix)} DEV documents")


if __name__ == "__main__":
    main()
