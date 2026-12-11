"""RUN T21 Phase 4 step 3: on the DEV pages that have a text layer, the pictures
placed on the page and the words OCR reads in them that the layer has not -
text a reader of the page sees and no download holds.

    backend\\.venv\\Scripts\\python.exe tools\\t21_picture_regions.py OUT.json [--match TEXT]

Only pictures of 40 x 8 pt and more, up to 60% of the page; a word counts at
60% confidence with two letters or digits, when no word of the layer stands
on its place."""
import argparse
import contextlib
import hashlib
import io
import json
import pickle
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import fidelity_check as F  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--match", default="")
    a = ap.parse_args()
    F.boot()
    import pdfplumber
    import perception as P
    split = json.loads((ROOT / "docs/t20_check/split.json").read_text(encoding="utf-8"))["dev"]
    out, pages, pics = [], 0, 0
    for rel in split:
        rel = rel if isinstance(rel, str) else rel.get("rel") or rel.get("path")
        f = ROOT / rel
        if a.match not in rel or f.suffix.lower() != ".pdf" or not f.exists():
            continue
        cp = ROOT / "docs/t21_check/cache25" / \
            f"{hashlib.sha256(f.read_bytes()).hexdigest()[:24]}_v{P.PERCEPTION_VERSION}.pkl"
        if not cp.exists():
            continue
        with pdfplumber.open(f) as pdf:
            for p in pickle.loads(cp.read_bytes())["pages"]:
                ws = p.get("words") or []
                if not ws or sum(w.get("origin") == "ocr" for w in ws) > 0.5 * len(ws):
                    continue
                pages += 1
                pg = pdf.pages[p["page"] - 1]
                area = p["width"] * p["height"]
                boxes = [(i["x0"], i["top"], i["x1"], i["bottom"]) for i in pg.images
                         if i["x1"] - i["x0"] >= 40 and i["bottom"] - i["top"] >= 8
                         and (i["x1"] - i["x0"]) * (i["bottom"] - i["top"]) <= 0.6 * area]
                if not boxes:
                    continue
                pics += len(boxes)
                with contextlib.redirect_stdout(io.StringIO()):
                    r = P.ocr_words(str(f), p["page"], p["width"], p["height"])
                seen = r[0] if isinstance(r, tuple) else r
                got = []
                for w in seen or []:
                    x, y = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
                    if float(w.get("conf") or 0) < 60 or len(re.findall(r"[^\W_]", w["text"])) < 2:
                        continue
                    if not any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in boxes):
                        continue
                    if any(v["x0"] < w["x1"] and w["x0"] < v["x1"] and v["top"] < w["bottom"] and w["top"] < v["bottom"]
                           for v in ws):
                        continue
                    got.append([round(x / p["width"], 2), round(y / p["height"], 2), w["text"]])
                if got:
                    out.append({"rel": rel, "page": p["page"], "words": got})
                    print(f"{Path(rel).stem[:34]:34} p{p['page']} {len(got):4} words "
                          f"{sum(bool(re.search(r'[0-9]', g[2])) for g in got):3} figures:",
                          " ".join(g[2] for g in got)[:110], flush=True)
    Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{pages} pages with a text layer, {pics} pictures, {len(out)} pages with unread words")


if __name__ == "__main__":
    main()
