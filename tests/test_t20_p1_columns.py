"""RUN T20 phase 1: columns and merges (findings F1, F9, F11, F24).

Two rules of engine/as_printed.py, each stated for ANY page:
  * `_one_column_figures`: a number or a date is one cell in one column - the
    column of the edge of its type (right-aligned: its right edge). Never a
    merged range over a figure (invariant I11).
  * `_fold_unsupported_columns`: a column must be the start of cells on at
    least two rows, or it folds into a neighbour no row shares it with.

The unit tests use tiny dicts (one detector each). The property tests run on
the committed real documents of the ratchet subset (no expected cell values):
I11 is 0, and a sideways jitter smaller than the column tolerance leaves the
grid unchanged."""
from __future__ import annotations

import contextlib
import copy
import datetime as dt
import io
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_fidelity_invariants import SUBSET, _boot  # noqa: E402

_boot()
import as_printed as AP  # noqa: E402


def _c(row, col, span, value, align="left", page=1):
    return {"row": row, "col": col, "colspan": span, "rowspan": 1, "value": value,
            "align": align, "page": page, "text": str(value), "x0": 0, "x1": 1}


# ---------------------------------------------------------------- unit
def test_a_right_aligned_figure_keeps_its_last_column():
    cs = [_c(0, 0, 1, "Balance"), _c(0, 1, 3, 1234.5, "right")]
    AP._one_column_figures(cs)
    assert (cs[1]["col"], cs[1]["colspan"]) == (3, 1)


def test_a_left_aligned_date_keeps_its_first_column():
    cs = [_c(0, 1, 2, dt.date(2024, 1, 5), "left")]
    AP._one_column_figures(cs)
    assert (cs[0]["col"], cs[0]["colspan"]) == (1, 1)


def test_a_text_span_is_not_touched():
    cs = [_c(0, 0, 3, "Statement of account", "center")]
    AP._one_column_figures(cs)
    assert (cs[0]["col"], cs[0]["colspan"]) == (0, 3)


def test_a_figure_never_lands_on_another_cells_position():
    cs = [_c(0, 0, 3, 99.0, "right"), _c(0, 2, 1, "x")]
    AP._one_column_figures(cs)
    assert (cs[0]["col"], cs[0]["colspan"]) == (1, 1)


def test_a_figure_keeps_the_column_holding_its_printed_right_edge():
    # an inner column of item amounts whose span runs on into the column of
    # totals: the item keeps the column its right edge x1 is printed in
    g = [50.0, 316.8, 416.6, 530.0]
    item = _c(0, 1, 2, 269478.0, "right")
    item.update(x0=336.0, x1=395.6)
    total = _c(1, 2, 1, 317718.0, "right")
    total.update(x0=447.0, x1=506.6)
    cs = [item, total]
    AP._one_column_figures(cs, [g], [{1}])
    assert (item["col"], item["colspan"]) == (1, 1)
    assert total["col"] == 2


def test_two_supported_columns_that_share_no_row_fold():
    # two indent steps of labels (rows 0-1 and 2-3) never on one row
    cs = [_c(0, 0, 1, "a"), _c(1, 0, 1, "b"), _c(2, 1, 1, "c"), _c(3, 1, 1, "d")] + \
         [_c(r, 2, 1, float(r), "right") for r in range(4)]
    g = [0.0, 40.0, 60.0, 200.0]
    AP._fold_unsupported_columns(cs, [g], [{1}])
    assert len(g) == 3
    assert [c["col"] for c in cs[:4]] == [0, 0, 0, 0]


def test_a_one_row_column_folds_into_its_free_neighbour():
    # column 1 starts a cell on ONE row only; no row has cells in 0 and 1
    cs = [_c(r, 0, 1, f"label {r}") for r in range(3)] + [_c(5, 1, 1, "note")] + \
         [_c(r, 2, 1, float(r), "right") for r in range(3)]
    g = [0.0, 100.0, 140.0, 200.0]
    AP._fold_unsupported_columns(cs, [g], [{1}])
    assert len(g) == 3
    assert [c["col"] for c in cs] == [0, 0, 0, 0, 1, 1, 1]


def test_a_column_shared_on_a_row_with_both_neighbours_stays():
    cs = [_c(0, 0, 1, "a"), _c(0, 1, 1, "b"), _c(0, 2, 1, 1.0, "right"),
          _c(1, 0, 1, "c"), _c(1, 2, 1, 2.0, "right")]
    g = [0.0, 50.0, 100.0, 150.0]
    AP._fold_unsupported_columns(cs, [g], [{1}])
    assert len(g) == 4


def _fig(row, col, x1, text="1,200"):
    c = _c(row, col, 1, 1.0, "right")
    c.update(text=text, x0=x1 - 5.0 * len(text), x1=x1)
    return c


def test_two_amount_levels_of_one_block_never_fold():
    # F10: items (right edge 400) and their totals (right edge 480)
    # alternate within one block and never share a row - still two columns
    cs = [_c(r, 0, 1, f"label {r}") for r in range(6)]
    cs += [_fig(0, 1, 400.0), _fig(1, 1, 400.0), _fig(2, 2, 480.0),
           _fig(3, 1, 400.0), _fig(4, 1, 400.0), _fig(5, 2, 480.0)]
    g = [0.0, 300.0, 420.0, 500.0]
    AP._fold_unsupported_columns(cs, [g], [{1}])
    assert len(g) == 4
    assert sorted({c["col"] for c in cs[6:]}) == [1, 2]


