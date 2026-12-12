r"""RUN T21 7B (run 106): one-off - build the matching DEV documents (Organized)
and print, for every stacked form box `_stack_part_rows` looks at, the form
rows' box tops, each part's printed span and, per row, the span overlap and
whether a word stands level with the part.

    backend\.venv\Scripts\python.exe tools\t21_r106_stack_dbg.py REGEX OUT_DIR
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import t20_dev_build as B  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
B._boot()
import structure_engine as S  # noqa: E402

LOG = sys.__stdout__
orig = S._stack_part_rows


def _y(w, k):
    return float(w.get(k, w["baseline"]))


def traced(page, rows, plans, starts):
    tops = [min(f["box"][1] for f in row) for row in rows]
    for ri, prow in enumerate(plans):
        for fi, t in enumerate(prow):
            f, labs, vals, parts = t[0], t[1], t[2], t[3]
            if vals or len(parts) < 2 or not f.get("box"):
                continue
            print(f"== row {ri} field {fi} box {[round(v, 1) for v in f['box']]}"
                  f" tops {[round(v, 1) for v in tops]}", file=LOG)
            for part in parts:
                pt = min(_y(w, "top") for w in part)
                pb = max(_y(w, "bottom") for w in part)
                txt = " ".join(w["text"] for w in part)
                info = []
                for k in range(ri, len(tops)):
                    if tops[k] >= f["box"][3]:
                        break
                    lv = S._row_word_level(plans[k], k, (ri, fi), pt, pb)
                    info.append(f"r{k}:top{tops[k]:.1f}:lvl{int(lv)}")
                print(f"   part {txt!r} {pt:.1f}-{pb:.1f} {' '.join(info)}", file=LOG)
    got = orig(page, rows, plans, starts)
    print(f"   moves {got[2]}", file=LOG)
    return got


S._stack_part_rows = traced
split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
for rel in dev:
    if not re.search(sys.argv[1], rel):
        continue
    print("#####", rel, file=LOG)
    p = B.resolve(rel)
    x = out / f"{B.key_of(p)}.regular.xlsx"
    print(x.name, B.build_one({"rel": rel, "rend": "regular", "xlsx": str(x)}), file=LOG)
