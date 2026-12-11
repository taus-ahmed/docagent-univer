"""RUN T10 stage 5: Regular layout open items, on synthetic pages (not from
the corpus)."""
from __future__ import annotations

import contextlib
import io

from tests.harness import bootstrap as bs

bs.bootstrap()

from tests.run_q_support import make_pdf  # noqa: E402


def _layout(path):
    import perception as P
    import structure_engine as S
    with contextlib.redirect_stdout(io.StringIO()):
        perc = P.read_document(path)
        return S.layout_document(perc)


def _rows(page_cells):
    rows = {}
    for c in page_cells:
        rows.setdefault(c["row"], []).append((c["col"], str(c.get("text") or c.get("value"))))
    return [" | ".join(t for _c, t in sorted(v)) for _r, v in sorted(rows.items())]


def _stmt_pages(n, first_heads_on_p2=True, extra_title=False, new_table_p2=False):
    """n pages; page 1 opens a table of 18 rows, pages 2..n reprint a running
    header `ACME HOLDER Account Number: 9911` at the top, then (page 2) the
    same headings and more rows of that table, then a new table."""
    pages = []
    p1 = [(60, 760, "STATEMENT OF ACCOUNT"), (60, 740, "Statement Date: 03/31/2024"),
          (60, 700, "Date"), (160, 700, "Description"), (400, 700, "Amount"),
          (480, 700, "Balance")]
    y = 680
    for i in range(18):
        p1 += [(60, y, f"03/{i + 1:02d}/2024"), (160, y, f"Item {i}"),
               (400, y, f"{10 + i}.00"), (480, y, f"{100 + i}.00")]
        y -= 18
    pages.append(p1)
    for k in range(2, n + 1):
        pg = [(60, 760, "ACME HOLDER Account Number: 9911")]
        y = 730
        if extra_title and k == 2:
            pg += [(60, y, "IMPORTANT NOTICE TO CUSTOMERS")]
            y -= 30
        if k == 2:
            if new_table_p2:
                pg += [(60, y, "Ref"), (200, y, "Kind"), (400, y, "Fee")]
                y -= 18
                for i in range(4):
                    pg += [(60, y, f"R{i}"), (200, y, f"Kind {i}"), (400, y, f"{i}.50")]
                    y -= 18
            elif first_heads_on_p2:
                pg += [(60, y, "Date"), (160, y, "Description"), (400, y, "Amount"),
                       (480, y, "Balance")]
                y -= 20
                for i in range(6):
                    pg += [(60, y, f"03/{20 + i:02d}/2024"), (160, y, f"Item {18 + i}"),
                           (400, y, f"{30 + i}.00"), (480, y, f"{200 + i}.00")]
                    y -= 18
            y -= 30
        pg += [(60, y, "SUMMARY"), (60, y - 30, "Code"), (200, y - 30, "Count"),
               (400, y - 30, "Total")]
        y -= 50
        for i in range(3):
            pg += [(60, y, f"C{k}{i}"), (200, y, f"{i + 1}"), (400, y, f"{k * 10 + i}.00")]
            y -= 18
        pages.append(pg)
    return pages


def _header_row_index(rows):
    return next(i for i, r in enumerate(rows) if r.startswith("ACME HOLDER"))


def test_a_kept_running_header_never_sits_between_a_table_and_its_continuation(tmp_path):
    lay = _layout(make_pdf(tmp_path / "a.pdf", _stmt_pages(4)))
    rows = _rows(lay["pages"][1])
    h = _header_row_index(rows)
    # the continued rows come BEFORE the header on its page, the next table after
    assert any("Item 23" in r for r in rows[:h])
    assert any(r.startswith("SUMMARY") for r in rows[h + 1:])
    # kept once: no other page prints it
    assert not any("ACME HOLDER" in r for p in lay["pages"][2:] for r in _rows(p))


def test_a_header_over_a_new_table_stays_at_the_top(tmp_path):
    lay = _layout(make_pdf(tmp_path / "b.pdf", _stmt_pages(4, new_table_p2=True)))
    rows = _rows(lay["pages"][1])
    assert _header_row_index(rows) == 0


def test_a_header_with_other_text_before_the_table_stays_where_printed(tmp_path):
    lay = _layout(make_pdf(tmp_path / "c.pdf", _stmt_pages(4, extra_title=True)))
    rows = _rows(lay["pages"][1])
    assert _header_row_index(rows) == 0


def _c(row, col, value, bold=False):
    return {"row": row, "col": col, "value": value, "bold": bold}


