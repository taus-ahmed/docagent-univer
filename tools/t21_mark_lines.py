"""RUN T21 Phase 3: for documents of a build index whose name starts with one of
the given prefixes, print the printed text lines (pdfplumber) that hold a pair
mark ('|', middle dot, bullet), with the x gap on each side of the mark.

    backend\\.venv\\Scripts\\python.exe tools\\t21_mark_lines.py INDEX_DIR PREFIX [PREFIX ...]"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pdfplumber

sys.stdout.reconfigure(encoding="utf-8")
MARKS = {"|", "·", "•"}


def source_of(entry):
    if isinstance(entry, dict):
        for k in ("source", "src", "path", "file"):
            if k in entry:
                return entry[k]
    return entry if isinstance(entry, str) else None


def main():
    idx = json.loads((Path(sys.argv[1]) / "index.json").read_text(encoding="utf-8"))
    prefixes = sys.argv[2:]
    for name, entry in idx.items():
        if not any(name.startswith(p) for p in prefixes):
            continue
        src = source_of(entry)
        if not src or not str(src).lower().endswith(".pdf"):
            print(name, "no pdf source", str(entry)[:80])
            continue
        print("==", name)
        with pdfplumber.open(src) as pdf:
            for pno, page in enumerate(pdf.pages, 1):
                words = page.extract_words(keep_blank_chars=False, use_text_flow=False)
                lines = {}
                for w in words:
                    lines.setdefault(round(w["top"]), []).append(w)
                for top in sorted(lines):
                    ws = sorted(lines[top], key=lambda w: w["x0"])
                    if not any(w["text"] in MARKS for w in ws):
                        continue
                    parts = []
                    for i, w in enumerate(ws):
                        if w["text"] in MARKS:
                            gl = w["x0"] - ws[i - 1]["x1"] if i else None
                            gr = ws[i + 1]["x0"] - w["x1"] if i + 1 < len(ws) else None
                            parts.append(f"[{w['text']} {gl and round(gl, 1)}/{gr and round(gr, 1)}]")
                        else:
                            parts.append(w["text"])
                    print(f"  p{pno} y{top}: {' '.join(parts)[:150]}")


if __name__ == "__main__":
    main()
