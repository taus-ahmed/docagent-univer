r"""RUN T21: the rows near a document's largest type as `title_lines.join` gets them.

    python tools\t21_big_trace.py SOURCE.pdf [PAGE]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

F.boot()
sys.stdout.reconfigure(encoding="utf-8")
import title_lines as TL  # noqa: E402
from app.services.excel_organized import structure_result  # noqa: E402

real = TL.join
want = int(sys.argv[2]) if len(sys.argv) > 2 else 1


def show(tag, cells, by):
    print("---", tag)
    for c in sorted(cells, key=lambda c: (c["row"], c["col"]))[-9:]:
        ws = [by[i] for i in c.get("word_ids") or [] if i in by]
        print(c["row"], c["col"], c.get("role"), c.get("header"), c.get("paragraph"), repr(str(c["text"])[:30]),
              ws and (round(min(w["x0"] for w in ws)), min(w["top"] for w in ws), max(w["bottom"] for w in ws),
                      max(w["size"] for w in ws)))


def spy(cells, page):
    by = dict((w["id"], w) for w in page["words"])
    if page["page"] == want:
        show("before", cells, by)
    got = real(cells, page)
    if page["page"] == want:
        show("after", cells, by)
    return got


TL.join = spy
structure_result([("x", None, sys.argv[1])])
import structure_engine as S  # noqa: E402

STEPS = ("_page_grid", "_fold_card_records", "_pack_header_block", "_pack_form_page", "_snap_totals", "_snap_periods",
         "_two_sides", "_amount_levels", "_derive_headers", "_no_two_cells_in_one_place", "_prose_out", "_fold_columns")


def wrap(name):
    fn = getattr(S, name)

    def run(first, *a, **k):
        got = fn(first, *a, **k)
        cells = got if name == "_page_grid" else first["pages"][0] if isinstance(first, dict) else first
        tail = sorted(cells, key=lambda c: (c["row"], c["col"]))[-5:]
        print(name, [(c["row"], c["col"], str(c["text"])[:14]) for c in tail])
        return got
    return run


for n in STEPS:
    setattr(S, n, wrap(n))
structure_result([("x", None, sys.argv[1])])
