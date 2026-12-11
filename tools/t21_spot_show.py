"""RUN T21 Phase 4: the spots of given first readings, cut from the page as the
readers see it, one under another in a PNG (to be looked at).

    backend\\.venv\\Scripts\\python.exe tools\\t21_spot_show.py DOUBT.json OUT.png TEXT [TEXT ...]"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import t21_spot_try as ST  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    d, out, wants = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), sys.argv[2], sys.argv[3:]
    ST._boot()
    import ocr_rapid
    import ocr_source as O
    from PIL import Image
    from app.services.excel_organized import _image_as_pdf
    path = str(ST.resolve(d["rel"]))
    if not path.lower().endswith(".pdf"):
        path = _image_as_pdf(path)
    pics = []
    for p in d["pages"]:
        ws = [w for w in p["words"] if str(w["text"]) in wants]
        if not ws:
            continue
        img, _d, _a = ocr_rapid.read(O.render_pdf_page(path, p["page"]))
        sx, sy = p["width"] / img.width, p["height"] / img.height
        for w in ws:
            h = w["bottom"] - w["top"]
            c = img.crop((max(0, int((w["x0"] - 6 * h) / sx)), max(0, int((w["top"] - .7 * h) / sy)),
                          min(img.width, int((w["x1"] + 6 * h) / sx)), min(img.height, int((w["bottom"] + .7 * h) / sy))))
            pics.append(c.resize((int(c.width * 90 / c.height), 90)))
            print(len(pics), p["page"], w["text"])
    sheet = Image.new("RGB", (max(c.width for c in pics), 96 * len(pics)), "red")
    for i, c in enumerate(pics):
        sheet.paste(c, (0, 96 * i))
    sheet.save(out)


if __name__ == "__main__":
    main()
