"""RUN T21 Phase 4 step 4: small OCR words of a page that stand apart from all
print - the candidates for badge, seal and logo words: each cluster of words
read by OCR with no other word within two of its own heights, at most six
words and three lines, with its size against the page's body and its ink.

    backend\\.venv\\Scripts\\python.exe tools\\t21_badges.py CACHE_DIR [NAME]"""
import pickle
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import json  # noqa: E402
import hashlib  # noqa: E402


def clusters(ws, gap=2.0):
    """Words joined while the space between their boxes is under `gap` heights
    across and one height down."""
    par = list(range(len(ws)))

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    for i, a in enumerate(ws):
        for j in range(i + 1, len(ws)):
            b = ws[j]
            h = max(a["bottom"] - a["top"], b["bottom"] - b["top"])
            if max(a["x0"], b["x0"]) - min(a["x1"], b["x1"]) < gap * h \
                    and max(a["top"], b["top"]) - min(a["bottom"], b["bottom"]) < h:
                par[find(i)] = find(j)
    out = {}
    for i, w in enumerate(ws):
        out.setdefault(find(i), []).append(w)
    return list(out.values())


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cache, only = Path(sys.argv[1]), (sys.argv[2] if len(sys.argv) > 2 else "")
    for rel in json.loads((ROOT / "docs/t20_check/split.json").read_text(encoding="utf-8"))["dev"]:
        f = ROOT / rel
        if only not in rel or not f.exists():
            continue
        h = hashlib.sha256(f.read_bytes()).hexdigest()[:24]
        got = sorted(cache.glob(f"{h}_v*_r*.pkl"))
        if not got:
            continue
        for p in pickle.loads(got[-1].read_bytes())["pages"]:
            ws = p.get("words") or []
            if not any(w.get("origin") == "ocr" for w in ws):
                continue
            body = statistics.median(w["bottom"] - w["top"] for w in ws)
            for c in clusters(ws):
                if len(c) <= 6 and all(w.get("origin") == "ocr" for w in c) and not any(
                        ch.isdigit() for w in c for ch in str(w["text"])) or any(
                        w["bottom"] - w["top"] < 0.6 * body for w in c):
                    c.sort(key=lambda w: (round(w["top"] / 4), w["x0"]))
                    t, b = min(w["top"] for w in c), max(w["bottom"] for w in c)
                    print(f"{Path(rel).stem[:24]:24} p{p['page']} y{t / p['height']:.2f} x{c[0]['x0'] / p['width']:.2f}"
                          f" h{statistics.median(w['bottom'] - w['top'] for w in c) / body:.1f} n{len(c)} tall{(b - t) / body:.1f}"
                          f" conf{min(float(w.get('conf') or 0) for w in c):.0f} ", " ".join(str(w["text"]) for w in c)[:70])


if __name__ == "__main__":
    main()
