"""RUN T21 7B: does a second PDF reader (pdfium) find text pdfplumber does not?
Prints the pdfium text of one page around a pattern.

    backend\\.venv\\Scripts\\python.exe tools\\t21_pdfium_text.py <pdf> <page 1-based> <regex>
"""
import re
import sys

import pypdfium2 as pdfium

sys.stdout.reconfigure(encoding="utf-8")
pdf = pdfium.PdfDocument(sys.argv[1])
page = pdf[int(sys.argv[2]) - 1]
text = page.get_textpage().get_text_range()
for m in re.finditer(sys.argv[3], text):
    print(repr(text[max(0, m.start() - 40): m.end() + 40]))
