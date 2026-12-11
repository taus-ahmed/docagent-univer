r"""RUN T21: font names and sizes printed on a page with a sample of their text.

    python tools\t21_fonts.py SOURCE.pdf PAGE
"""
import sys
from collections import defaultdict

import pdfplumber

sys.stdout.reconfigure(encoding="utf-8")
got = defaultdict(list)
with pdfplumber.open(sys.argv[1]) as pdf:
    for c in pdf.pages[int(sys.argv[2]) - 1].chars:
        got[(c["fontname"], round(c["size"], 1))].append(c["text"])
for (f, s), t in sorted(got.items()):
    print(f, s, len(t), repr("".join(t)[:60]))
