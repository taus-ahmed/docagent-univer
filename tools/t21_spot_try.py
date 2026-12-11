"""RUN T21 Phase 4: the re-reading ladder (engine/spot_readings) tried on every
doubtful figure of the scanned DEV pages, and judged against the DIGITAL
original of the scan where one is on disk.

    backend\\.venv\\Scripts\\python.exe tools\\t21_spot_try.py DOUBT_DIR OUT_DIR
    backend\\.venv\\Scripts\\python.exe tools\\t21_spot_try.py DOUBT_DIR OUT_DIR --judge [--show 40]

DOUBT_DIR is what tools/t21_scan_doubt.py wrote. The first form reads the
spots (slow, in parallel) and keeps every reading; --judge is quick. The truth
of a spot: the word the original's text layer prints there, found by lining
the two pages up on the words both read alike. The truth is only compared
with, never given to the engine."""
from __future__ import annotations

import argparse
import collections
import contextlib
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from t20_dev_build import resolve  # noqa: E402
from t21_pool import FLAG, default_workers, run_pool, worker_loop  # noqa: E402

_ready = False


def _boot():
    global _ready
    if not _ready:
        with contextlib.redirect_stdout(io.StringIO()):
            from tests.harness import bootstrap as bs
            bs.bootstrap()
        _ready = True


def is_fig(t):
    return bool(re.search(r"\d", str(t)))


def one(task):
    _boot()
    import ocr_rapid
    import ocr_source as O
    import spot_readings as SR
    from app.services.excel_organized import _image_as_pdf
    d = json.loads(Path(task["src"]).read_text(encoding="utf-8"))
    path = str(resolve(d["rel"]))
    with contextlib.redirect_stdout(io.StringIO()):
        if not path.lower().endswith(".pdf"):
            path = _image_as_pdf(path)
        out = []
        for p in d["pages"]:
            by = {w["id"]: w for w in p["words"]}
            ask = [by[b["id"]] for b in p["doubt"] if b["id"] in by and is_fig(b["text"])]
            if not ask:
                continue
            img, _d, _a = ocr_rapid.read(O.render_pdf_page(path, p["page"]))
            got = SR.read_spots(img, ask, p["width"] / img.width, p["height"] / img.height, p["words"])
            out.append({"page": p["page"], "spots": {str(k): v for k, v in got.items()}})
    Path(task["out"]).write_text(json.dumps(out), encoding="utf-8")
    return {"ok": True}


def twin(rel: str):
    p = Path(rel)
    m = re.match(r"(?:scan|photo)_(.+)$", p.name)
    name = p.name.replace(".scan.pdf", ".pdf") if p.name.endswith(".scan.pdf") else \
        m[1] if m and "scans_made" in rel else ""
    if name:
        for root in ("local_docs/DocAgent_testdocs", "docs/t19_input/Tests3", "local_docs"):
            for q in (ROOT / root).rglob(name):
                return q
    return None


def _norm(t):
    return re.sub(r"\s+", "", str(t)).casefold()


def digital_page(q) -> bool:
    """A twin page is a DIGITAL original only when perception does not read it
    as a scan and most of its words come from the text layer. A PDF whose text
    layer was itself made by OCR is a scan with a layer; its words are one more
    reading, not the truth (run 33: the isu twin)."""
    if ((q.get("quality") or {}).get("source")) == "ocr":
        return False
    ws = q.get("words") or []
    text = sum(1 for w in ws if w.get("origin") == "text")
    return bool(ws) and text > len(ws) / 2


def truth(p, digital):
    """{word id: what the original prints there} for the words of scan page `p`."""
    import numpy as np
    best = None
    for q in digital["pages"]:
        if not digital_page(q):
            continue
        words = [w for w in q.get("words") or [] if w.get("origin") != "ocr"]
        one_s, one_d = collections.Counter(_norm(w["text"]) for w in p["words"]), collections.Counter(_norm(w["text"]) for w in words)
        d = {_norm(w["text"]): w for w in words}
        pairs = [(w, d[_norm(w["text"])]) for w in p["words"]
                 if len(_norm(w["text"])) >= 3 and one_s[_norm(w["text"])] == 1 and one_d.get(_norm(w["text"])) == 1]
        if len(pairs) >= 8 and (best is None or len(pairs) > len(best[0])):
            best = (pairs, words)
    if best is None:
        return {}
    pairs, words = best
    mid = lambda w: ((float(w["x0"]) + float(w["x1"])) / 2, (float(w["top"]) + float(w["bottom"])) / 2)
    A = np.array([[*mid(a), 1.0] for a, _b in pairs])
    B = np.array([mid(b) for _a, b in pairs])
    keep = np.ones(len(A), bool)
    for _ in range(4):
        M, *_x = np.linalg.lstsq(A[keep], B[keep], rcond=None)
        err = np.abs(A @ M - B).max(axis=1)
        keep = err <= max(3.0, 2.5 * float(np.median(err[keep])))
    out = {}
    for w in p["words"]:
        x, y = np.array([*mid(w), 1.0]) @ M
        hit = [v for v in words if v["top"] - 2 <= y <= v["bottom"] + 2 and v["x0"] - 2 <= x <= v["x1"] + 2]
        if len(hit) == 1:
            out[w["id"]] = hit[0]["text"]
    return out


