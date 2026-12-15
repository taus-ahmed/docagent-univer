"""RUN T21 Phase 2: the column ladder (engine/column_ladder.py) and a text set
over the end of another text (engine/overset.py). Invented pages only."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend" / "engine"))

import column_ladder as CL  # noqa: E402
import overset as OV  # noqa: E402


def cell(row, col, text, x0, x1=None, **kw):
    c = {"row": row, "col": col, "text": text, "value": text, "page": 1, "align": "left",
         "colspan": 1, "rowspan": 1, "role": "text", "x0": x0, "x1": x1 or x0 + 5 * len(text)}
    c.update(kw)
    return c


def cols(cells):
    return {c["text"]: c["col"] for c in cells}


def fig(row, col, text, x1):
    return cell(row, col, text, x1 - 5 * len(text), x1, align="right")


def statement():
    """A head line of four facts, one of three, and labels with one figure
    column: five columns, one of them held by two facts of no common edge."""
    cells = [cell(0, 0, "1 Elm Row", 10), cell(0, 2, "Arbor Mills", 205), cell(0, 3, "Reg:", 330),
             cell(0, 4, "R-22", 420),
             cell(2, 0, "At close", 10), cell(2, 1, "Ref:", 120), cell(2, 2, "B-7", 160)]
    for r in range(4, 9):
        cells += [cell(r, 0, f"Line {r}", 10), fig(r, 4, f"{r},100", 460)]
    return cells, [10, 110, 155, 320, 400, 460]


def test_a_column_no_edge_holds_goes_and_each_cell_takes_its_own_side():
    cells, g = statement()
    before = sorted(c["text"] for c in cells)
    assert CL.drop_unprinted_columns(cells, [g], [{1}]) == 1
    at = cols(cells)
    assert len(g) == 5
    assert [at[t] for t in ("1 Elm Row", "Arbor Mills", "Reg:", "R-22")] == [0, 1, 2, 3]
    assert [at[t] for t in ("At close", "Ref:", "B-7")] == [0, 1, 2]
    assert at["4,100"] == at["8,100"] == 3
    assert sorted(c["text"] for c in cells) == before
    spots = [(c["row"], c["col"]) for c in cells]
    assert len(spots) == len(set(spots))


def test_a_column_two_rows_share_stays():
    cells, g = statement()
    cells.append(cell(3, 2, "B-8", 160))          # a second text on that edge
    assert CL.drop_unprinted_columns(cells, [g], [{1}]) == 0


def test_a_jittering_edge_on_neighbouring_rows_is_one_column():
    cells, g = statement()
    cells.append(cell(3, 2, "B-8", 168))          # eight points off the text right above it
    assert CL.drop_unprinted_columns(cells, [g], [{1}]) == 0


def test_nothing_moves_when_one_cell_has_no_free_place():
    cells, g = statement()
    cells += [cell(0, 1, "Suite", 112)]           # both sides of `Arbor Mills` are taken
    assert CL.drop_unprinted_columns(cells, [g], [{1}]) == 0


def test_a_table_cell_never_moves():
    cells, g = statement()
    for c in cells:
        if c["text"] == "B-7":
            c["role"] = "table"
    assert CL.drop_unprinted_columns(cells, [g], [{1}]) == 0


def test_a_text_is_not_set_right_over_another_rows_figures():
    """`B-7` may go left or right; right over the figures of the next row it
    would read as their heading, and left is taken."""
    cells, g = statement()
    cells = [c for c in cells if c["text"] not in ("Reg:", "R-22", "1 Elm Row", "Arbor Mills")]
    cells += [fig(3, 3, "77", 395), fig(1, 3, "78", 396)]
    CL.drop_unprinted_columns(cells, [g], [{1}])
    by = {c["text"]: c for c in cells}
    assert by["B-7"]["col"] != by["77"]["col"]


def test_a_name_on_its_signature_line_stands_over_its_caption():
    cells = [cell(0, 1, "R. Vale", 40), cell(0, 4, "J. Orr", 260),
             cell(1, 0, "Officer of the Arbor Mills", 10), cell(1, 3, "Signed for Elm Row", 240)]
    assert CL.stand_with_caption(cells) == 2
    at = cols(cells)
    assert at["R. Vale"] == 0 and at["J. Orr"] == 3


def test_a_label_before_the_text_keeps_it_in_its_own_column():
    cells = [cell(0, 0, "By:", 12, 25), cell(0, 1, "R. Vale", 40),
             cell(1, 0, "Officer of the Arbor Mills", 10)]
    assert CL.stand_with_caption(cells) == 0


def word(i, text, x0, x1, size, **kw):
    return {"id": f"w{i}", "text": text, "x0": x0, "x1": x1, "size": size, **{"top": 0, "bottom": size, **kw}}


def page(ws):
    ws = sorted(ws, key=lambda w: w["x0"])
    return {"pages": [{"page": 1, "words": ws, "lines": [
        {"id": "l1", "word_ids": [w["id"] for w in ws], "text": " ".join(w["text"] for w in ws)}]}]}


def overprinted(**kw):
    return page([word(1, "May", 100, 115, 8, **kw), word(2, "12,", 117, 128, 8, **kw),
                 word(3, "2031", 130, 148, 8, **kw), word(4, "GIFT", 122, 160, 14, **kw),
                 word(5, "CARD", 164, 200, 14, **kw)])


def test_a_title_set_over_a_date_is_a_text_of_its_own():
    perc = overprinted()
    out = OV.split_overset(perc)
    ln = out["pages"][0]["lines"][0]
    by = {w["id"]: w for w in out["pages"][0]["words"]}
    assert ln["text"] == "May 12, 2031 GIFT CARD"
    assert [bool(by[i].get("cell_start")) for i in ln["word_ids"]] == [False, False, False, True, False]
    assert perc["pages"][0]["lines"][0]["text"] == "May 12, GIFT 2031 CARD"      # the stored page is untouched


def line_of(perc):
    out = OV.split_overset(perc)["pages"][0]
    by = {w["id"]: w for w in out["words"]}
    cells = [[]]
    for i in out["lines"][0]["word_ids"]:
        if by[i].get("cell_start"):
            cells.append([])
        cells[-1].append(by[i]["text"])
    return [" ".join(c) for c in cells]


def test_a_title_that_starts_where_a_word_ends_still_leaves_the_date_whole():
    assert line_of(page([word(1, "May", 100, 115, 8), word(2, "12,", 117, 128, 8),
                         word(3, "2031", 131, 148, 8), word(4, "GIFT", 128, 166, 14),
                         word(5, "CARD", 170, 206, 14)])) == ["May 12, 2031", "GIFT CARD"]


def test_a_name_over_the_caption_it_signs():
    assert line_of(page([word(1, "SIGNED", 100, 134, 7.5), word(2, "Ida", 112, 127, 9, bold=True),
                         word(3, "Orr", 129, 143, 9, bold=True), word(4, "HERE", 136, 160, 7.5)])) \
        == ["SIGNED HERE", "Ida Orr"]


def test_the_checker_reads_the_covered_date_whole():
    import fidelity_invariants as FI
    import openpyxl
    perc = page([word(1, "May", 100, 115, 8), word(2, "12,", 117, 128, 8), word(3, "2031", 131, 148, 8),
                 word(4, "GIFT", 122, 166, 14)])
    wb = openpyxl.Workbook()
    wb.active["A1"] = "May"
    printed = FI.reading(perc["pages"], wb)["printed"]
    assert FI.norm("May 12, 2031") in printed
    assert FI.norm("May 13, 2031") not in printed


def test_small_letters_set_under_a_number_are_not_over_it():
    under = page([word(1, "12b", 100, 112, 7), word(2, "Code", 100.5, 103, 4, top=7.2, bottom=25)])
    assert OV.split_overset(under) is under


def test_words_that_only_touch_stay_together_and_a_scan_takes_the_digital_branch():
    side = page([word(1, "Form", 10, 24, 7), word(2, "K-9", 24, 60, 18)])
    assert OV.split_overset(side) is side
    # T22 step 4 (run 10): the OCR exit was deleted; an overprinted scan is
    # split exactly like the same page read from a text layer.
    scan, digital = overprinted(origin="ocr"), overprinted()
    assert OV.split_overset(scan) is not scan
    assert [ln["text"] for p in OV.split_overset(scan)["pages"] for ln in p["lines"]] == \
        [ln["text"] for p in OV.split_overset(digital)["pages"] for ln in p["lines"]]
