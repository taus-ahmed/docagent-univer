"""RUN T21 Phase 4: build ONE document's As Printed in this process and print
every cell `as_printed.page_cells` returns whose text matches REGEX, with its
words' x, its box and role, and how many lines went through `_segments`.

    backend\\.venv\\Scripts\\python.exe tools\\t21_cell_probe.py PDF REGEX
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
import t20_dev_build as B  # noqa: E402

B._boot()
import as_printed as AP  # noqa: E402

pdf, pat = Path(sys.argv[1]), re.compile(sys.argv[2])
real_pc, real_seg = AP.page_cells, AP._segments
n = [0]
_print = print


def print(*a, **k):                    # the build redirects stdout
    _print(*a, file=sys.__stdout__, **k)


def seg(*a, **k):
    n[0] += 1
    out = real_seg(*a, **k)
    if any(pat.search(" ".join(w["text"] for w in ws)) for ws, _b in out):
        ws = [w for s, _b in out for w in s]
        gaps = " ".join(f"{b['x0'] - x['x1']:.1f}" for x, b in zip(ws, ws[1:]))
        print(f"  SEG gut {a[3]:.1f} cols {bool(a[4])} || "
              + " || ".join(" ".join(w["text"] for w in s) for s, _b in out)
              + f"   gaps {gaps} sizes {[round(float(w.get('size') or 0), 1) for w in ws][:3]}")
        import structure_geometry as G
        page, boxes = a[0], a[2]
        for x, b in zip(ws, ws[1:]):
            why = []
            if AP._word_box(boxes, x) is not AP._word_box(boxes, b):
                why.append("box")
            if AP._unit_break(page, x, b):
                why.append(f"unit(style {AP._style(x)} / {AP._style(b)}, tag {G.tag_beside(x, b, page)})")
            if AP._rule_between(page, x, b):
                mid = (max(x["top"], b["top"]) + min(x["bottom"], b["bottom"])) / 2
                hit = [e for e in ((page.get("edges") or {}).get("v") or [])
                       if x["x1"] - 0.5 <= e[2] <= b["x0"] + 0.5
                       and min(e[0], e[1]) - 0.5 <= mid <= max(e[0], e[1]) + 0.5]
                why.append(f"rule {[(round(e[0], 1), round(e[1], 1), round(e[2], 1)) for e in hit]}"
                           f" word y {x['top']:.1f}-{x['bottom']:.1f}")
                by = {w["id"]: w for w in page.get("words") or []}
                print(f"       page lines {len(page.get('lines') or [])} words {len(by)} "
                      f"line0 {str((page.get('lines') or [{}])[0])[:200]}")
                for e in hit:
                    for ln in page.get("lines") or []:
                        lw = sorted((by[i] for i in ln["word_ids"] if i in by), key=lambda w: w["x0"])
                        if lw and e[0] - 2 <= (lw[0]["top"] + lw[0]["bottom"]) / 2 <= e[1] + 2:
                            near = [f"{w['text']}@{w['x0']:.1f}-{w['x1']:.1f}/{w.get('origin')}"
                                    for w in lw if abs(w["x0"] - e[2]) < 25 or abs(w["x1"] - e[2]) < 25]
                            print(f"       line mid {(lw[0]['top'] + lw[0]['bottom']) / 2:.1f}: {near}")
            print(f"     {x['text']!r} -> {b['text']!r}: {', '.join(why) or '-'}")
    return out


def pc(page, *a, **k):
    cells, left = real_pc(page, *a, **k)
    for c in cells:
        if pat.search(c.get("text") or ""):
            print(f"p{page.get('page')} line {c['line']} role {c.get('role')} "
                  f"box {c.get('box') is not None} tcols {bool(c.get('tcols'))} "
                  f"region {c.get('region')!r}")
            print("    ", " ".join(f"{w['text']}@{w['x0']:.0f}-{w['x1']:.0f}" for w in c["words"]))
    for x in left:
        if pat.search(x.get("text") or ""):
            print(f"p{page.get('page')} LEFT OUT {x['text']!r}: {x['reason'][:80]}")
    return cells, left


AP.page_cells, AP._segments = pc, seg
rel = str(pdf).replace("\\", "/")
p = B.resolve(rel)
k = B.key_of(p)
out = ROOT / "docs/t21_check/r46_probe"
out.mkdir(parents=True, exist_ok=True)
r = B.build_one({"rel": rel, "rend": "as_printed", "xlsx": str(out / f"{k}.as_printed.xlsx"),
                 "key": k, "size": p.stat().st_size})
print("segments calls", n[0], "ok" if r.get("ok") else f"FAILED {r.get('error')}")
