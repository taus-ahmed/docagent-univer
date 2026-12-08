"""Generate the RUN T17 blind set v2 (deterministic apart from Edge's PDF ids).

    local_docs\\t16\\venv-tools\\Scripts\\python.exe tools\\blindset\\v2\\generate.py

54 native or scanned documents (6 per shape + 6 other; S8 = scans) + scan variants.
v 0-2 are HTML printed by Edge, v 3-5 reportlab. dev = 0, 2, 4; sealed = 1, 3, 5."""
from __future__ import annotations

import io
import json
import random
import sys
from pathlib import Path

import cv2
import numpy as np
import pdfplumber
import pypdfium2
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import shapes_html  # noqa: E402
import shapes_rl  # noqa: E402
import templates as TP  # noqa: E402
from draw import Doc  # noqa: E402
from html_doc import H  # noqa: E402

ROOT = HERE.parents[2]
OUT = ROOT / "local_docs" / "blindset_v2"
DF = ["%d/%m/%Y", "%B %d, %Y", "%d %b %Y", "%Y-%m-%d", "%m/%d/%Y", "%d-%b-%Y"]
KINDS = {"S1": ["kv_table", "syn", "two_label", "kv_table", "two_label", "syn"], "S2": ["syn", "stacked", "kv_table", "kv_table", "header_only", "syn"],
         "S3": ["matrix", "kv_table", "header_only", "matrix", "kv_table", "header_only"], "S4": ["syn", "sheets", "side", "kv_table", "stacked", "syn"],
         "S5": ["syn", "kv_table", "kv_table", "stacked", "spacer", "syn"], "S6": ["header_only", "kv_table", "header_only", "kv_table", "header_only", "spacer"],
         "S7": ["kv_table"] * 6, "other": ["header_only", "side", "kv_table", "kv_table", "kv_table", "header_only"]}


def make(doc_id, shape, v, seed):
    p = OUT / f"{doc_id}.pdf"
    if v < 3:
        h = H(p, doc_id, shape, seed, cur="USD" if v != 1 else "GBP", style=["us", "minus", "us"][v], datefmt=DF[v],
              landscape=shape == "S6" and v == 2, font=["Segoe UI", "Georgia", "Arial"][v])
        shapes_html.SHAPES[shape](h, v)
        t = h.done()
        with pdfplumber.open(p) as pdf:               # where the figures landed (for ink and circles)
            t["figures"] = [{"page": n, "box": [w["x0"], w["top"], w["x1"], w["bottom"]]} for n, pg in enumerate(pdf.pages, 1)
                            for w in pg.extract_words() if any(c.isdigit() for c in w["text"]) and "." in w["text"]]
    else:
        d = Doc(p, doc_id, shape, seed, size="A4" if v == 4 else "letter", font=["cour", "helv", "times"][v - 3], cur=["USD", "EUR", "GBP"][v - 3],
                neg=["minus", "paren", "trail"][v - 3], datefmt=DF[v], sym=False)
        shapes_rl.SHAPES[shape](d, v)
        t = d.done()
        t["renderer"] = "reportlab"
        t["figures"] = [{"page": s["page"], "box": s["box"]} for s in t["strings"] if any(c.isdigit() for c in s["text"]) and "." in s["text"]]
    t["template"] = TP.build(t, KINDS[shape][v])
    return t


#: name: (dpi, rotation, jpeg quality, effects)
DEG = [("photo", 150, 1.2, 60, "persp shadow"), ("fold", 130, 0.8, 55, "fold noise"), ("stamp", 120, -1.0, 60, "stamp ink"), ("low", 100, 0.6, 50, "noise circle"),
       ("turn", 150, 4.2, 60, "noise"), ("hidden", 140, 0.5, 60, "noise wrong"), ("twice", 130, -1.5, 45, "twice noise"), ("phone2", 140, -2.2, 45, "persp shadow circle"),
       ("crease", 110, 0.9, 50, "fold ink"), ("grey", 150, -4.0, 40, "shadow noise"), ("marked", 125, 1.6, 55, "circle stamp ink"), ("faxed", 110, 0.0, 70, "fax noise")]


