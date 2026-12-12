"""RUN T21 7B (run 107), checker corrections C29 and C30 (the I5 checker only;
no download changes through them).

C29: in the bounded line grouping, a word lying wholly INSIDE a line's extent
     cannot stretch it, so the stretch bound never refuses it. A small `Form`
     printed level with a large `1099-K` was left on a line of its own when the
     extent was exactly twice the median height (a float tie), and the cell
     `Form 1099-K` was then tied to a footer printing the same words.
C30: a field printed on the line below its row's main line starts at its own
     label, the line's first words - unless those words are the CONTINUATION
     of a wrapped cell in an earlier column (that cell's text begins on a line
     above: a box label's second line, a name and address block). Then the
     field starts at itself. A label written on ANOTHER row (a true fault)
     still counts as the field's own and is still caught."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from test_t21_7b_checker import FI, _i5, _switch, _w  # noqa: E402


def _box(t, x, top, bottom):
    return {"text": t, "x0": x, "x1": x + 6 * len(t), "top": top, "bottom": bottom}


def _level_words():
    """The measured case: page median height 6.96, a large glyph exactly twice
    it, three small words inside its extent (the last 6.95 tall)."""
    filler = [_box(f"w{i}", 40 + 30 * i, 600, 606.96) for i in range(12)]
    return filler + [_box("1099-K", 396.4, 365.52, 379.44),
                     _box("PAYEES", 281.3, 370.94, 377.90),
                     _box("TIN", 311.0, 370.94, 377.90),
                     _box("Form", 378.6, 370.94, 377.89)]


def _line_of(lines, text):
    return next(i for i, ln in enumerate(lines) if any(w["text"] == text for w in ln["words"]))


def test_c29_a_word_inside_the_extent_joins_its_line():
    lines = FI.page_lines(_level_words(), bounded=True)
    assert _line_of(lines, "Form") == _line_of(lines, "1099-K")


def test_c29_off_reproduces_the_lone_word():
    lines = _switch("C29_INSIDE_EXTENT", False, lambda: FI.page_lines(_level_words(), bounded=True))
    assert _line_of(lines, "Form") != _line_of(lines, "1099-K")


def test_c29_a_word_that_stretches_the_line_is_still_refused():
    words = _level_words() + [_box("Low", 500, 376.0, 383.0)]   # bottom below the extent
    lines = FI.page_lines(words, bounded=True)
    assert _line_of(lines, "Low") != _line_of(lines, "1099-K")


def test_c29_unbounded_grouping_unchanged():
    on = FI.page_lines(_level_words())
    off = _switch("C29_INSIDE_EXTENT", False, lambda: FI.page_lines(_level_words()))
    assert [[w["text"] for w in ln["words"]] for ln in on] == [[w["text"] for w in ln["words"]] for ln in off]


def _form_page():
    """A tall box's label (two printed lines) at x40, a TIN box at x280 whose
    value is printed under its label, an OMB box at x380."""
    return [_w("Filers", 40, 100), _w("Tin", 280, 100), _w("Omb", 380, 100),
            _w("street", 40, 112), _w("63-400", 300, 112),
            _w("Payer", 40, 160), _w("Amount", 280, 160)]


def test_c30_a_wrapped_cell_before_the_field_is_not_its_label():
    rows = [["Filers street", None, "Tin", "63-400", "Omb"],
            [None, None, None, None, None],
            ["Payer", None, "Amount"]]
    assert _i5(_form_page(), rows, "organized") == 0
    assert _switch("C30_WRAPPED_LEAD", False, lambda: _i5(_form_page(), rows, "organized")) >= 1


def test_c30_a_label_on_another_row_is_still_its_own_label():
    # the line's first word `street` is a cell of its OWN (row 2), not the
    # continuation of a wrapped cell: the value on row 1 is a true fault
    rows = [["Filers", None, "Tin", "63-400", "Omb"],
            ["street", None, None, None, None],
            ["Payer", None, "Amount"]]
    assert _i5(_form_page(), rows, "organized") >= 1


def test_c29_c30_ship_on():
    assert FI.C29_INSIDE_EXTENT is True
    assert FI.C30_WRAPPED_LEAD is True


# RUN T21 7B (run 108): C29 narrowed - only an extent that is ONE word's own
# span lets a word inside it join unbounded. The measured case (an OCR text
# layer): `name` starts the line, a tall `Department:` box on the next printed
# line chains its bottom down, and `Allowances` - printed level with
# `Department:`, a row below `Marital` - lay inside that chained extent.


def _chained_words():
    filler = [_box(f"w{i}", 40 + 30 * i, 600, 607.44) for i in range(12)]
    return filler + [_box("name", 144.7, 88.32, 96.96),
                     _box("Employee", 173.5, 88.32, 98.64),
                     _box("Marital", 446.2, 88.32, 95.04),
                     _box("1.", 81.6, 91.44, 99.12),
                     _box("John", 30.7, 92.88, 100.32),
                     _box("Department:", 175.7, 95.04, 105.60),
                     _box("Allowances", 445.9, 98.88, 105.12)]


def test_c29_a_chained_extent_does_not_take_a_word_of_the_next_row():
    lines = FI.page_lines(_chained_words(), bounded=True)
    assert _line_of(lines, "Allowances") != _line_of(lines, "Marital")


def test_c29_one_word_span_off_reproduces_the_wide_line():
    lines = _switch("C29_ONE_WORD_SPAN", False,
                    lambda: FI.page_lines(_chained_words(), bounded=True))
    assert _line_of(lines, "Allowances") == _line_of(lines, "Marital")


def test_c29_one_word_span_keeps_the_large_glyph_case():
    lines = FI.page_lines(_level_words(), bounded=True)
    assert _line_of(lines, "Form") == _line_of(lines, "1099-K")
    assert FI.C29_ONE_WORD_SPAN is True


# RUN T21 7B (run 108), checker correction C31: a word is level with a line
# only when its middle lies inside the line's CORE (median top to median
# bottom of its words), or the core's middle inside the word. The measured
# case (a scan): `Federal` overlapped the extent of the line above, which a
# tall `Department` box had stretched, and left `4 income tax` behind.


def _core_words():
    filler = [_box(f"w{i}", 40 + 30 * i, 600, 605.28) for i in range(12)]
    return filler + [_box("reported", 163.0, 455.76, 461.52),
                     _box("are:", 191.0, 456.48, 460.32),
                     _box("Department", 501.1, 456.48, 464.16),
                     _box("Federal", 390.0, 460.80, 465.84),
                     _box("3", 280.1, 461.04, 466.32),
                     _box("4", 380.6, 461.04, 465.84),
                     _box("tax", 438.5, 461.04, 465.60),
                     _box("income", 414.2, 461.76, 465.84)]


def test_c31_a_word_below_the_core_starts_its_own_line():
    lines = _switch("C31_CORE_LEVEL", True, lambda: FI.page_lines(_core_words(), bounded=True))
    assert _line_of(lines, "Federal") == _line_of(lines, "4") == _line_of(lines, "income")
    assert _line_of(lines, "Federal") != _line_of(lines, "reported")


def test_c31_off_reproduces_the_split_label():
    lines = _switch("C31_CORE_LEVEL", False, lambda: FI.page_lines(_core_words(), bounded=True))
    assert _line_of(lines, "Federal") == _line_of(lines, "reported")


def test_c31_unbounded_grouping_unchanged():
    on = _switch("C31_CORE_LEVEL", True, lambda: FI.page_lines(_core_words()))
    off = _switch("C31_CORE_LEVEL", False, lambda: FI.page_lines(_core_words()))
    assert [[w["text"] for w in ln["words"]] for ln in on] == \
        [[w["text"] for w in ln["words"]] for ln in off]
    assert FI.C31_CORE_LEVEL is False      # ships OFF (run 108)
