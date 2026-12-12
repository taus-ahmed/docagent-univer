r"""RUN T21 7B (run 82): which DEV pages hold a REPEATED one-height arrangement
(structure_engine._one_height_edge_pairs: two built lines at one height,
beside each other, in two type sizes, the same edge pair >= 2 times) - the
pages the rule `_one_height_records` (switch ONE_HEIGHT_RECORDS) can touch.
From the checker's cached words (no OCR, no build); OCR pages are skipped
as the rule skips them.

    backend\.venv\Scripts\python.exe tools\t21_one_height_probe.py docs\t21_check\cache26
"""
import argparse
import contextlib
import io
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("cache")
a = ap.parse_args()
os.environ["T21_PERC_CACHE"] = str(Path(a.cache).resolve())
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
import fidelity_check as F  # noqa: E402
import t20_dev_build as B  # noqa: E402
from tests.harness import bootstrap as bs  # noqa: E402

with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
import perception as P  # noqa: E402
import structure_engine as S  # noqa: E402

split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
hits = {}
for rel in dev:
    src = B.resolve(rel)
    key = B.key_of(src)
    try:
        pages = F.pages_of(src)
    except Exception as e:  # noqa: BLE001
        print("skip", key, e)
        continue
    for p in pages:
        if p.get("ocr"):
            continue
        ws = [dict(w) for w in (p.get("words") or []) if "baseline" in w]
        if not ws:
            continue
        lines = P.lines_of([dict(w) for w in ws])
        page = {"words": [w for ln in lines for w in ln],
                "lines": [{"word_ids": [w["id"] for w in ln]} for ln in lines]}
        pp = S._one_height_edge_pairs(page)
        rep = [e for e in pp if sum(1 for f in pp
                                    if abs(e[0] - f[0]) <= 4 and abs(e[1] - f[1]) <= 4) >= 2]
        if rep:
            hits.setdefault(key, []).append(f"p{p['page']}: {len(rep)} pairs "
                                            + ", ".join(f"({x:.0f},{y:.0f})" for x, y in rep[:6]))
print(len(hits), "documents")
for k, v in sorted(hits.items()):
    print(k, "; ".join(v)[:300])
