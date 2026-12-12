r"""RUN T21 7B (run 105): one-off - with the panel switches and NESTED_GAP_PANELS
ON, build the matching DEV documents (Organized) and print, for every lone
short mark `title_lines._big_mark_to_line` sees, its neighbour rows' pieces and
why each is or is not a target.

    backend\.venv\Scripts\python.exe tools\t21_r105_mark_dbg.py REGEX OUT_DIR [PANELS=1]
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import t20_dev_build as B  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
B._boot()
import structure_engine as S  # noqa: E402
import title_lines as TL  # noqa: E402
import as_printed as AP  # noqa: E402

if len(sys.argv) <= 3 or sys.argv[3] != "0":
    for n in ("OUTER_REACH", "GAP_FIGURE_OWN_LINE", "PANEL_COUNTED_IDS", "PANEL_PROSE_TAIL",
              "NESTED_GAP_PANELS"):
        setattr(S, n, True)
LOG = sys.__stdout__
orig = TL._big_mark_to_line


def dbg(text, left):
    for r in sorted(text):
        if len(text[r]) != 1 or text[r][0] is None:
            continue
        big = text[r][0]
        t = str(big["cell"].get("text") or big["cell"].get("value") or "").strip()
        if len(t) > TL.MARK_CHARS:
            continue
        mid = (big["top"] + big["bottom"]) / 2
        print(f"MARK r{r} c{big['cell']['col']} {t!r} size {big['size']:.2f} "
              f"top {big['top']:.1f} bot {big['bottom']:.1f} mid {mid:.1f} x {big['x0']:.0f}-{big['x1']:.0f}",
              file=LOG)
        for q in (r - 1, r + 1):
            ps = text.get(q)
            if ps is None:
                print(f"   q{q}: no row", file=LOG)
                continue
            if None in ps:
                print(f"   q{q}: holds an untouchable cell", file=LOG)
                continue
            for p in ps:
                print(f"   q{q} c{p['cell']['col']} {str(p['cell'].get('text'))[:24]!r} size {p['size']:.2f} "
                      f"top {p['top']:.1f} bot {p['bottom']:.1f} x {p['x0']:.0f}-{p['x1']:.0f} "
                      f"in={p['top'] <= mid <= p['bottom']} big={big['size'] >= AP.BIG_TYPE * p['size']}",
                      file=LOG)
    out = orig(text, left)
    print(f"   -> rows left {sorted(out)}", file=LOG)
    return out


TL._big_mark_to_line = dbg
sys.argv = [sys.argv[0], "--out", sys.argv[2], "--match", sys.argv[1], "--kind", "regular",
            "--serial", "--force"]
B.main()
