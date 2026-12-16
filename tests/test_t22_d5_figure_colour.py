"""RUN T22 D5 (colour of a figure): every printed glyph colour is kept on its
cell. Synthetic cells, neutral text. The fault: a coloured figure printed on
a light filled band was written in the page's colour and then recoloured
black by the writer's contrast repair (WCAG 4.5), which was made for colours
the WRITER chose; the page itself shows that colour on that fill."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

LIGHT = "F2F2F2"          # a light grey band
RED = "FF0000"            # contrast on LIGHT about 3.6, under 4.5


def _write(cells):
    from openpyxl import Workbook
    from app.services import excel_as_printed as XAP
    ws = Workbook().active
    XAP.write_as_printed(ws, {"sheets": [{"col_widths": [40.0, 40.0],
                                          "blocks": [{"page": 1, "cells": cells}]}]})
    return ws


def _cell(row, col, value, **kw):
    c = {"row": row, "col": col, "value": value, "align": "right" if col else "left",
         "pt": 10.0, "size": 11, "page": 1, "x0": 100.0 * col, "x1": 100.0 * col + 80}
    c.update(kw)
    return c


def _rgb(x):
    col = x.font.color
    return (col.rgb[-6:].upper() if col is not None and isinstance(col.rgb, str) else "000000")


def test_a_printed_colour_on_a_printed_fill_is_kept():
    ws = _write([_cell(0, 0, "Total", fill=LIGHT),
                 _cell(0, 1, 123.45, fill=LIGHT, font_color=RED, colour_on_fill_printed=True)])
    assert _rgb(ws["B1"]) == RED


def test_the_workbook_wide_contrast_pass_keeps_it_too():
    """The download runs fix_contrast once more over every sheet (after the
    review marks); the printed pair survives it, unless a review fill has
    replaced the page's fill (then the repair is for the writer's fill)."""
    from openpyxl.styles import PatternFill
    from app.services import excel_fit
    ws = _write([_cell(0, 1, 123.45, fill=LIGHT, font_color=RED, colour_on_fill_printed=True),
                 _cell(1, 1, 67.89, fill=LIGHT, font_color=RED, colour_on_fill_printed=True)])
    ws["B2"].fill = PatternFill(fill_type="solid", fgColor="FFC7CE")
    excel_fit.fix_contrast(ws)
    assert _rgb(ws["B1"]) == RED
    assert _rgb(ws["B2"]) == "000000"


def test_a_writer_chosen_colour_on_a_fill_is_still_repaired():
    """No printed pair: the contrast repair stands (white text on a light fill)."""
    ws = _write([_cell(0, 1, 123.45, fill=LIGHT, font_color="FFFFFF")])
    assert _rgb(ws["B1"]) == "000000"


def test_fix_contrast_keeps_the_given_coordinates():
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from app.services import excel_fit
    ws = Workbook().active
    for k in ("A1", "A2"):
        ws[k] = 5
        ws[k].fill = PatternFill(fill_type="solid", fgColor=LIGHT)
        ws[k].font = Font(color=RED)
    assert excel_fit.fix_contrast(ws, {"A1"}) == 1
    assert _rgb(ws["A1"]) == RED and _rgb(ws["A2"]) == "000000"


def _w(text, color):
    return {"text": text, "color": color}


def test_a_mark_in_another_colour_does_not_split_a_figures_colour():
    """A black `$` printed by a form beside a figure entered in blue: the
    cell is blue (the old rule called the two colours mixed: black)."""
    import as_printed as AP
    assert AP.text_colour([_w("$", [0.0, 0.0, 0.0]), _w("4,321.00", [0.0, 0.0, 0.5])]) == "000080"


def test_words_of_two_colours_stay_mixed():
    import as_printed as AP
    assert AP.text_colour([_w("alpha", [0.0, 0.0, 0.0]), _w("12.50", [1.0, 0.0, 0.0])]) is None


def test_checker_i31_sees_a_figure_that_lost_its_colour():
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    import fidelity_invariants as FI
    pages = [{"page": 1, "words": [
        {"text": "1,234.50", "color": [1.0, 0.0, 0.0], "origin": "text"},
        {"text": "99.00", "color": [0.0], "origin": "text"},
        {"text": "7.25", "color": [1.0, 0.0, 0.0], "origin": "text"},
        {"text": "7.25", "color": [0.0, 0.0, 0.0], "origin": "text"}]}]
    printed = FI.printed_figure_colours(pages)
    ws = Workbook().active
    ws["A1"], ws["A2"], ws["A3"], ws["A4"] = 1234.5, 1234.5, 99, 7.25
    ws["A1"].fill = PatternFill(fill_type="solid", fgColor=LIGHT)
    ws["A2"].font = Font(color=RED)
    got = [FI.figure_colour_breach(ws[k], printed) for k in ("A1", "A2", "A3", "A4")]
    assert got[0] == "font 000000 printed FF0000"       # black on the band: breach
    assert got[1:] == ["", "", ""]                      # red kept; black; two colours


def test_checker_i31_counts_a_bare_whole_number_as_a_printing():
    """RUN T23 R5 (iii): a cell `0` printed as a bare `0` in one colour, and
    a `0.00` total elsewhere in another. The cell's own printing was not
    counted, so it was judged against the total's colour (a false breach).
    Both printings count: two colours, not judged."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    import fidelity_invariants as FI
    printed = FI.printed_figure_colours([{"page": 1, "words": [
        {"text": "0", "color": [0.6, 0.2, 0.5], "origin": "text"},
        {"text": "0.00", "color": [0.1, 0.2, 0.6], "origin": "text"}]}])
    assert len(printed[FI.key(0.0)]) == 2
    ws = Workbook().active
    ws["A1"] = 0
    ws["A1"].font = Font(color="993380")
    assert FI.figure_colour_breach(ws["A1"], printed) == ""


def test_checker_i31_one_quantisation_step_is_the_same_colour():
    # run 31: a 0-1 page colour truncated by one side and rounded by the other
    # lands one 8-bit step apart per channel; that is the same ink. Two steps,
    # or black against a colour, is still a breach.
    from openpyxl import Workbook
    from openpyxl.styles import Font
    import fidelity_invariants as FI
    c = [0.05, 0.14, 0.25]                  # rounds to 0D2440, truncates to 0C233F
    printed = FI.printed_figure_colours([{"page": 1, "words": [
        {"text": "3,210.00", "color": c, "origin": "text"}]}])
    assert printed[FI.key(3210.0)] == {"0D2440"}
    ws = Workbook().active
    ws["A1"], ws["A2"], ws["A3"] = 3210.0, 3210.0, 3210.0
    ws["A1"].font = Font(color="0C233F")
    ws["A2"].font = Font(color="0B2440")
    got = [FI.figure_colour_breach(ws[k], printed) for k in ("A1", "A2", "A3")]
    assert got[0] == ""
    assert got[1] == "font 0B2440 printed 0D2440"
    assert got[2] == "font 000000 printed 0D2440"


def test_a_cell_of_marks_only_keeps_its_marks_colour():
    import as_printed as AP
    assert AP.text_colour([_w("*", [1.0, 0.0, 0.0])]) == "FF0000"
