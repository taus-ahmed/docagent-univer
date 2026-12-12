r"""RUN T21 7B (run 99): one-off - every `_slide_left` call while the matching
DEV documents build (all five run 96-97 switches ON, guard as set): the row's
cells, each cell's own column (`home` of its first word), the column asked for
and the result.

    backend\.venv\Scripts\python.exe tools\t21_r99_slide_trace.py REGEX OUT_DIR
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

for n in ("SECTION_SLIDE_LEFT", "OUTER_REACH", "GAP_FIGURE_OWN_LINE",
          "PANEL_COUNTED_IDS", "PANEL_PROSE_TAIL"):
    setattr(S, n, True)
orig = S._slide_left
LOG = sys.__stdout__


def txt(ws):
    return " ".join(w["text"] if isinstance(w, dict) else str(w) for w in ws)


def traced(row, ci, fits=None):
    before = {c: (txt(v), [k for k in range(8) if fits and v and fits(v, k)])
              for c, v in sorted(row.items()) if isinstance(c, int)}
    r = orig(row, ci, fits)
    after = {c: txt(v) for c, v in sorted(row.items()) if isinstance(c, int)}
    print(f"  ci={ci} -> {r}\n    before (text, stack column): {before}\n    after: {after}", file=LOG, flush=True)
    return r


S._slide_left = traced
split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
for rel in dev:
    if not re.search(sys.argv[1], rel):
        continue
    p = B.resolve(rel)
    print(rel, flush=True)
    x = out / f"{B.key_of(p)}.regular.xlsx"
    print(B.build_one({"rel": rel, "rend": "regular", "xlsx": str(x)}), flush=True)
