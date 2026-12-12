"""RUN T21 Phase 3 (I22): a mark printed only to separate facts on one line
(`|`, a middle dot, a bullet) ends the piece before it; a `Label:` after it
never runs back over it into the text before. Invented words only."""
from __future__ import annotations

from tests.harness import bootstrap as bs

bs.bootstrap()

import structure_engine as S  # noqa: E402


def _seg(*texts):
    out, x = [], 10.0
    for t in texts:
        out.append(dict(id=f"{t}{x}", text=t, x0=x, x1=x + 6 * len(t), bottom=10, baseline=10, size=8))
        x += 6 * len(t) + 3
    return out


def _got(seg):
    return [(" ".join(w["text"] for w in ws), r) for ws, r in S.split_pairs(seg)]


def test_text_then_mark_then_label_is_three_pieces():
    got = _got(_seg("12", "Elm", "Road,", "Townville", "|", "Reg:", "55-1234567"))
    assert got == [("12 Elm Road, Townville", "text"), ("|", "sep"),
                   ("Reg:", "label"), ("55-1234567", "value")]


def test_a_date_line_with_a_mark_keeps_the_date_apart_from_the_label():
    got = _got(_seg("As", "of", "March", "3,", "2031", "|", "Ref", "No:", "QX-9"))
    assert ("Ref No:", "label") in got and ("QX-9", "value") in got
    assert not any("2031" in t and "Ref" in t for t, _r in got)


def test_two_pairs_with_a_mark_between_are_two_pairs():
    got = _got(_seg("Tel:", "555", "0101", "·", "Fax:", "555", "0102"))
    assert got == [("Tel:", "label"), ("555 0101", "value"), ("·", "sep"),
                   ("Fax:", "label"), ("555 0102", "value")]


def test_no_mark_unchanged():
    got = _got(_seg("Blue", "Ltd", "Phone:", "555"))
    assert got == [("Blue Ltd Phone:", "label"), ("555", "value")]


def test_every_word_is_kept():
    seg = _seg("North", "Unit", "|", "Code:", "7", "|", "Zone:", "B2")
    got = S.split_pairs(seg)
    assert sorted(w["id"] for ws, _r in got for w in ws) == sorted(w["id"] for w in seg)


def test_a_mark_at_the_edge_is_left_as_before():
    seg = _seg("|", "Code:", "7")
    assert [r for _w, r in S.split_pairs(seg)] == ["label", "value"]