def same(a, b):
    import two_readers as R
    x, y = R.number(a), R.number(b)
    if x is not None and y is not None:
        return abs(x - y) < 1e-6
    f = lambda t: re.sub(r"[^0-9a-z./\-]", "", str(t).casefold()).strip(".")
    return f(a) == f(b)


def _use_module(path):
    """Judge with another copy of spot_readings (a rule being tried), loaded
    under the engine's name; the engine's file is not touched."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("spot_readings", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["spot_readings"] = mod
    spec.loader.exec_module(mod)


def judge(src: Path, out: Path, show: int, floor: float, changes=None, module=None):
    """`changes`: values of spot_readings.CHANGE judged in one pass (the
    digital twins are read once); the first value's cases are listed."""
    _boot()
    if module:
        _use_module(module)
    import perception as P
    import spot_readings as SR
    items = []
    for f in sorted(out.glob("*.json")):
        d = json.loads((src / f.name).read_text(encoding="utf-8"))
        got = {q["page"]: q["spots"] for q in json.loads(f.read_text(encoding="utf-8"))}
        tw = twin(d["rel"])
        with contextlib.redirect_stdout(io.StringIO()):
            digital = P.read_document(str(tw)) if tw else None
        for p in d["pages"]:
            real = truth(p, digital) if digital else {}
            by = {w["id"]: w for w in p["words"]}
            for b in p["doubt"]:
                w = by.get(b["id"])
                if w is None or not is_fig(b["text"]) or str(b["id"]) not in got.get(p["page"], {}):
                    continue
                # as the engine (`two_readers._read_again`): the page's own other
                # readings are heard too, at 0.6
                page = [(r, 0.6, "tesseract") for r in (b.get("readings") or [b.get("other")]) if r]
                items.append((f.stem, p, w, b, got[p["page"]][str(b["id"])] + page, real.get(b["id"])))
    keep = SR.CHANGE
    for k, ch in enumerate(changes or [keep]):
        SR.CHANGE = ch
        per, lines = collections.defaultdict(collections.Counter), []
        for stem, p, w, b, reads, r in items:
            c = per[stem]
            t, share, n, eng = SR.settle(w, p["words"], reads)
            new = t if SR.overrules(w["text"], w["conf"], t, share, n, eng) else w["text"]
            sure = SR.settled(share, n, eng) and new == t
            c["asked"] += 1
            c["settled" if sure else "open"] += 1
            if r is not None and is_fig(r):
                a0, a1 = same(w["text"], r), same(new, r)
                c["truth"] += 1
                c["right before"] += a0
                c["right after"] += a1
                c["settled wrong"] += sure and not a1
                c["made wrong"] += a0 and not a1
                tag = "+" if a1 and not a0 else "-" if a0 and not a1 else "." if a1 else "x"
            else:
                tag = "?"
            if tag != ".":
                lines.append(f"{tag} {stem[:22]:22} p{p['page']} first {w['text']!r} c{w['conf']} other {b.get('other')!r} "
                             f"-> {t!r} {share:.2f}/{n}/{eng} {'SURE' if sure else ''} real {r!r} "
                             f"[{', '.join(k2 + '*' + str(v) for k2, v in collections.Counter(x for x, *_s in reads).most_common(4))}]")
        tot = collections.Counter()
        for stem, c in per.items():
            tot.update(c)
            if k == 0 and not changes:
                print(f"{stem[:44]:44}", dict(c))
        print(f"CHANGE {ch} TOTAL", dict(tot))
        if k == 0:
            for s in sorted(lines)[:show]:
                print(s)
    SR.CHANGE = keep


def main():
    if FLAG in sys.argv:
        return worker_loop(one)
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--judge", action="store_true")
    ap.add_argument("--show", type=int, default=40)
    ap.add_argument("--floor", type=float, default=0.6)
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--module", help="judge with this copy of spot_readings.py (a rule being tried)")
    ap.add_argument("--change", type=float, nargs="*", help="vote shares (spot_readings.CHANGE) to judge in one pass")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    src, out = Path(a.src), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.judge:
        return judge(src, out, a.show, a.floor, a.change, a.module)
    tasks = [{"key": f.stem, "src": str(f), "out": str(out / f.name), "size": f.stat().st_size}
             for f in sorted(src.glob("*.json")) if not (out / f.name).exists()]
    tasks.sort(key=lambda t: -t["size"])
    for t, r in run_pool(tasks, Path(__file__), workers=a.workers or default_workers()):
        print(t["key"], r.get("secs"), "" if r.get("ok") else f"FAILED {r.get('error')}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