def test_one_amount_edge_split_over_two_columns_folds():
    # the same right edge (within the page's character width) on two
    # columns is ONE level split by the grid: it folds
    cs = [_c(r, 0, 1, f"label {r}") for r in range(4)]
    cs += [_fig(0, 1, 400.0), _fig(1, 2, 401.0), _fig(2, 1, 400.0), _fig(3, 2, 400.5)]
    g = [0.0, 300.0, 380.0, 420.0]
    AP._fold_unsupported_columns(cs, [g], [{1}])
    assert len(g) == 3
    assert {c["col"] for c in cs[4:]} == {1}


def test_figure_columns_of_separate_blocks_may_fold():
    # two single-level blocks far apart on the sheet: their figure columns
    # share no row and lie in no common block - one sheet column
    cs = [_c(r, 0, 1, f"label {r}") for r in (0, 1, 2, 20, 21, 22)]
    cs += [_fig(r, 1, 400.0) for r in (0, 1, 2)] + [_fig(r, 2, 470.0) for r in (20, 21, 22)]
    g = [0.0, 300.0, 420.0, 500.0]
    AP._fold_unsupported_columns(cs, [g], [{1}])
    assert len(g) == 3


def test_one_fold_rule_for_both_downloads():
    # P1 step 6: As Printed and Organized call the same function
    import inspect
    import structure_engine as S
    assert "CF.fold_columns" in inspect.getsource(AP._fold_unsupported_columns)
    assert "CF.fold_columns" in inspect.getsource(S._fold_columns)
    assert not hasattr(S, "_one_amount_column")


def test_organized_amount_levels_get_one_column_each():
    import structure_engine as S
    words, cells = [], []
    rows = [("a", 400.0), ("b", 400.0), ("Total", 480.0), ("c", 400.0), ("d", 400.0), ("Total", 480.0)]
    for r, (lab, x1) in enumerate(rows):
        words += [{"id": f"p1w{2 * r}", "x0": 50.0, "x1": 90.0, "top": 10.0 * r, "bottom": 10.0 * r + 8},
                  {"id": f"p1w{2 * r + 1}", "x0": x1 - 25.0, "x1": x1, "top": 10.0 * r, "bottom": 10.0 * r + 8}]
        cells += [{"row": r, "col": 0, "value": lab, "text": lab, "word_ids": [f"p1w{2 * r}"]},
                  {"row": r, "col": 1, "value": 1200.0, "text": "1,200", "word_ids": [f"p1w{2 * r + 1}"]}]
    S._amount_levels(cells, {"words": words})
    cols = [c["col"] for c in cells if isinstance(c["value"], float)]
    assert cols == [1, 1, 2, 1, 1, 2]


# ---------------------------------------------------------------- real documents
def _build(perc, name):
    with contextlib.redirect_stdout(io.StringIO()):
        return AP.build(perc, name)


def _cells(ld):
    return [c for b in ld["sheets"][0]["blocks"] for c in b["cells"]]


@pytest.fixture(scope="module")
def percs():
    import perception as P
    out = {}
    for rel in SUBSET:
        with contextlib.redirect_stdout(io.StringIO()):
            out[rel] = P.read_document(ROOT / rel)
    return out


@pytest.mark.parametrize("rel", SUBSET)
def test_no_figure_is_merged(percs, rel):
    from app.services.excel_as_printed import needs_merge
    ld = _build(copy.deepcopy(percs[rel]), Path(rel).stem)
    bad = [c["text"] for c in _cells(ld) if needs_merge(c) and AP.is_figure_value(c.get("value"))
           and c.get("rowspan", 1) == 1]
    assert not bad, bad[:5]


def _jitter(perc, frac=0.1):
    """Every printed LINE (its words with it, so the gaps inside a line are
    kept) shifted sideways by a deterministic amount of at most `frac` of
    the page's median character width - well under the column tolerance."""
    import fidelity_invariants as FI
    p2 = copy.deepcopy(perc)
    for page in p2["pages"]:
        d = frac * FI.char_width(page.get("words") or [])
        by_id = {w["id"]: w for w in page.get("words") or []}
        for i, ln in enumerate(page.get("lines") or []):
            s = d * (((i * 7919) % 5) - 2) / 2.0
            for k in ("x0", "x1"):
                if k in ln:
                    ln[k] += s
            for wid in ln.get("word_ids") or []:
                w = by_id.get(wid)
                if w is not None and not w.get("_jit"):
                    w["x0"] += s
                    w["x1"] += s
                    w["_jit"] = True
    return p2


_JITTER_OPEN = ("RUN T20 P1 not fixed: a threshold boundary in grid_solver.solve - a "
                "line's distance to the outer edge or to its neighbour sits within a "
                "fraction of a character of `tol`/`micro`, so a 0.1-character shift "
                "adds or drops one line (see docs/T20_PROGRESS.md, phase 1)")


@pytest.mark.parametrize("rel", [
    pytest.param(r, marks=pytest.mark.xfail(reason=_JITTER_OPEN, strict=True))
    if "SampleBill" in r else r for r in SUBSET])
def test_a_sub_tolerance_jitter_keeps_the_column_count(percs, rel):
    a = _build(copy.deepcopy(percs[rel]), "a")
    b = _build(_jitter(percs[rel]), "b")
    assert len(a["sheets"][0]["grid_x"]) == len(b["sheets"][0]["grid_x"])
