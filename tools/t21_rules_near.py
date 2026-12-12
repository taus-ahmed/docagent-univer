"""RUN T21 7B: the drawn vertical and horizontal rules (lines, thin rects, rect
edges) of one page that cross a band of heights.

    backend\\.venv\\Scripts\\python.exe tools\\t21_rules_near.py <pdf> <page 1-based> top bottom
"""
import sys

import pdfplumber

sys.stdout.reconfigure(encoding="utf-8")
pdf, pno = sys.argv[1], int(sys.argv[2])
t0, t1 = float(sys.argv[3]), float(sys.argv[4])
with pdfplumber.open(pdf) as doc:
    page = doc.pages[pno - 1]
    vert, horiz = set(), set()
    for e in page.edges:
        if e["top"] <= t1 and e["bottom"] >= t0:
            if e["orientation"] == "v":
                vert.add((round(e["x0"], 1), round(e["top"], 1), round(e["bottom"], 1)))
            elif t0 <= e["top"] <= t1:
                horiz.add((round(e["top"], 1), round(e["x0"], 1), round(e["x1"], 1)))
    print("vertical rules crossing", t0, "-", t1, ":", len(vert))
    for v in sorted(vert):
        print("  x", v[0], "y", v[1], "-", v[2])
    print("horizontal rules inside:", len(horiz))
    for h in sorted(horiz)[:30]:
        print("  y", h[0], "x", h[1], "-", h[2])
    print("rects:", sum(1 for r in page.rects if r["top"] <= t1 and r["bottom"] >= t0))
