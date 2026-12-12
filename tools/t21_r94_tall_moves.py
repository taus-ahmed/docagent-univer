r"""RUN T21 7B (run 94, one-off): build one document's As Printed with
TALL_CELL_ROW ON and print every cell the rule moves: its text and box, the
body of its own line, and the cells (text + box) of the row it left and the
row it joined. Read-only; no workbook is written.

    python tools\t21_r94_tall_moves.py local_docs\DocAgent_testdocs\1099\irs_1099int_mod12.pdf
"""
import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from tests.harness import bootstrap as bs  # noqa: E402

with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
    import as_printed as AP
    import perception as P

LOG = []
_orig = AP._tall_cell_rows


def _box(c):
    ws = c.get("words") or []
    if not ws:
        return "(no words)"
    return "top %.1f bot %.1f x %.1f-%.1f" % (min(w["top"] for w in ws), max(w["bottom"] for w in ws),
                                            min(w["x0"] for w in ws), max(w["x1"] for w in ws))


def _wrap(cells, bodies, row_band, pw):
    before = {id(c): c["row"] for c in cells}
    for c in cells:                      # --why: every tall candidate's numbers
        ws = c.get("words") or []
        b = bodies.get(c["line"])
        if "--why" in sys.argv and ws and b and \
                max(w["bottom"] for w in ws) - min(w["top"] for w in ws) >= 2 * (b["bottom"] - b["top"]) > 0:
            print("WHY", repr(c.get("text"))[:30], [(w.get("origin"), w.get("baseline"), w.get("size"),
                                                      w["top"], w["bottom"]) for w in ws][:2],
                  "body", (b["top"], b["bottom"]),
                  "bands", {r: v for r, v in row_band.items() if abs(r - c["row"]) <= 2}, file=sys.stderr)
    _orig(cells, bodies, row_band, pw)
    for c in cells:
        if c["row"] != before[id(c)]:
            old, new = before[id(c)], c["row"]
            b = bodies.get(c["line"])
            LOG.append((c, old, new, b, row_band.get(old), row_band.get(new),
                        [o for o in cells if before[id(o)] == old and o is not c],
                        [o for o in cells if o["row"] == new and o is not c]))


AP._tall_cell_rows = _wrap
AP.TALL_CELL_ROW = True
src = Path(sys.argv[1])
with contextlib.redirect_stdout(io.StringIO()):
    perc = P.read_document(src)
    AP.build(perc, src.stem)
print(f"{src.name}: {len(LOG)} moves")
for c, old, new, b, bo, bn, olds, news in LOG:
    print(f"MOVE {c.get('text')!r} [{_box(c)}] row {old} -> {new}; own body "
          f"{b and (round(b['top'], 1), round(b['bottom'], 1))}; band old {bo} new {bn}")
    for tag, lst in (("  left ", olds), ("  joins", news)):
        for o in sorted(lst, key=lambda o: min((w["x0"] for w in o.get("words") or []), default=0))[:8]:
            print(f"{tag} {str(o.get('text'))[:40]!r} [{_box(o)}]")
