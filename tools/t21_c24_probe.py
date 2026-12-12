r"""RUN T21 7B: run the checker on ONE workbook with checker correction C24
debug on: print each printed line's placed cells that hold a given cell, and
the parts C24 splits them into.

    python tools\t21_c24_probe.py SOURCE WORKBOOK --kind organized --cell A74
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("source")
ap.add_argument("workbook")
ap.add_argument("--kind", default="organized")
ap.add_argument("--cell", default="")
ap.add_argument("--off", action="store_true")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import fidelity_invariants as FI  # noqa: E402

FI.PANEL_PARTS = not a.off
orig = FI._panel_parts


def probe(ws, placed, ln, page_lines):
    parts = orig(ws, placed, ln, page_lines)
    if a.cell and any(c.coordinate == a.cell for c, _x in placed):
        print("LINE", [(c.coordinate, None if x is None else round(x)) for c, x in placed])
        print("PARTS", [[c.coordinate for c in p] for p in parts])
        r0, r1 = min(c.row for c, _x in placed), max(c.row for c, _x in placed)
        print("USED", sorted({o.column for r in range(r0, r1 + 1) for o in ws[r] if o.value not in (None, "")}))
        print("WORDS", [(w["text"], round(w["x0"]), round(w["x1"]), round(w["bottom"] - w["top"], 1))
                        for w in ln["words"]])
        for l in page_lines:
            inside = [w["text"] for w in l["words"] if w["x0"] < 317.5 and w["x1"] > 292.5]
            if inside and abs(l["top"] - ln["top"]) <= 80:
                print("  GAPWORD", round(l["top"]), inside)
            if abs(l["top"] - ln["top"]) <= 72:
                print("  NEAR", round(l["top"]), [(w["text"][:10], round(w["x0"]), round(w["x1"]))
                                                  for w in l["words"]][:8])
    return parts


FI._panel_parts = probe
res, _wb = F.check_file([Path(a.source)], Path(a.workbook), a.kind or None)
print(F.table(Path(a.workbook).name, res))
