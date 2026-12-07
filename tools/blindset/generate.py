"""Generate the RUN T16 blind set (deterministic).

    local_docs\\t16\\venv-tools\\Scripts\\python.exe tools\\blindset\\generate.py

(a tools venv with reportlab, pillow, numpy, pypdfium2, pypdf). Writes
local_docs/blindset/<id>.pdf + <id>.json (truth + template) and manifest.json.
The split is fixed by layout number: 0, 2, 4 = dev; 1, 3, 5 = sealed."""
from __future__ import annotations

import io
import json
import random
import sys
from pathlib import Path

import numpy as np
import pypdfium2
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas

sys.path.insert(0, str(Path(__file__).resolve().parent))
from draw import Doc  # noqa: E402
from shapes import SHAPES  # noqa: E402
import templates as TP  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "local_docs" / "blindset"
FONT = ["helv", "times", "helv", "cour", "helv", "times"]
CUR = {"S5": ["USD", "AED", "GBP", "USD", "EUR", "EUR"], "S2": ["USD", "GBP", "USD", "AED", "EUR", "USD"],
       "S4": ["USD", "GBP", "AED", "USD", "EUR", "AED"]}
NEG = ["paren", "minus", "trail", "minus", "paren", "minus"]
DF = ["%m/%d/%Y", "%d %b %Y", "%B %d, %Y", "%Y-%m-%d", "%d-%b-%Y", "%m/%d/%Y"]


def make(doc_id, shape, v, seed):
    p = OUT / f"{doc_id}.pdf"
    d = Doc(p, doc_id, shape, seed, size="A4" if v in (1, 4) else "letter", font=FONT[v],
            cur=CUR.get(shape, ["USD"] * 6)[v], neg=NEG[v], datefmt=DF[v], sym=shape not in ("S1", "S3", "S6"))
    SHAPES[shape](d, v)
    t = d.done()
    kind = TP.KINDS[shape][v]
    t["template"] = TP.build(t, kind)
    return t


#: (px width, rotation, noise sigma, jpeg quality, circled value, stamp)
DEG = [(1000, 0.0, 4, 70, True, False), (1250, 0.8, 6, 55, False, True), (1700, -1.5, 8, 60, True, False),
       (1000, 0.5, 5, 60, False, False), (1400, 3.0, 6, 70, False, True), (1650, 0.0, 10, 45, True, True)]


def scan(src, out, deg, seed, truth, wrong_layer=False):
    w, rot, noise, q, circle, stamp = deg
    rng, r = np.random.default_rng(seed), random.Random(seed)
    pdf, pages, sizes = pypdfium2.PdfDocument(str(src)), [], []
    for n in range(len(pdf)):
        pg = pdf[n]
        W, H = pg.get_size()
        sizes.append((W, H))
        k = w / W
        im = pg.render(scale=k).to_pil().convert("RGB")
        dr = ImageDraw.Draw(im)
        money = [s for s in truth["strings"] if s["page"] == n + 1 and any(c.isdigit() for c in s["text"]) and "." in s["text"]]
        if circle and money and n == 0:
            b = [x * k for x in r.choice(money)["box"]]
            dr.ellipse([b[0] - 8, b[1] - 6, b[2] + 8, b[3] + 5], outline=(40, 60, 190), width=max(2, w // 500))
        if stamp and n == 0:
            f = ImageFont.load_default(size=w // 14)
            dr.text((w * .30, H * k * .62), "RECEIVED", fill=(225, 170, 170), font=f)
        if rot:
            im = im.rotate(rot, resample=Image.BICUBIC, expand=False, fillcolor=(250, 250, 248))
        a = np.asarray(im.filter(ImageFilter.GaussianBlur(.4)), dtype=np.float32)
        a = np.clip(a * .97 + 4 + rng.normal(0, noise, a.shape), 0, 255).astype(np.uint8)
        buf = io.BytesIO()
        Image.fromarray(a).save(buf, "JPEG", quality=q)
        pages.append(Image.open(buf).copy())
    tmp = io.BytesIO()
    c = canvas.Canvas(tmp, invariant=1)
    from reportlab.lib.utils import ImageReader
    for n, (im, (W, H)) in enumerate(zip(pages, sizes)):
        c.setPageSize((W, H))
        c.drawImage(ImageReader(im), 0, 0, W, H)
        if wrong_layer:
            t = c.beginText()
            t.setTextRenderMode(3)
            for s in truth["strings"]:
                if s["page"] != n + 1:
                    continue
                bad = "".join(str((int(ch) + 3) % 10) if ch.isdigit() and r.random() < .5 else ch for ch in s["text"])
                t.setFont("Helvetica", s["size"])
                t.setTextOrigin(s["box"][0], H - s["box"][3] + 2)
                t.textOut(bad)
            c.drawText(t)
        c.showPage()
    c.save()
    out.write_bytes(tmp.getvalue())


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    man = []

    def save(t, shape, v, variant):
        t["split"] = "dev" if v % 2 == 0 else "sealed"
        t["variant"] = variant
        t["shape"] = shape
        (OUT / f"{t['id']}.json").write_text(json.dumps(t, indent=1, ensure_ascii=False), encoding="utf-8")
        man.append({"id": t["id"], "shape": shape, "v": v, "split": t["split"], "variant": variant,
                    "pages": t["pages"], "template": t["template"]["kind"]})
    for si, shape in enumerate(SHAPES):
        for v in range(6):
            t = make(f"{shape}-{v}", shape, v, 7000 + si * 100 + v)
            save(t, shape, v, "native")
            if shape != "other" and v in (0, 1, 4):
                s = json.loads(json.dumps(t))
                s["id"] = f"{shape}-{v}s"
                wrong = (shape, v) in (("S2", 0), ("S4", 1), ("S5", 4))
                scan(OUT / f"{t['id']}.pdf", OUT / f"{s['id']}.pdf", DEG[(si + v) % 6], si * 10 + v, t, wrong)
                save(s, shape, v, "scan+wrong text layer" if wrong else "scan")
    for v, shape in enumerate(["S5", "S2", "S4", "S1", "S3", "S7"]):      # S8: scanned only
        t = make(f"S8-{v}", shape, (v + 1) % 6, 9100 + v)
        src = OUT / f"S8-{v}.native.pdf"
        (OUT / f"S8-{v}.pdf").replace(src)
        scan(src, OUT / f"S8-{v}.pdf", DEG[v], 900 + v, t)
        t["content_shape"] = shape
        save(t, "S8", v, "scan")
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    print(len(man), "documents;", sum(m["split"] == "dev" for m in man), "dev")


if __name__ == "__main__":
    main()
