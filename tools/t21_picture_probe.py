"""RUN T21 Phase 4: why a word printed inside a picture is not on the
picture's page. Prints the picture areas of one page (`picture_text.areas`)
and every word the page's OCR reads in a band of y, with whether it falls in
an area and whether a layer word covers it.

    backend\\.venv\\Scripts\\python.exe tools\\t21_picture_probe.py KEY-PREFIX PAGE Y0 Y1
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import t21_spot_try as T  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    key, page, y0, y1 = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
    T._boot()
    import json
    import pdfplumber
    import picture_text as PT
    import perception as P
    from t20_dev_build import resolve
    idx = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
    rel = next(r for r in idx.get("dev") or [] if Path(r).name.startswith(key))
    path = str(resolve(rel))
    with pdfplumber.open(path) as pdf:
        pg = pdf.pages[page - 1]
        layer = [w for w in pg.extract_words()]
        boxes = PT.areas(pg, layer)
        print("areas", boxes, "page", pg.width, pg.height)
    with contextlib.redirect_stdout(io.StringIO()):
        seen, _rec = P.ocr_words(path, page, float(pg.width), float(pg.height)) if hasattr(P, "ocr_words") else ([], {})
    for w in sorted(seen, key=lambda w: (w["top"], w["x0"])):
        if y0 <= w["top"] <= y1:
            inside = [i for i, b in enumerate(boxes) if PT._in(w, b)]
            cover = any(PT._over(w, v) for v in layer)
            print(f"x{w['x0']:.0f}-{w['x1']:.0f} y{w['top']:.0f}-{w['bottom']:.0f} c{float(w.get('conf') or 0):.0f} "
                  f"area{inside} covered={cover} {w['text']}")


if __name__ == "__main__":
    main()
