r"""RUN T21 P1: the pages Organized lays out as two panels beside a white gap
(`structure_engine._gap_bands`), with the first words of each side.

    backend\.venv\Scripts\python.exe tools\t21_gap_list.py --index-dir docs\t21_check\p14s [--doc regex] [--lines 3]
"""
import argparse, contextlib, io, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.harness import bootstrap as bs  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", default=".")
ap.add_argument("--skip", default="$^")
ap.add_argument("--lines", type=int, default=3)
a = ap.parse_args()
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
sys.stdout.reconfigure(encoding="utf-8")
import structure_engine as S  # noqa: E402
from app.services.excel_organized import structure_result  # noqa: E402

real, hits = S._gap_bands, []


def spy(page, *x):
    got = real(page, *x)
    if got:
        hits.append((page, got))
    return got


S._gap_bands = spy
n = 0
for key, rel in sorted(json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8")).items()):
    if not re.search(a.doc, key) or re.search(a.skip, key):
        continue
    hits.clear()
    src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
    with contextlib.redirect_stdout(io.StringIO()):
        structure_result([(src.name, None, str(src))], renderer="regular")
    for page, got in hits:
        n += 1
        by = dict((w["id"], w) for w in page["words"])
        print(f"== {key[:40]} p{page['page']}")
        for p in got[0]:
            ws = sorted((by[i] for i in p["word_ids"]), key=lambda w: (round(w["bottom"] / 4), w["x0"]))
            rows, last = [], None
            for w in ws:
                if last is None or abs(w["bottom"] - last) > 3:
                    rows.append([])
                    last = w["bottom"]
                rows[-1].append(w["text"])
            print(f"   x {p['x0']:.0f}-{p['x1']:.0f} y {p['top']:.0f}-{p['bottom']:.0f}, {len(rows)} lines: "
                  + " / ".join(" ".join(r)[:30] for r in rows[:a.lines]))
print("pages with panels:", n)
