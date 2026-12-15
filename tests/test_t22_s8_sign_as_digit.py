"""RUN T22 step 8 (owner S1.3): a currency sign read as a digit.

A column whose figures all print a currency sign holds one read without it and
with one digit too many in front, which makes it more than twice any other
figure of the column. The digit is the sign. Synthetic geometry, neutral
figures; no document."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "engine"))
sys.path.insert(0, str(ROOT / "backend"))

import two_readers as T  # noqa: E402


def word(i, text, x1=300.0, top=100.0):
    return {"id": f"w{i}", "text": text, "x0": x1 - 6 * len(text), "x1": x1, "top": top, "bottom": top + 10,
            "conf": 90.0, "origin": "ocr"}


def col(*texts, x1=300.0):
    return [word(i, t, x1=x1, top=100 + 14 * i) for i, t in enumerate(texts)]


def test_the_sign_read_as_a_digit_is_written_back_and_marked():
    p = {"page": 1, "words": col("$4,210.10", "$5,032.44", "84,977.03", "$3,861.90", "$4,400.00")}
    bad = T._signs_restored(p, [])
    w = p["words"][2]
    assert w["text"] == "$4,977.03" and w["read_as"] == "84,977.03"
    assert [(b["id"], b["now"], b["why"]) for b in bad] == [("w2", "$4,977.03", "best")]


def test_two_in_one_column_are_both_found():
    ws = col("$4,210.10", "34,977.03", "$5,032.44", "$3,861.90", "54,400.00")
    assert [(w["id"], t) for w, t in T._sign_as_digit(ws)] == [("w1", "$4,977.03"), ("w4", "$4,400.00")]


def test_a_large_figure_that_is_not_outsized_stays():
    # 34,977.03 among figures of the same size: a real figure, sign dropped or not
    ws = col("$24,210.10", "$35,032.44", "34,977.03", "$31,861.90")
    assert T._sign_as_digit(ws) == []


def test_a_column_that_prints_no_sign_stays():
    ws = col("4,210.10", "5,032.44", "84,977.03", "3,861.90")
    assert T._sign_as_digit(ws) == []


def test_a_digit_that_is_no_sign_glyph_stays():
    ws = col("$4,210.10", "$5,032.44", "14,977.03", "$3,861.90")
    assert T._sign_as_digit(ws) == []


def test_another_column_is_not_this_one():
    ws = col("$4,210.10", "$5,032.44", "$3,861.90", x1=300.0) + [word(9, "84,977.03", x1=500.0, top=128)]
    assert T._sign_as_digit(ws) == []