def scan(src, out, deg, seed, truth):
    _n, dpi, rot, q, fx = deg
    rng, r = np.random.default_rng(seed), random.Random(seed)
    pdf, pages, sizes = pypdfium2.PdfDocument(str(src)), [], []
    for n in range(len(pdf)):
        W, H_ = pdf[n].get_size()
        sizes.append((W, H_))
        k = dpi / 72
        im = pdf[n].render(scale=k).to_pil().convert("RGB")
        dr = ImageDraw.Draw(im)
        figs = [f for f in truth["figures"] if f["page"] == n + 1]
        w, h = im.size
        if "circle" in fx and figs:
            b = [x * k for x in r.choice(figs)["box"]]
            dr.ellipse([b[0] - 9, b[1] - 6, b[2] + 9, b[3] + 5], outline=(190, 30, 30), width=3)
        if "ink" in fx and figs:                      # a pen stroke and a tick beside and under figures
            for f in r.sample(figs, min(2, len(figs))):
                b = [x * k for x in f["box"]]
                dr.line([(b[0] - 6, b[3] + 2), (b[2] + 10, b[3] - 1)], fill=(30, 40, 150), width=2)
                dr.line([(b[2] + 4, b[1] + 6), (b[2] + 9, b[3]), (b[2] + 22, b[1] - 8)], fill=(30, 40, 150), width=2)
        if "stamp" in fx and n == 0:
            f = ImageFont.load_default(size=w // 12)
            lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
            ImageDraw.Draw(lay).text((w * .34, h * .30), "RECEIVED", fill=(200, 40, 40, 90), font=f)
            im = Image.alpha_composite(im.convert("RGBA"), lay.rotate(12, center=(w / 2, h / 3))).convert("RGB")
        a = np.asarray(im, dtype=np.float32)
        if "fax" in fx:
            g = cv2.GaussianBlur(a.mean(axis=2), (3, 3), 0)
            a = np.repeat(np.where(g + rng.normal(0, 14, g.shape) > 165, 252, 25)[:, :, None], 3, axis=2).astype(np.float32)
        if rot:
            M = cv2.getRotationMatrix2D((w / 2, h / 2), rot, 1.0)
            a = cv2.warpAffine(a, M, (w, h), flags=cv2.INTER_CUBIC, borderValue=(246, 245, 240))
        if "persp" in fx:
            e = .025
            s = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
            t = np.float32([[w * r.uniform(0, e), h * r.uniform(0, e)], [w * (1 - r.uniform(0, e)), h * r.uniform(0, e)], [w * (1 - r.uniform(0, e)), h * (1 - r.uniform(0, e))], [w * r.uniform(0, e), h * (1 - r.uniform(0, e))]])
            a = cv2.warpPerspective(a, cv2.getPerspectiveTransform(s, t), (w, h), flags=cv2.INTER_CUBIC, borderValue=(120, 110, 100))
        if "fold" in fx:
            for y in (h // 3, 2 * h // 3):
                a[y - 2:y + 1] *= .72
                a[y + 1:y + 4] = np.minimum(255, a[y + 1:y + 4] * 1.08)
        if "shadow" in fx:
            gx = np.linspace(1.0, r.uniform(.55, .7), w)[None, :, None]
            gy = np.linspace(r.uniform(.85, 1), 1.0, h)[:, None, None]
            a = a * gx * gy
        a = cv2.GaussianBlur(a, (0, 0), .55)
        if "noise" in fx:
            a = a + rng.normal(0, 8, a.shape)
        for _ in range(2 if "twice" in fx else 1):
            buf = io.BytesIO()
            Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(buf, "JPEG", quality=q)
            a = np.asarray(Image.open(buf).convert("RGB"), dtype=np.float32)
            if "twice" in fx:
                a = cv2.resize(cv2.resize(a, None, fx=.85, fy=.85, interpolation=cv2.INTER_AREA), (w, h), interpolation=cv2.INTER_CUBIC)
        pages.append(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)))
    tmp = io.BytesIO()
    c = canvas.Canvas(tmp, invariant=1)
    with pdfplumber.open(src) as pl:
        for n, (im, (W, H_)) in enumerate(zip(pages, sizes)):
            c.setPageSize((W, H_))
            jb = io.BytesIO()
            im.save(jb, "JPEG", quality=q)
            c.drawImage(ImageReader(Image.open(jb)), 0, 0, W, H_)
            if "wrong" in fx:
                t = c.beginText()
                t.setTextRenderMode(3)
                t.setFont("Helvetica", 8)
                for wd in pl.pages[n].extract_words():
                    t.setTextOrigin(wd["x0"], H_ - wd["bottom"] + 2)
                    t.textOut("".join(str((int(ch) + 4) % 10) if ch.isdigit() and r.random() < .5 else ch for ch in wd["text"] if ord(ch) < 256))
                c.drawText(t)
            c.showPage()
    c.save()
    out.write_bytes(tmp.getvalue())


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    man = []

    def save(t, shape, v, variant):
        t.update(split="dev" if v % 2 == 0 else "sealed", variant=variant, shape=shape)
        (OUT / f"{t['id']}.json").write_text(json.dumps(t, indent=1, ensure_ascii=False), encoding="utf-8")
        man.append({"id": t["id"], "shape": shape, "v": v, "split": t["split"], "variant": variant, "pages": t["pages"],
                    "template": t["template"]["kind"], "renderer": t["renderer"]})
    for si, shape in enumerate(shapes_html.SHAPES):
        for v in range(6):
            t = make(f"V{shape}-{v}", shape, v, 17000 + si * 100 + v)
            save(t, shape, v, "native")
    # scans: fresh contents (new seeds); dev and sealed get the same kinds of damage on other pages
    n = 0
    for v, shape in enumerate(["S5", "S4", "S2", "S1", "S3", "S7"]):
        src = OUT / f"VS8-{v}.native.pdf"
        t = make(f"VS8-{v}", shape, v, 27100 + v)
        (OUT / f"VS8-{v}.pdf").replace(src)
        scan(src, OUT / f"VS8-{v}.pdf", DEG[v], 400 + v, t)
        save(t, "S8", v, f"scan {DEG[v][0]}")
    for k, (shape, v) in enumerate([("S4", 0), ("S2", 1), ("S1", 2), ("S5", 3), ("S2", 4), ("S4", 5), ("S3", 0), ("S4", 1), ("S5", 2), ("S1", 3), ("S3", 4), ("S2", 5),
                                    ("other", 0), ("S5", 1), ("S7", 2), ("S4", 3), ("S5", 4), ("S3", 5)]):
        t = make(f"VX{k}", shape, v, 37100 + k)
        src = OUT / f"VX{k}.native.pdf"
        (OUT / f"VX{k}.pdf").replace(src)
        deg = DEG[(k * 5 + 6) % 12]
        scan(src, OUT / f"VX{k}.pdf", deg, 600 + k, t)
        save(t, "S8", v, f"scan {deg[0]}")
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    print(len(man), "documents;", sum(m["split"] == "dev" for m in man), "dev;", sum(m["pages"] for m in man if "scan" in m["variant"]), "scan pages,",
          sum(m["pages"] for m in man if "scan" in m["variant"] and m["split"] == "sealed"), "sealed")


if __name__ == "__main__":
    main()
