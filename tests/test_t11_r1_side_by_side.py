"""RUN T11 R1: boxes printed side by side, on synthetic pages (not from the
corpus). Classes: a word the page does not draw is not laid out; a box with
rounded corners (one straight rule and two sides) is a box; the n-th printed
line of each box of a band is on one sheet row whatever each box's own
spacing; a page after a page laid out in boxes never borrows a table's
headings it did not place."""
from __future__ import annotations

import contextlib
import io

from tests.harness import bootstrap as bs

bs.bootstrap()

from tests.run_q_support import make_raw_pdf  # noqa: E402


def _layout_page(pages):
    import structure_engine as S
    with contextlib.redirect_stdout(io.StringIO()):
        return S.layout_document({"pages": pages})


def _page(boxes, rounded=False, title_gap=None, n=1):
    """A perception page: each box (x0, x1, title, [(amount, label)]) is drawn
    by a rule over and under it - or, `rounded`, by ONE rule under it and a
    short side stroke at each end (corners curved, not ruled). Its title is
    printed just above it. `title_gap[i]`: extra points between box i's first
    printed line and the rest."""
    import perception as P
    words, h, v, k = [], [], [], [0]

    def word(t, x0, top, size=8.0):
        k[0] += 1
        words.append({"id": f"p{n}w{k[0]}", "text": t, "x0": x0, "x1": x0 + 5.0 * len(t),
                      "top": top, "bottom": top + size, "baseline": top + size,
                      "size": size, "rotation": 0, "origin": "text"})
    for bi, (x0, x1, title, rows) in enumerate(boxes):
        word(title, x0 + 10, 100)
        top = 115.0
        if not rounded:
            h.append([x0, x1, top])
        gap = (title_gap or {}).get(bi, 0.0)
        y = 125.0
        for i, (amt, lab) in enumerate(rows):
            word(amt, x0 + 8, y)
            word(lab, x0 + 70, y)
            y += 14 + (gap if i == 0 else 0)
        bot = y + 6
        if rounded:
            h.append([x0 + 5, x1 - 5, bot])
            v.append([top + 3, bot - 7, x0])
            v.append([top + 3, bot - 7, x1])
        else:
            h.append([x0, x1, bot])
    page = {"page": n, "width": 812.0, "height": 612.0, "words": words,
            "edges": {"h": h, "v": v}, "rules": [], "boxes": [], "removed": []}
    page["lines"] = P._lines_for(words, n)
    for ln in page["lines"]:
        ln["size"] = 8.0
    return page


def _at(cells):
    out = {}
    for c in cells:
        out.setdefault(str(c.get("value") or c.get("text")), []).append((c["row"], c["col"]))
    return out


def test_rounded_boxes_with_one_rule_are_boxes_side_by_side():
    import structure_engine as S
    page = _page([(20, 190, "Box2", [("Federal", "Withheld"), ("10.00", "Total")]),
                  (220, 390, "Box4", [("Social", "Withheld"), ("20.00", "Total")]),
                  (420, 590, "Box6", [("Medicare", "Withheld"), ("30.00", "Total")])],
                 rounded=True)
    # two printed lines in a box (its caption and one row) are enough for a
    # titled box
    bands = S._panel_bands(page)
    assert len(bands) == 1 and len(bands[0]) == 3
    at = _at(_layout_page([page])["pages"][0])
    assert at["Box2"][0][0] == at["Box4"][0][0] == at["Box6"][0][0]
    assert at["Box2"][0][1] < at["Box4"][0][1] < at["Box6"][0][1]
    # (amounts are typed as numbers)
    assert at["10.0"][0][0] == at["20.0"][0][0] == at["30.0"][0][0]


def test_rounded_rule_without_side_strokes_is_not_a_box():
    import structure_engine as S
    page = _page([(20, 190, "Box2", [("10.00", "Federal")]),
                  (220, 390, "Box4", [("20.00", "Social")])], rounded=True)
    page["edges"]["v"] = []
    assert S._panel_bands(page) == []


def test_the_nth_line_of_each_box_is_on_one_row_whatever_the_box_spacing():
    rows = [("100.00", "Salary"), ("20.00", "Bonus"), ("5.00", "Tips")]
    # box 3 prints a wide gap under its first line; its layout would put a
    # blank row there and push its later lines one row down
    page = _page([(20, 190, "Box1", rows), (220, 390, "Box3", rows), (420, 590, "Box5", rows)],
                 title_gap={1: 16.0})
    at = _at(_layout_page([page])["pages"][0])
    for lab in ("Salary", "Bonus", "Tips"):
        assert len({r for r, _c in at[lab]}) == 1, (lab, at[lab])


