"""RUN T14 (M1): every word the perception 'not drawn' rule removes, on
the 140 snapshot documents (tools/layout_snapshot.documents), listed by
document, with the page rendered at 300 dpi around the word so it can be
LOOKED at, and the ink inside the word's own box measured at 300 dpi (the
rule itself decides at 100 dpi).

    backend\\.venv\\Scripts\\python.exe tools\\t14_not_drawn.py OUTDIR

Writes OUTDIR/not_drawn.json (one entry per removed word: document, page,
text, box, colour, min grey and dark share in the box at 300 dpi, crop
file) and OUTDIR/crops/*.png (the word's box outlined in red, two line
heights of context). Uses the perception cache, so the run reads what the
engine reads. No model, no key.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))


def main(out: Path) -> None:
    import pdfplumber
    from PIL import ImageDraw
    import layout_snapshot as LS
    (out / "crops").mkdir(parents=True, exist_ok=True)
    docs = dict(LS.documents())
    rows, n_docs, n_pages = [], 0, 0
    for name, perc, err in LS.perceptions():
        if err:
            print(f"{name}: {err}")
            continue
        n_docs += 1
        gone = [(pg["page"], r) for pg in perc.get("pages", [])
                for r in pg.get("removed", []) if "not drawn" in r.get("reasons", [])]
        n_pages += len(perc.get("pages", []))
        if not gone:
            continue
        with pdfplumber.open(str(docs[name])) as pdf:
            for page_no, r in gone:
                pg = pdf.pages[page_no - 1]
                x0, top, x1, bottom = r["box"]
                h = max(4.0, bottom - top)
                ctx = (max(pg.bbox[0], x0 - 6 * h), max(pg.bbox[1], top - 2 * h),
                       min(pg.bbox[2], x1 + 6 * h), min(pg.bbox[3], bottom + 2 * h))
                im = pg.crop(ctx).to_image(resolution=300)
                rgb = im.original.convert("RGB")
                s = 300 / 72.0
                bx = (int((x0 - ctx[0]) * s), int((top - ctx[1]) * s),
                      int((x1 - ctx[0]) * s) + 1, int((bottom - ctx[1]) * s) + 1)
                # clamped to the rendered crop: a box reaching past the page
                # edge would otherwise be padded with black by PIL
                bx = (max(0, bx[0]), max(0, bx[1]), min(rgb.width, max(bx[2], bx[0] + 1)),
                      min(rgb.height, max(bx[3], bx[1] + 1)))
                box = rgb.convert("L").crop(bx)
                hist = box.histogram()
                n = max(1, sum(hist))
                lo, _hi = box.getextrema()
                ImageDraw.Draw(rgb).rectangle(bx, outline=(255, 0, 0), width=2)
                fn = f"{len(rows):03d}_{name.replace('/', '_')}_p{page_no}.png"
                rgb.save(out / "crops" / fn)
                rows.append({"doc": name, "page": page_no, "text": r["text"],
                             "box": [round(v, 1) for v in r["box"]],
                             "min_grey_300dpi": lo,
                             "dark_share_300dpi": round(sum(hist[:128]) / n, 4),
                             "non_paper_share_300dpi": round(sum(hist[:235]) / n, 4),
                             "crop": fn})
    (out / "not_drawn.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    by = {}
    for r in rows:
        by.setdefault(r["doc"], []).append(r)
    print(f"{n_docs} documents, {n_pages} pages, {len(rows)} words removed on {len(by)} documents")
    for d, rs in by.items():
        print(f"  {d}: " + ", ".join(
            f"p{r['page']} {r['text']!r} min{r['min_grey_300dpi']} dark{r['dark_share_300dpi']}"
            for r in rs))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
