"""RUN T7 Stage 1: the PageModel - words, lines, edges AND the boxes a page
draws (filled cells, ruled cells). Code only; no model."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import page_model as PM  # noqa: E402
import perception as P  # noqa: E402
from tests import t7_pdf  # noqa: E402

UNM = ROOT / "local_docs" / "DocAgent_testdocs" / "payslip" / "unm_paystub.pdf"


def _word_box(page, text, nth=0):
    ws = [w for w in page["words"] if w["text"] == text]
    w = ws[nth]
    return PM.box_at(PM.boxes_of(page), w["x0"], w["top"], w["x1"], w["bottom"])


@pytest.mark.skipif(not UNM.exists(), reason="local corpus not present")
class TestUnm:
    @pytest.fixture(scope="class")
    def page(self):
        return P.read_document(UNM)["pages"][0]

    def test_first_table_has_nine_columns_at_the_drawn_edges(self, page):
        bx = PM.boxes_of(page)
        top = min(b["top"] for b in bx if b["source"] == "fill"
                  and b["x1"] - b["x0"] < 300)
        row = sorted((b for b in bx if abs(b["top"] - top) <= 1.0), key=lambda b: b["x0"])
        edges = [b["x0"] for b in row] + [row[-1]["x1"]]
        assert len(row) == 9
        want = [58, 122, 175, 208, 233, 305, 355, 410, 458, 506]
        assert all(abs(a - b) <= 1.0 for a, b in zip(edges, want)), edges

    def test_leave_type_and_balance_boxes(self, page):
        lt = _word_box(page, "Leave")
        bal = _word_box(page, "Balance")
        assert abs(lt["x0"] - 58) <= 1 and abs(lt["x1"] - 305) <= 1
        assert abs(bal["x0"] - 305) <= 1 and abs(bal["x1"] - 506) <= 1
        assert lt["fill"] and lt["fill"][0] < 0.9          # the grey header fill

    def test_counts(self, page):
        c = PM.counts(page)
        assert c["boxes"] >= 150 and c["words"] > 150 and c["origin"] == "text"


# ── synthetic pages (not from the corpus) ────────────────────────────────────

def _read(tmp_path, **page):
    pdf = t7_pdf.make(tmp_path / "s.pdf", [page])
    return P.read_document(pdf)["pages"][0]


def test_filled_cells_are_boxes_with_their_colour(tmp_path):
    p = _read(tmp_path, fills=[(50, 700, 100, 20, 0.8), (150, 700, 200, 20, (0.2, 0.4, 0.6))],
              items=[(55, 706, "Name"), (155, 706, "Value")])
    bx = sorted(PM.boxes_of(p), key=lambda b: b["x0"])
    assert [(round(b["x0"]), round(b["x1"])) for b in bx] == [(50, 150), (150, 350)]
    assert bx[0]["fill"] == [0.8] and bx[1]["fill"] == [0.2, 0.4, 0.6]


def test_line_only_grid_gives_ruled_cells(tmp_path):
    xs, ys = [40, 140, 260, 400], [720, 700, 680]
    p = _read(tmp_path, lines=t7_pdf.grid_lines(xs, ys))
    bx = PM.boxes_of(p)
    assert len(bx) == 6 and all(b["source"] == "ruled" for b in bx)


def test_a_cell_no_line_divides_is_one_wide_box(tmp_path):
    xs, ys = [40, 140, 260, 400], [720, 700, 680]
    # the top row has no vertical at 140: its first cell spans 40..260
    p = _read(tmp_path, lines=t7_pdf.grid_lines(xs, ys, {(0, 140): True}),
              items=[(45, 706, "Wide heading")])
    b = _word_box(p, "Wide")
    assert (round(b["x0"]), round(b["x1"])) == (40, 260)


def test_page_sized_background_is_no_box(tmp_path):
    p = _read(tmp_path, fills=[(0, 0, 612, 792, 1.0), (60, 600, 80, 15, 0.7)])
    assert len(PM.boxes_of(p)) == 1


def test_thin_rectangles_are_strokes_not_boxes(tmp_path):
    p = _read(tmp_path, fills=[(50, 700, 300, 0.7, 0.0), (50, 650, 120, 18, 0.9)])
    assert len(PM.boxes_of(p)) == 1


def test_old_stored_perception_rebuilds_ruled_boxes():
    page = {"edges": {"h": [[0, 100, 0], [0, 100, 20]], "v": [[0, 20, 0], [0, 20, 100]]}}
    assert len(PM.boxes_of(page)) == 1
