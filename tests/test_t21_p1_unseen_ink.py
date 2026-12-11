"""RUN T21 P1: text in the colour of its own ground is not read as printed.

A statement can carry a minus sign after every amount and show only those that
count, the others white on white. Read as printed they turn a deposit into a
withdrawal. The page's own drawing order says what lies under each glyph
(engine/hidden_text.py); anything uncertain stays. Synthetic pages, invented
values.
"""
from __future__ import annotations

import pytest

from tests.test_t21_p1_hidden_text import _boot, _box, _read, _text  # noqa: F401

WHITE, GREY, NAVY = "1 1 1 rg", "0.88 0.88 0.88 rg", "0.05 0.14 0.25 rg"


def _ink(x, y, text, colour, size=9):
    return ("raw", f"q {colour} BT /FR {size} Tf 1 0 0 1 {x} {y} Tm ({text}) Tj ET Q")


@pytest.mark.parametrize("ground,ink", [(None, WHITE), (GREY, GREY), (WHITE, WHITE)])
def test_a_sign_in_the_colour_of_its_ground_does_not_turn_the_amount(tmp_path, ground, ink):
    """The amount printed without a sign is positive, the one printed with a
    sign stays negative."""
    words, removed = _read(tmp_path, ([_box(40, 690, 400, 20, ground)] if ground else []) + [
        _text(60, 700, "Deposit"), _text(200, 700, "500.00"), _ink(228.5, 700, "-", ink),
        _text(60, 670, "Draft"), _text(200, 670, "75.00"), _text(222.6, 670, "-")])
    assert "500.00" in words and "75.00-" in words, words
    assert "-" not in words
    assert "background" in " ".join(removed.values())


def test_white_words_on_the_bare_page_are_not_printed(tmp_path):
    """A column the page leaves blank stays blank."""
    words, _removed = _read(tmp_path, [
        _text(60, 700, "Lender"), _text(200, 700, "Broker"),
        _text(60, 680, "Alder Bank"), _ink(200, 680, "Quiet Homes 45123", WHITE)])
    assert "Alder" in words
    assert not set(words) & set(["Quiet", "Homes", "45123"])


def test_white_words_on_a_dark_bar_are_printed(tmp_path):
    words, removed = _read(tmp_path, [
        _box(40, 690, 400, 20, NAVY), _ink(60, 700, "Date", WHITE), _ink(200, 700, "2024 Total", WHITE),
        _text(60, 680, "Deposits"), _text(200, 680, "80.00")])
    assert set(["Date", "2024", "Total"]) <= set(words) and not removed


def test_headings_left_as_dark_as_their_bar_still_name_the_columns(tmp_path):
    words, removed = _read(tmp_path, [
        _box(40, 690, 400, 20, NAVY), _ink(60, 700, "Item / Work", NAVY), _ink(200, 700, "Amount", NAVY),
        _text(60, 680, "Repair"), _text(200, 680, "80.00")])
    assert set(["Item", "/", "Work", "Amount"]) <= set(words) and not removed


TWO_OUTLINES = ("raw", "q 0 0 0 rg 195 696 m 275 696 l 275 712 l 195 712 l h "
                       "400 600 m 420 600 l 420 610 l h f Q")
THICK_LINE = ("raw", "q 0 0 0 RG 16 w 195 703 m 275 703 l S Q")


@pytest.mark.parametrize("under", [TWO_OUTLINES, THICK_LINE])
def test_white_text_on_a_ground_that_is_not_known_stays(tmp_path, under):
    """Nothing proves that the text is unseen: a lost value is worse."""
    words, removed = _read(tmp_path, [
        _text(60, 680, "Balance"), _text(200, 680, "80.00"), under, _ink(200, 700, "125.00", WHITE)])
    assert "125.00" in words and not removed
