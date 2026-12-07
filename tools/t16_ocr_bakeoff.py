"""RUN T16 phase 2: OCR engines on the blind DEV scans (and the owner's scan probes
for speed). Same render (300 dpi) and the production reader of each engine.

    backend\.venv\Scripts\python.exe tools\t16_ocr_bakeoff.py"""
import json, os, re, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT):
    sys.path.insert(0, str(p))
from tests.harness import bootstrap as bs
bs.bootstrap()
import ocr_source as O
SET = ROOT / "local_docs" / "blindset"
man = [m for m in json.loads((SET / "manifest.json").read_text()) if m["split"] == "dev" and m["variant"] != "native"]
num = lambda s: re.findall(r"\d[\d,]*\.\d+|\d{3,}", s)
tot = {}
for m in man:
    t = json.loads((SET / f"{m['id']}.json").read_text(encoding="utf-8"))
    for pg in range(1, m["pages"] + 1):
        img = O.render_pdf_page(SET / f"{m['id']}.pdf", pg)
        from collections import Counter
        want = Counter(n for s in t["strings"] if s["page"] == pg for n in num(s["text"]))
        ww = Counter(w for s in t["strings"] if s["page"] == pg for w in re.findall(r"[A-Za-z]{3,}", s["text"]))
        for eng in ("tesseract", "rapidocr"):
            os.environ["OCR_ENGINE"] = eng
            t0 = time.perf_counter()
            words = O.OcrPageSource(img, page_number=pg).words()
            dt = time.perf_counter() - t0
            txt = " ".join(w["text"] for w in words)
            got, gw = Counter(num(txt)), Counter(re.findall(r"[A-Za-z]{3,}", txt))
            c = tot.setdefault(eng, Counter())
            c.update(pages=1, ms=int(dt * 1000), want=sum(want.values()), hit=sum((want & got).values()),
                     garbage=sum((got - want).values()), words=sum(ww.values()), whit=sum((ww & gw).values()),
                     wgarbage=sum(1 for w in gw if w not in ww and w != "RECEIVED"))
            print(m["id"], pg, eng, f"{dt:.1f}s numbers {sum((want & got).values())}/{sum(want.values())} garbage {sum((got-want).values())}", flush=True)
for eng, c in tot.items():
    print(f"{eng}: {c['pages']} pages, {c['ms']/c['pages']/1000:.1f} s/page, numbers {100*c['hit']/c['want']:.1f}% ({c['hit']}/{c['want']}), "
          f"number garbage {c['garbage']}, words {100*c['whit']/c['words']:.1f}%, garbage words {c['wgarbage']}")
