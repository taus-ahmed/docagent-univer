"""RUN T21 Phase 4: what the readers of every scanned DEV page say, kept as JSON.

    backend\\.venv\\Scripts\\python.exe tools\\t21_scan_doubt.py OUT_DIR [--match REGEX] [--show]

For each DEV document with a page read by OCR: the page words (text, box,
confidence, `read_as`) and the doubtful ones with every reading of them, as
the download sees them when no model answer is stored (no model call).
Documents with no OCR page are noted and skipped on the next run. --show
prints the counts of an existing OUT_DIR and builds nothing."""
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
from t20_dev_build import key_of, resolve  # noqa: E402
from t21_pool import FLAG, default_workers, run_pool, worker_loop  # noqa: E402

_ready = False


def one(task):
    global _ready
    with contextlib.redirect_stdout(io.StringIO()):
        if not _ready:
            from tests.harness import bootstrap as bs
            bs.bootstrap()
            _ready = True
        import perception as P
        import two_readers as R
        from app.services.excel_organized import _image_as_pdf
        path = str(resolve(task["rel"]))
        if not path.lower().endswith(".pdf"):
            path = _image_as_pdf(path)
        perc = P.read_document(path)
        P.ocr_pages(perc, path)
        if not any(w.get("origin") == "ocr" for p in perc["pages"] for w in p.get("words") or []):
            return {"ok": True, "digital": True}
        R.reconcile_perception(perc, path, None)
    pages = []
    for p in perc["pages"]:
        ws = [w for w in p.get("words") or [] if w.get("origin") == "ocr"]
        if ws:
            pages.append({"page": p["page"], "width": p["width"], "height": p["height"],
                          "words": [{k: w.get(k) for k in ("id", "text", "x0", "x1", "top", "bottom", "conf", "read_as")}
                                    for w in ws],
                          "doubt": p.get("doubt") or [],
                          "removed": [r.get("text") for r in p.get("removed") or []]})
    Path(task["out"]).write_text(json.dumps({"rel": task["rel"], "pages": pages}, default=str), encoding="utf-8")
    return {"ok": True}


def show(out: Path):
    tot = collections.Counter()
    for f in sorted(out.glob("*.json")):
        if f.name.startswith("_"):
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        c = collections.Counter()
        for p in d["pages"]:
            c["words"] += len(p["words"])
            for b in p["doubt"]:
                kind = "figure" if any(ch.isdigit() for ch in str(b["text"])) else "word"
                c[f"{kind}:{b.get('why') or ('other' if b.get('other') else 'alone')}"] += 1
        tot.update(c)
        print(f.stem[:50], dict(c))
    print("TOTAL", dict(tot))


def main():
    if FLAG in sys.argv:
        return worker_loop(one)
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--match", default="")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if not a.show:
        split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))["dev"]
        skip_f = ROOT / "docs" / "t21_check" / "digital_docs.json"
        skip = set(json.loads(skip_f.read_text(encoding="utf-8"))) if skip_f.exists() else set()
        tasks = []
        for rel in split:
            if rel in skip or (a.match and not re.search(a.match, rel)):
                continue
            p = resolve(rel)
            tasks.append({"rel": rel, "key": key_of(p), "out": str(out / f"{key_of(p)}.json"), "size": p.stat().st_size})
        tasks.sort(key=lambda t: -t["size"])
        for t, r in run_pool(tasks, Path(__file__), workers=default_workers()):
            if not r.get("ok"):
                print("FAILED", t["key"], r.get("error"), flush=True)
            elif r.get("digital"):
                skip.add(t["rel"])
        skip_f.write_text(json.dumps(sorted(skip), indent=1), encoding="utf-8")
    show(out)


if __name__ == "__main__":
    sys.exit(main())
