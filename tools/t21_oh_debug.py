r"""RUN T21 7B (run 82): debug - does structure_engine._one_height_records see
the one-height pairs of a DEV document? Builds Organized for the matching
document with the switch on, wrapping the rule to print the rows it gets
(first edge, top/bottom, size, text) near each pair it is offered.

    python tools\t21_oh_debug.py --match REGEX --find TEXT
"""
import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import t20_dev_build as B  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--match", required=True)
ap.add_argument("--find", required=True)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
B._boot()
import structure_engine as S  # noqa: E402

S.ONE_HEIGHT_RECORDS = True
orig = S._one_height_records
calls = {"n": 0}


def wrap(rows):
    calls["n"] += 1
    for j, (_ln, ps) in enumerate(rows):
        t = " | ".join(" ".join(w["text"] for w in p) for p, _r in ps)
        if re.search(a.find, t):
            for k in range(max(0, j - 1), min(len(rows), j + 2)):
                ws = [w for p, _r in rows[k][1] for w in p]
                if not ws:
                    continue
                print(f"  call {calls['n']} row {k}: x{min(w['x0'] for w in ws):.1f} "
                      f"top {min(w['top'] for w in ws):.1f} bot {max(w['bottom'] for w in ws):.1f} "
                      f"size {ws[0].get('size')} roles {[r for _p, r in rows[k][1]]} "
                      f"{' | '.join(' '.join(w['text'] for w in p) for p, _r in rows[k][1])[:70]}")
    out = orig(rows)
    print(f"call {calls['n']}: rows {len(rows)} -> {len(out)}")
    return out


S._one_height_records = wrap
split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
tmp = Path(tempfile.mkdtemp())
for rel in dev:
    if re.search(a.match, rel):
        x = tmp / "o.regular.xlsx"
        print(B.build_one({"rel": rel, "rend": "regular", "xlsx": str(x)}))
print("calls", calls["n"])
