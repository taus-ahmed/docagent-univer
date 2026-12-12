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


# ── a centred letterhead has no stacks (`_centred_lines`) ────────────────────

def _cell(r, k, ws, role):
    return {"_ws": ws, "_r": r, "_col": k, "_label": None, "_role": role}


def _word(i, t, x0):
    return dict(id=i, text=t, x0=x0, x1=x0 + 6 * len(t), size=9)


def _centred(r, mid, parts):
    """parts: [(text, role)] centred on `mid`, 6 pt a letter, 12 pt apart."""
    width = sum(6 * len(t) for t, _ in parts) + 12 * (len(parts) - 1)
    out, x = [], mid - width / 2.0
    for k, (t, role) in enumerate(parts):
        out.append(_cell(r, k, [_word(f"{r}-{k}", t, x)], role))
        x += 6 * len(t) + 12
    return out


def _cols(cells, r):
    row = sorted((c for c in cells if c["_r"] == r), key=lambda c: c["_col"])
    return [c["_ws"][0]["text"] for c in row], [c["_col"] for c in row]


def test_centred_lines_keep_their_own_order():
    cells = (_centred(0, 300, [("1 Long Quay Road, Townville", "text"), ("Reg:", "label"),
                               ("55-12", "value")])
             + _centred(1, 300, [("As of May 2, 2031", "text"), ("Ref No:", "label"),
                                 ("QX-9", "value")]))
    S._stack_columns(cells, 8.0)
    assert _cols(cells, 0)[1] == [0, 1, 2]
    assert _cols(cells, 1)[1] == [0, 1, 2]


def test_centred_lines_of_one_width_keep_their_own_order():
    cells = (_centred(0, 300, [("Unit 4 Quay Road", "text"), ("Reg:", "label"), ("55-12", "value")])
             + _centred(1, 300, [("As of May 2", "text"), ("Ref No:", "label"), ("QX-90012", "value")]))
    S._stack_columns(cells, 8.0)
    assert _cols(cells, 0)[1] == [0, 1, 2] and _cols(cells, 1)[1] == [0, 1, 2]


def test_left_aligned_blocks_still_stack():
    # a line printing only the right-hand block stays in that block's columns
    cells = [_cell(0, 0, [_word("a", "Name:", 50)], "label"), _cell(0, 1, [_word("b", "Ann", 92)], "value"),
             _cell(0, 2, [_word("c", "Date:", 300)], "label"), _cell(0, 3, [_word("d", "5/2", 342)], "value"),
             _cell(1, 0, [_word("e", "Ref:", 300)], "label"), _cell(1, 1, [_word("f", "Q9", 336)], "value")]
    S._stack_columns(cells, 8.0)
    assert _cols(cells, 1) == (["Ref:", "Q9"], [2, 3])


# ── run 52: the trigger is narrowed to letterhead lines ──────────────────────

def _by_row(cells):
    out = {}
    for c in cells:
        out.setdefault(c["_r"], []).append(c)
    return out


def test_centred_notes_of_one_piece_are_no_letterhead():
    # a receipt's closing notes: centred, one piece each - they keep their
    # stacks (freed of them they fell into one column and read as prose)
    cells = (_centred(0, 300, [("Within 9 days of purchase", "text")])
             + _centred(1, 300, [("Up to 9 items with receipt", "text")])
             + _centred(2, 300, [("Seasonal items are final", "text")]))
    assert S._centred_lines(_by_row(cells)) is False


def test_centred_totals_of_label_and_figure_are_no_letterhead():
    cells = (_centred(0, 300, [("SUBTOTAL", "label"), ("$22.50", "value")])
             + _centred(1, 300, [("TOTAL", "label"), ("$23.17", "value")]))
    assert S._centred_lines(_by_row(cells)) is False


def test_centred_line_of_three_pieces_with_a_label_is_a_letterhead():
    cells = (_centred(0, 300, [("1 Long Quay Road", "text"), ("Reg:", "label"), ("55-12", "value")])
             + _centred(1, 300, [("Statement of Position", "text")]))
    assert S._centred_lines(_by_row(cells)) is True
