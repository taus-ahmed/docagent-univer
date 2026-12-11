"""RUN T21 Phase 2 (run 24). Invented values.

  - a ruled row of a drawn text table is one record, however many lines its
    cells take, and no sentence in it is left out (both downloads);
  - the totals under a table stand in the columns of the total it ends with;
  - a currency sign in a column of its own does not stop the figures beside it
    from standing in one column, and years stand over their own figures."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_fidelity_invariants import _boot  # noqa: E402

_boot()
import as_printed as AP  # noqa: E402
import column_ladder as CL  # noqa: E402
import drawn_table as DT  # noqa: E402
import ruled_rows as RR  # noqa: E402
import structure_engine as S  # noqa: E402
from tests.test_t21_p1_forms import _page, _w  # noqa: E402
from tests.test_t21_p2_one_edge import fig, text  # noqa: E402

EDGES = [30, 80, 180, 560]


def _findings(sentence="Orders above $900 were not approved by two people."):
    """Two records, 40 points high: a number and a place half way up, a
    sentence over two lines."""
    words, boxes, n = [], [], 0

    def put(s, x, top, **kw):
        nonlocal n
        for piece in s.split():
            n += 1
            words.append(_w(n, piece, x, top, 8.0, **kw))
            x = words[-1]["x1"] + 2
    tops = [100, 122, 162, 202]
    for a, b in zip(tops, tops[1:]):
        boxes += [dict(x0=x0, x1=x1, top=a, bottom=b) for x0, x1 in zip(EDGES, EDGES[1:])]
    for k, t in enumerate(("Ref", "Area", "Finding")):
        put(t, EDGES[k] + 6, 107, bold=True)
    for r, (ref, area, second) in enumerate((("N-1", "Stores", "nobody signed the second copy."),
                                             ("N-2", "Garage", "the keys were left in the office."))):
        top = tops[r + 1]
        put(sentence, EDGES[2] + 6, top + 8)
        put(ref, EDGES[0] + 6, top + 15)
        put(area, EDGES[1] + 6, top + 15)
        put(second, EDGES[2] + 6, top + 22)
    lines = [[w for w in words if w["baseline"] == y] for y in sorted({w["baseline"] for w in words})]
    return _page(words, lines, boxes=boxes)


def _perc():
    return RR.level_rows({"pages": [_findings()]})


def test_an_amount_inside_a_sentence_does_not_hide_a_text_table():
    page = _findings()
    assert len(DT.text_tables(page, page["lines"])) == 1


def test_an_amount_alone_in_its_cell_is_left_to_the_figure_rules():
    page = _findings()
    page["words"] = [dict(w, text="$900.00") if w["text"] in ("Stores", "Garage") else w for w in page["words"]]
    assert DT.text_tables(page, page["lines"]) == []


def test_every_cell_of_a_ruled_row_starts_on_its_first_line():
    page = _perc()["pages"][0]
    first = [ln["text"] for ln in page["lines"] if ln["text"].startswith("N-")]
    assert first == ["N-1 Stores Orders above $900 were not approved by two people.",
                     "N-2 Garage Orders above $900 were not approved by two people."]
    assert len(set(page["ruled_rows"].values())) == 2


def test_no_word_is_lost_or_moved_by_it():
    before, after = _findings(), _perc()["pages"][0]
    assert before["words"] == after["words"]
    ids = sorted(i for ln in before["lines"] for i in ln["word_ids"])
    assert sorted(i for ln in after["lines"] for i in ln["word_ids"]) == ids


def test_a_page_without_such_a_table_is_the_same_object():
    perc = {"pages": [_page([_w(1, "Plain", 40, 100), _w(2, "text", 80, 100)])]}
    assert RR.level_rows(perc) is perc


def test_the_search_leaves_no_word_look_up_behind():
    """A later step that changes a word (OCR noise) must not be overruled by
    the words as they were."""
    page = _findings()
    page.pop("_by_id", None)
    page["words"] = [dict(w, bold=False) for w in page["words"]]       # no heading: no table
    assert RR.level_page(page) is page and "_by_id" not in page


def test_organized_writes_one_row_a_record_and_keeps_its_sentences():
    out = S.layout_document(_perc())
    rows = {}
    for c in out["pages"][0]:
        rows.setdefault(c["row"], []).append(c)
    texts = [[c["value"] for c in sorted(cs, key=lambda c: c["col"])] for _r, cs in sorted(rows.items())]
    assert ["N-1", "Stores", "Orders above $900 were not approved by two people. "
                             "nobody signed the second copy."] in texts
    assert ["N-2", "Garage", "Orders above $900 were not approved by two people. "
                             "the keys were left in the office."] in texts


def test_a_sentence_without_a_figure_stays_in_its_record_too():
    perc = RR.level_rows({"pages": [_findings("The store room was not locked during the night.")]})
    cells = S.layout_document(perc)["pages"][0]
    assert sum("was not locked" in str(c["value"]) for c in cells) == 2
    sheet = AP.build(perc)["sheets"][0]
    assert sum("was not locked" in c["text"] for b in sheet["blocks"] for c in b["cells"]) == 2


# -- the totals under a table ----------------------------------------------------

def _invoice(shift=0.0):
    t = {"role": "table"}
    return [text(0, 1, 0, "Chair", 20, **t), fig(0, 1, 1, 15, 200, **t), text(0, 1, 2, "pcs", 240, **t),
            fig(0, 1, 3, 515, 400, **t),
            text(0, 2, 2, "Subtotal:", 230, **t), fig(0, 2, 3, 915, 420, **t),
            text(0, 4, 0, "Delivery:", 230 + shift), fig(0, 4, 1, 58, 420),
            text(0, 5, 0, "Total due:", 230), fig(0, 5, 1, 973, 420)]


def test_totals_under_a_table_stand_in_its_columns():
    cells = _invoice()
    assert CL.totals_run_on(cells) == 4
    assert [c["col"] for c in cells[-4:]] == [2, 3, 2, 3]


def test_a_total_the_table_took_but_misplaced_is_put_right():
    cells = _invoice()
    cells[-2].update(col=1, role="table")
    cells[-1].update(col=2, role="table")
    CL.totals_run_on(cells)
    assert [c["col"] for c in cells[-2:]] == [2, 3]


def test_a_line_on_another_edge_ends_the_run():
    cells = _invoice(shift=-60.0)
    before = copy.deepcopy(cells)
    assert CL.totals_run_on(cells) == 0 and cells == before


# -- currency signs and years ----------------------------------------------------

def _signs():
    cells = [text(0, 0, 0, "Fourth", 300, 420), text(0, 1, 1, "2031", 300), text(0, 1, 2, "2030", 400)]
    for r, (a, b) in ((2, (196, 375)), (3, (51, 29)), (4, (145, 84))):
        signs = r == 2
        cells.append(text(0, r, 0, "Net", 10))
        if signs:
            cells += [text(0, r, 1, "$", 290), text(0, r, 3, "$", 390)]
        cells += [fig(0, r, 2 if signs else 1, a, 330), fig(0, r, 4 if signs else 2, b, 430)]
    return cells


def test_figures_beside_a_currency_sign_share_the_column_of_those_without():
    cells = _signs()
    CL.one_edge_one_column(cells)
    figures = [c for c in cells if isinstance(c["value"], int)]
    assert {c["col"] for c in figures if c["x1"] == 330} == {2}
    assert {c["col"] for c in figures if c["x1"] == 430} == {4}


def test_a_text_far_from_the_figures_is_no_heading_of_theirs():
    """A code printed at the left of a line, over the next line's figure."""
    cells = [text(0, 0, 0, "15", 20), text(0, 0, 1, "ABC", 80), fig(0, 0, 2, 50, 400),
             text(0, 1, 0, "16 DEF", 20), fig(0, 1, 1, 14, 400),
             text(0, 2, 0, "17 DEF", 20), fig(0, 2, 1, 60, 400)]
    CL.one_edge_one_column(cells)
    assert len({(c["row"], c["col"]) for c in cells}) == len(cells)
    assert next(c for c in cells if c["text"] == "ABC")["col"] == 1
    assert {c["col"] for c in cells if isinstance(c["value"], int)} == {2}


