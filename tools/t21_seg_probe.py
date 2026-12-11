"""RUN T21 Phase 4: build ONE document's As Printed in this process and print
the segments `as_printed._segments` cuts every line holding REGEX into, with
the gutter and the table columns it was given.

    backend\\.venv\\Scripts\\python.exe tools\\t21_seg_probe.py PDF REGEX
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()
import as_printed as AP  # noqa: E402
import perception as P  # noqa: E402
import structure_geometry as G  # noqa: E402

pdf, pat = Path(sys.argv[1]), re.compile(sys.argv[2])
real = AP._segments


def probe(page, line, boxes, gut, cols=None, labels=None, starts=None):
    out = real(page, line, boxes, gut, cols, labels, starts)
    ws = G._words_of(page, line)
    if any(pat.search(str(w["text"])) for w in ws):
        print(f"p{page.get('page')} gut {gut:.1f} cols {len(cols) if cols else 0} labels {bool(labels)} starts {starts is not None}")
        print("   ", " || ".join(" ".join(w["text"] for w in seg) for seg, _b in out))
    return out


AP._segments = probe
sys.path.insert(0, str(ROOT / "tools"))
import t20_dev_build as B  # noqa: E402

B._boot()
import as_printed as AP2  # noqa: E402

AP2._segments = probe
rel = str(pdf).replace("\\", "/")
p = B.resolve(rel)
k = B.key_of(p)
out = ROOT / "docs/t21_check/r45_probe"
out.mkdir(parents=True, exist_ok=True)
r = B.build_one({"rel": rel, "rend": "as_printed", "xlsx": str(out / f"{k}.as_printed.xlsx"),
                 "key": k, "size": p.stat().st_size})
print("ok" if r.get("ok") else f"FAILED {r.get('error')}")