def test_page_join_with_a_bold_group_key_on_every_record():
    from app.services.excel_organized import _continues_rows
    prev = [_c(9, 0, "300", True), _c(9, 1, "ACME", True), _c(9, 2, "A1"), _c(9, 7, 5.0)]
    # the same group carried on: no blank row
    assert _continues_rows(prev, [_c(0, 0, "300", True), _c(0, 1, "ACME", True),
                                  _c(0, 2, "A2"), _c(0, 7, 6.0)])
    # a new group starting at the top of the page: the table still continues
    assert _continues_rows(prev, [_c(0, 0, "301", True), _c(0, 1, "BETA", True),
                                  _c(0, 2, "B1"), _c(0, 7, 1.0)])
    # a bold heading row is never a continuation
    assert not _continues_rows(prev, [_c(0, 0, "INVOICE", True), _c(0, 1, "P.O.", True),
                                      _c(0, 2, "DATE", True)])


def test_a_group_heading_at_a_page_foot_continues_into_its_rows():
    from app.services.excel_organized import _continues_rows
    prev = [_c(30, 0, "295", True), _c(30, 1, "DELTA", True)]
    assert _continues_rows(prev, [_c(0, 0, "295", True), _c(0, 1, "DELTA", True),
                                  _c(0, 2, "D1"), _c(0, 7, 9.0)])
    # another group's rows: a new block
    assert not _continues_rows(prev, [_c(0, 0, "296", True), _c(0, 1, "EPSILON", True),
                                      _c(0, 2, "E1"), _c(0, 7, 9.0)])
    # a bold title alone over unrelated text
    assert not _continues_rows([_c(5, 0, "SUMMARY", True)], [_c(0, 0, "Note")])


def _w(i, text, x0, x1, top, bottom, origin="ocr", size=None):
    return {"id": f"w{i}", "text": text, "x0": x0, "x1": x1, "top": top, "bottom": bottom,
            "baseline": bottom, "size": size or (bottom - top), "rotation": 0,
            "origin": origin}


def test_a_logo_read_by_ocr_in_two_heights_is_one_run_and_one_cell():
    import perception as P
    import structure_geometry as G
    ws = [_w(1, "CARSON", 45, 182, 75.1, 92.2), _w(2, "BANK", 198, 289, 75.6, 99.8),
          _w(3, "Branch:", 421, 455, 86.6, 95.6, origin="text", size=9),
          _w(4, "Date", 45, 70, 200, 209, origin="text", size=9),
          _w(5, "Amount", 300, 340, 200, 209, origin="text", size=9)]
    lines = P._lines_for(ws, 1)
    logo = next(ln for ln in lines if "w1" in ln["word_ids"])
    assert "w2" in logo["word_ids"] and "w3" not in logo["word_ids"]
    page = {"words": ws, "lines": lines}
    segs = G.segments(page, logo)
    assert [[w["text"] for w in s] for s in segs] == [["CARSON", "BANK"]]


def test_ocr_words_far_apart_or_of_body_size_stay_apart():
    import perception as P
    import structure_geometry as G
    # far apart (gap larger than the letters): two runs
    ws = [_w(1, "NORTH", 40, 120, 70, 90), _w(2, "SOUTH", 300, 380, 72, 96),
          _w(3, "x", 40, 46, 300, 309, origin="text", size=9),
          _w(4, "y", 60, 66, 320, 329, origin="text", size=9)]
    lines = P._lines_for(ws, 1)
    page = {"words": ws, "lines": lines}
    segs = [[w["text"] for w in sg] for ln in lines for sg in G.segments(page, ln, gut=8.0)]
    assert ["NORTH"] in segs and ["SOUTH"] in segs
    # body-size OCR words in table columns: the gutter decides, as before
    ws = [_w(1, "12.00", 40, 70, 100, 109), _w(2, "Fee", 85, 100, 100, 109),
          _w(3, "Item", 40, 62, 120, 129), _w(4, "x", 300, 305, 120, 129)]
    lines = P._lines_for(ws, 1)
    page = {"words": ws, "lines": lines}
    row = next(ln for ln in lines if "w1" in ln["word_ids"])
    assert len(G.segments(page, row, gut=8.0)) == 2


def test_text_layer_words_are_never_joined_by_the_ocr_rule():
    import perception as P
    ws = [_w(1, "BIG", 45, 120, 75, 92, origin="text"),
          _w(2, "TITLE", 135, 220, 76, 100, origin="text")]
    lines = P._lines_for(ws, 1)
    assert len(lines) == 2