def test_the_labels_of_a_forms_boxes_are_not_torn_apart():
    """`2 Tax` over its amount, `4 Tax` over its amount, `6 Note` with none;
    another amount on the same edge stands beside a code, a column further."""
    cells = [text(0, 0, 1, "2 Tax withheld", 300, 390), fig(0, 1, 1, 2800, 400),
             text(0, 2, 1, "4 Tax withheld", 300, 390), fig(0, 3, 1, 1736, 400),
             text(0, 4, 1, "6 Note", 300, 340), text(0, 6, 1, "DD", 305), fig(0, 6, 2, 2500, 400)]
    before = copy.deepcopy(cells)
    assert CL.one_edge_one_column(cells) == 0 and cells == before


def test_a_figure_under_a_tables_figures_of_its_edge_stays():
    cells = [text(0, 0, 0, "Tax", 20, role="table"), fig(0, 0, 1, 45, 426, role="table"),
             text(1, 0, 0, "Net", 20), fig(1, 0, 1, 518, 426),
             text(1, 2, 0, "Gross", 20), text(1, 2, 1, "Taxes:", 240), fig(1, 2, 2, 750, 429)]
    before = copy.deepcopy(cells)
    assert CL.one_edge_one_column(cells) == 0 and cells == before


def test_years_stand_over_their_own_figures():
    cells = _signs()
    CL.one_edge_one_column(cells)
    CL.years_over_figures(cells)
    assert [c["col"] for c in cells if c["text"] in ("2031", "2030")] == [2, 4]
