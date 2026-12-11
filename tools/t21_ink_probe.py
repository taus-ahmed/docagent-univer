"""RUN T21 Phase 4: the words of the scanned DEV pages that `two_readers._inked`
used to say coloured ink runs over, and `two_readers._ink_apart` of each: the
share of its box that is ink standing on its own (INK_APART and more = ink).

    backend\\.venv\\Scripts\\python.exe tools\\t21_ink_probe.py OUTDIR [--match TEXT]

One line a document: words, inked before, inked now, the spread. OUTDIR gets a
picture a document of up to 24 of these words, the lowest share first."""
import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import t21_spot_try as ST  # noqa: E402


def one(rel, out):
    ST._boot()
    import numpy as np
    import ocr_rapid
    import ocr_source as O
    import two_readers as T
    from PIL import Image
    import fidelity_check as F
    from app.services.excel_organized import _image_as_pdf
    src = ST.resolve(rel)
    path = str(src)
    if not path.lower().endswith(".pdf"):
        path = _image_as_pdf(path)
    import hashlib
    import pickle
    import perception as P
    h = hashlib.sha256(Path(src).read_bytes()).hexdigest()[:24]
    cp = F.CACHE / f"{h}_v{P.PERCEPTION_VERSION}.pkl"
    if not cp.exists():
        cp = ROOT / "docs/t21_check/cache25" / cp.name
    got, total = [], 0
    for p in pickle.loads(cp.read_bytes())["pages"]:
        ws = [w for w in p["words"] if w.get("origin") == "ocr"]
        if not ws:
            continue
        total += len(ws)
        with contextlib.redirect_stdout(io.StringIO()):
            img, _d, _a = ocr_rapid.read(O.render_pdf_page(path, p["page"]))
        sx, sy = p["width"] / img.width, p["height"] / img.height
        T.INK_APART, keep = -1.0, T.INK_APART
        ink = T._inked(img, ws, sx, sy)
        T.INK_APART = keep
        hsv = np.asarray(img.convert("HSV"))
        for w in ws:
            if w["id"] not in ink:
                continue
            y0, y1 = int(w["top"] / sy), int(w["bottom"] / sy) + 1
            x0, x1 = int(w["x0"] / sx), int(w["x1"] / sx) + 1
            b = hsv[y0:y1, x0:x1]
            colour = (b[..., 1] > 45) & (b[..., 2] > 110)
            dark = (b[..., 2] < 110).astype("uint8")
            away = T._ink_apart(np.asarray(img)[y0:y1, x0:x1])
            got.append((away, p["page"], w["text"], float(colour.mean()), float(dark.mean()), b.shape[0],
                        img.crop((max(0, x0 - 60), max(0, y0 - 12), x1 + 60, y1 + 12))))
    got.sort(key=lambda g: g[0])
    if got:
        pics = got[:: max(1, len(got) // 24)][:24]
        sheet = Image.new("RGB", (900, 60 * len(pics)), "white")
        for i, g in enumerate(pics):
            c = g[6]
            sheet.paste(c.resize((min(880, int(c.width * 54 / c.height)), 54)), (0, 60 * i))
        sheet.save(Path(out) / (Path(rel).stem + ".png"))
    return {"rel": rel, "words": total, "inked": [(round(g[0], 4),) + g[1:3] + (round(g[3], 3), round(g[4], 3), g[5])
                                                  for g in got]}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--match", default="")
    a = ap.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    for rel in json.loads((ROOT / "docs/t21_check/scan_docs.json").read_text(encoding="utf-8")):
        if a.match not in rel:
            continue
        r = one(rel, a.out)
        n = len(r["inked"])
        (Path(a.out) / (Path(rel).stem + ".json")).write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
        if n:
            q = [r["inked"][int(n * f)][0] for f in (0, .25, .5, .75)] + [r["inked"][-1][0]]
            print(f"{Path(rel).stem[:36]:36} words {r['words']:5} inked {n:4} now {sum(x[0] >= 0.015 for x in r['inked']):4} apart {q}", flush=True)


if __name__ == "__main__":
    main()