def _framed_page(boxes, straddle=False):
    """A perception page: each box (x0, x1, title, [(amount, label)]) is drawn
    by a rule over and under it; its title is printed just above it."""
    import perception as P
    words, edges, k = [], [], [0]

    def word(t, x0, top, size=8.0):
        k[0] += 1
        w = {"id": f"w{k[0]}", "text": t, "x0": x0, "x1": x0 + 5.0 * len(t),
             "top": top, "bottom": top + size, "baseline": top + size, "size": size,
             "rotation": 0, "origin": "text"}
        words.append(w)
    for x0, x1, title, rows in boxes:
        word(title, x0 + 10, 100)
        edges.append([x0, x1, 115.0])
        for i, (amt, lab) in enumerate(rows):
            # each box prints its rows a little lower than the one before it
            y = 125 + 14 * i + 2.5 * (x0 // 200)
            word(amt, x0 + 8, y)
            word(lab, x0 + 70, y)
        edges.append([x0, x1, 125 + 14 * len(rows) + 10.0])
    if straddle:
        word("ACROSS-THE-BOXES-LINE", boxes[0][1] - 40, 140)
    page = {"page": 1, "width": 812.0, "height": 612.0, "words": words,
            "edges": {"h": edges, "v": []}, "rules": [], "boxes": [], "removed": []}
    page["lines"] = P._lines_for(words, 1)
    for ln in page["lines"]:
        ln["size"] = 8.0
    return page


def _layout_page(page):
    import structure_engine as S
    with contextlib.redirect_stdout(io.StringIO()):
        return S.layout_document({"pages": [page]})


_ROWS = [("100.00", "Salary"), ("20.00", "Bonus"), ("5.00", "Tips")]


def test_boxes_side_by_side_are_laid_out_side_by_side_row_by_row():
    page = _framed_page([(20, 190, "Box1", _ROWS), (220, 390, "Box3", _ROWS),
                         (420, 590, "Box5", _ROWS)])
    cells = _layout_page(page)["pages"][0]
    at = {str(c["value"]): (c["row"], c["col"]) for c in cells}
    # titles on one row, left to right as printed
    assert at["Box1"][0] == at["Box3"][0] == at["Box5"][0]
    assert at["Box1"][1] < at["Box3"][1] < at["Box5"][1]
    # no two boxes share a column. RUN T21 P2: the empty spacer column between
    # them goes (the column ladder: the fewest columns that keep each box whole)
    held = {}
    for k in ("Box1", "Box3", "Box5"):
        right = min([at[o][1] for o in ("Box3", "Box5") if at[o][1] > at[k][1]] + [99])
        held[k] = {c["col"] for c in cells if at[k][1] <= c["col"] < right}
        assert len(held[k]) >= 2, held
    # the n-th record of each box on the same row, though printed 2.5 pt lower
    rows_of = {}
    for c in cells:
        if str(c["value"]) == "Bonus":
            rows_of.setdefault("Bonus", set()).add(c["row"])
    assert len(rows_of["Bonus"]) == 1


def test_one_box_alone_is_laid_out_as_before():
    import structure_engine as S
    page = _framed_page([(20, 190, "Box1", _ROWS)])
    assert S._panel_bands(page) == []


def test_a_word_across_two_boxes_means_no_side_by_side_layout():
    import structure_engine as S
    page = _framed_page([(20, 190, "Box1", _ROWS), (220, 390, "Box3", _ROWS)],
                        straddle=True)
    assert S._panel_bands(page) == []


def test_a_total_inside_a_sentence_is_not_a_printed_total():
    import source_inventory as SI
    assert SI._total_in_a_sentence(
        "Note: Total Social Security Wage Base Not to Exceed $176,100")
    assert SI._total_in_a_sentence(
        "The total shown here is the amount we may charge you at most 450.00")
    assert not SI._total_in_a_sentence("Total Amount of Checks $1,783.32")
    assert not SI._total_in_a_sentence("Total deposits and other credits 18,041.50")
    assert not SI._total_in_a_sentence("SUBTOTAL 4,880.00")


def _hw(t, x0, x1):
    return {"text": t, "x0": x0, "x1": x1, "top": 100, "bottom": 108}


def test_a_value_under_a_repeated_heading_is_under_its_own_column():
    import text_layer as TL
    heads = [("Number", 40, 70), ("Date", 90, 110), ("Amount", 140, 170),
             ("Number", 220, 250), ("Date", 270, 290), ("Amount", 320, 350)]
    bands = TL.Bands({"Number": (40, 70), "Date": (90, 110), "Amount": (140, 170)})
    bands.words = [_hw(*h) for h in heads]
    bands.printed = [(h[1], h[2]) for h in heads]
    # second group's date under the second `Date`
    assert TL._under_a_repeat_of_its_heading((268, 292), "Date", bands["Date"], bands)
    # an amount under the second `Number` is not under any `Date`
    assert not TL._under_a_repeat_of_its_heading((222, 248), "Date", bands["Date"], bands)
    # a heading printed once: nothing to repeat
    one = TL.Bands({"Date": (90, 110)})
    one.words = [_hw("Date", 90, 110), _hw("Amount", 140, 170)]
    assert not TL._under_a_repeat_of_its_heading((268, 292), "Date", one["Date"], one)


def _lines(*texts):
    out = []
    for t in texts:
        x, ws = 40.0, []
        for tok in t.split():
            ws.append({"text": tok, "x0": x, "x1": x + 6 * len(tok), "top": 0, "bottom": 9})
            x += 6 * len(tok) + 8
        out.append(ws)
    return out


def _lost_page_reasons(t_rows, c_rows, cand=12):
    import source_inventory as SI
    tx = {"name": "TRANSACTIONS", "columns": [{"header": h, "key": h} for h in
                                              ("Date", "Description", "Amount", "Balance")]}
    ck = {"name": "CHECKS", "columns": [{"header": h, "key": h} for h in
                                        ("Number", "Date", "Amount")]}
    slots = {"fields": [], "tables": [tx, ck]}
    inv = {"pages": {1: {"dated_rows": cand}, 2: {"dated_rows": 4}}}
    lines = [_lines("Date Description Amount Balance"), _lines("Number Date Amount")]
    out = {"TRANSACTIONS": [{"Date": f"01/{i + 1:02d}", "Amount": "1.00", "_page": 1}
                            for i in range(t_rows)],
           "CHECKS": [{"Number": str(100 + i), "Date": "01/05", "Amount": "2.00", "_page": 2}
                      for i in range(c_rows)]}
    return [r for r in SI.coverage(inv, slots, {}, out, page_lines=lines,
                                   page_numbers=[1, 2])["reasons"] if "none of them" in r]


def test_a_page_whose_lines_went_to_another_table_is_not_a_lost_page():
    # page 1's 12 dated lines are all in TRANSACTIONS: CHECKS lost nothing there
    assert not any("CHECKS" in r for r in _lost_page_reasons(12, 4))
    # nothing from page 1 extracted at all: still a lost page
    assert any("CHECKS" in r or "TRANSACTIONS" in r for r in _lost_page_reasons(0, 4))
    # only 3 of 12 lines taken by another table: CHECKS may still have lost rows
    assert any("CHECKS" in r for r in _lost_page_reasons(3, 4))


def _loc(rows):
    """[(cells, pages)] -> (located, pages_by_row)"""
    return [(c, "", 0, "", []) for c, _p in rows], [p for _c, p in rows]


def test_a_dated_table_that_reprints_its_heading_on_the_next_page_continues():
    import slot_extractor as SE
    loc, pages = _loc([({"Date": "08/01/2026"}, {1}), ({"Date": "08/14/2026"}, {1}),
                       ({"Date": "08/15/2026"}, {2}), ({"Date": "08/29/2026"}, {2})])
    assert SE._dates_run_on(loc, pages, 1, "Date")
    # dates going back: a new table (another account's statement)
    loc, pages = _loc([({"Date": "08/01/2026"}, {1}), ({"Date": "08/14/2026"}, {1}),
                       ({"Date": "07/01/2026"}, {2}), ({"Date": "07/09/2026"}, {2})])
    assert not SE._dates_run_on(loc, pages, 1, "Date")
    # rows that are not dated (an earnings table of the same shape): a new table
    loc, pages = _loc([({"Item": "Revenue"}, {1}), ({"Item": "Costs"}, {1}),
                       ({"Item": "Revenue"}, {2}), ({"Item": "Costs"}, {2})])
    assert not SE._dates_run_on(loc, pages, 1, "Item")


def _tl(*words):
    out, x = [], 40.0
    for t in words:
        out.append({"text": t, "x0": x, "x1": x + 30, "top": 0, "bottom": 9})
        x += 50
    return out


def test_a_tables_own_heading_line_beats_another_tables_with_the_same_words():
    import text_layer as TL
    checks = _tl("Number", "Date", "Amount", "Number", "Date", "Amount")
    daily = _tl("Date", "Amount", "Date", "Amount")
    b = TL.column_bands([checks, daily], ["Date", "Amount"])
    assert [w["text"] for w in b.words] == ["Date", "Amount", "Date", "Amount"]
    # the other table, its own line
    b = TL.column_bands([checks, daily], ["Number", "Date", "Amount"])
    assert len(b.words) == 6
    # equal lines: the first one, as before
    one = _tl("Date", "Amount")
    two = [dict(w, x0=w["x0"] + 300, x1=w["x1"] + 300) for w in _tl("Date", "Amount")]
    assert TL.column_bands([one, two], ["Date", "Amount"])["Date"][0] == 40.0
