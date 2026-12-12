"""RUN T21 Phase 3: print the text-layer lines of a PDF page (pdfplumber,
words grouped by top) with each word's x0-x1, first N lines.

    backend\.venv\Scripts\python.exe tools\t21_pdf_lines.py FILE.pdf [PAGE] [N]"""
import sys

import pdfplumber

sys.stdout.reconfigure(encoding="utf-8")
path = sys.argv[1]
pno = int(sys.argv[2]) if len(sys.argv) > 2 else 1
n = int(sys.argv[3]) if len(sys.argv) > 3 else 12
with pdfplumber.open(path) as pdf:
    words = pdf.pages[pno - 1].extract_words(keep_blank_chars=False, use_text_flow=False)
lines = {}
for w in words:
    lines.setdefault(round(w["top"]), []).append(w)
for top in sorted(lines)[:n]:
    ws = sorted(lines[top], key=lambda w: w["x0"])
    print(top, " ".join(f"{w['text']}[{w['x0']:.0f}-{w['x1']:.0f}]" for w in ws)[:300])
