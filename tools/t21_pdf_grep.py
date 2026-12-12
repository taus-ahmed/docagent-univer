r"""RUN T21 P3: the words of a PDF (pdfplumber) on lines matching a pattern, per
page, with top/bottom and x0-x1 of each word on that line.

    backend\.venv\Scripts\python.exe tools\t21_pdf_grep.py FILE.pdf REGEX"""
import re
import sys

import pdfplumber

sys.stdout.reconfigure(encoding="utf-8")
pat = re.compile(sys.argv[2])
with pdfplumber.open(sys.argv[1]) as pdf:
    for n, page in enumerate(pdf.pages, 1):
        words = page.extract_words(extra_attrs=["size"])
        lines = {}
        for w in words:
            lines.setdefault(round(w["top"]), []).append(w)
        for top in sorted(lines):
            ws = sorted(lines[top], key=lambda w: w["x0"])
            if pat.search(" ".join(w["text"] for w in ws)):
                print(f"p{n} " + " ".join(f"{w['text']}[{w['x0']:.0f}-{w['x1']:.0f} t{w['top']:.1f} b{w['bottom']:.1f} s{w['size']:.1f}]" for w in ws)[:600])