def test_a_page_after_boxes_never_borrows_headings_it_did_not_place():
    """Page 1 is laid out in boxes; its whole-page plan read the boxes as a
    table. Page 2 starts with rows and no heading: it must not print page 1's
    box titles as a heading row (cells with no word of their own)."""
    rows = [("100.00", "Salary"), ("20.00", "Bonus"), ("5.00", "Tips")]
    p1 = _page([(20, 190, "Box1", rows), (220, 390, "Box3", rows)], n=1)
    p2 = _page([(20, 190, "Box7", rows)], n=2)
    p2["edges"] = {"h": [], "v": []}           # page 2: plain rows, no box
    lay = _layout_page([p1, p2])
    for cells in lay["pages"][1:]:
        assert not [c for c in cells if not c.get("word_ids") and str(c.get("text") or "").strip()
                    and c.get("kind") == "header"], cells


# -- words the page does not draw ------------------------------------------------

def _raw_page(tmp_path, name, ops):
    return make_raw_pdf(tmp_path / name, [ops])


def _kept_and_gone(path):
    import perception as P
    with contextlib.redirect_stdout(io.StringIO()):
        d = P.read_document(path)
    pg = d["pages"][0]
    return ({w["text"] for w in pg["words"]},
            {r["text"] for r in pg["removed"] if "not drawn" in r["reasons"]})


def test_a_stray_invisible_token_is_not_laid_out(tmp_path):
    path = _raw_page(tmp_path, "inv.pdf", [
        "BT /F1 10 Tf 72 700 Td (Printed) Tj ET",
        "BT 3 Tr /F1 10 Tf 72 680 Td (0) Tj ET"])
    kept, gone = _kept_and_gone(path)
    assert "Printed" in kept and "0" not in kept and gone == {"0"}


def test_white_text_is_not_laid_out(tmp_path):
    path = _raw_page(tmp_path, "white.pdf", [
        "BT /F1 10 Tf 72 700 Td (Shown) Tj ET",
        "BT 1 1 1 rg /F1 10 Tf 72 660 Td (Invisible words) Tj ET"])
    import perception as P
    page = P.read_document(path)["pages"][0]
    kept = {w["text"] for w in page["words"]}
    assert "Shown" in kept and not kept & {"Invisible", "words"}
    # RUN T21: the page's own drawing order says it first (hidden_text)
    assert {w["text"] for w in page["hidden"]} == {"Invisible", "words"}


def test_ordinary_words_are_never_judged_by_ink(tmp_path):
    """A whole word in ink is not judged (positions of a scaled figure's text
    can miss the drawn glyphs): kept even when invisible - a known limit."""
    path = _raw_page(tmp_path, "cov.pdf", [
        "BT /F1 10 Tf 72 700 Td (Shown) Tj ET",
        "BT 3 Tr /F1 10 Tf 72 660 Td (Hidden) Tj ET"])
    kept, gone = _kept_and_gone(path)
    assert {"Shown", "Hidden"} <= kept and not gone


def test_white_text_on_a_dark_bar_and_light_grey_text_are_drawn(tmp_path):
    path = _raw_page(tmp_path, "bar.pdf", [
        "0 0 0 rg 60 690 200 20 re f",
        "BT 1 1 1 rg /F1 10 Tf 72 696 Td (Heading) Tj ET",
        "BT 0.75 0.75 0.75 rg /F1 10 Tf 72 640 Td (Faint) Tj ET",
        "BT 0 0 0 rg /F1 6 Tf 72 600 Td (0) Tj ET"])
    kept, gone = _kept_and_gone(path)
    assert {"Heading", "Faint", "0"} <= kept and not gone


def test_a_page_shown_through_a_smaller_crop_box_keeps_its_printed_words(tmp_path):
    """The page image is of the CROP box: a word's box must be mapped there,
    not scaled from the full page box (a W-2 half page lost 139 printed
    words that way before the mapping was fixed)."""
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import RectangleObject
    src = _raw_page(tmp_path, "full.pdf", [
        "BT /F1 10 Tf 72 700 Td (Top) Tj ET",
        "BT /F1 10 Tf 300 600 Td (Shown) Tj ET",
        "BT 3 Tr /F1 10 Tf 72 650 Td (0) Tj ET"])
    r = PdfReader(str(src))
    w = PdfWriter()
    page = r.pages[0]
    page.cropbox = RectangleObject([0, 396, 612, 792])      # the top half only
    w.add_page(page)
    out = tmp_path / "half.pdf"
    with open(out, "wb") as fh:
        w.write(fh)
    kept, gone = _kept_and_gone(out)
    assert {"Top", "Shown"} <= kept and gone == {"0"}, (kept, gone)


def test_touching_titled_cells_are_one_grid_not_boxes_side_by_side():
    import structure_engine as S
    rows = [("Opening", "balance"), ("100.00", "Total")]
    page = _page([(20, 190, "Box1", rows), (190, 360, "Box3", rows)], rounded=False)
    assert S._panel_bands(page) == []
