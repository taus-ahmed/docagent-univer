"""RUN T21 7B: the raw pdfplumber characters of one page in a box (every glyph,
hidden or not), with font, size, colour; and whether the engine's hidden-text
filter keeps each one.

    backend\\.venv\\Scripts\\python.exe tools\\t21_raw_chars.py <pdf> <page 1-based> x0 x1 top bottom
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.stdout.reconfigure(encoding="utf-8")

import pdfplumber  # noqa: E402

pdf, pno = sys.argv[1], int(sys.argv[2])
x0, x1, t0, t1 = (float(v) for v in sys.argv[3:7])
with pdfplumber.open(pdf) as doc:
    page = doc.pages[pno - 1]
    chars = [c for c in page.chars
             if x0 <= c["x0"] <= x1 and t0 <= c["top"] <= t1]
    kept = None
    try:
        from engine import hidden_text as H
        fn = getattr(H, "visible_chars", None) or getattr(H, "filter_chars", None)
        if fn:
            kept = {id(c) for c in fn(page, chars)} if fn else None
    except Exception as exc:  # a probe: say why the filter was not asked
        print("hidden_text not asked:", exc)
    for c in sorted(chars, key=lambda c: (round(c["top"]), c["x0"])):
        flag = "" if kept is None else (" KEPT" if id(c) in kept else " HIDDEN")
        print(f"{c['x0']:7.1f} {c['top']:6.1f} {c['text']!r:6} {c['fontname'][:28]:28} "
              f"{c['size']:5.2f} fill={c.get('non_stroking_color')}{flag}")
