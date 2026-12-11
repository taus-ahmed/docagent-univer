"""RUN T14 (M1): the 'not drawn' rule never removes a visible printed word.

The rule decides at 100 dpi; a dark glyph thinner than a pixel there (a 4 pt
hyphen between two footer phrases) left no grey step and was removed though
it prints. A dark candidate is now confirmed at 300 dpi. Three synthetic
pages: a thin printed hyphen is kept, a stray token with no ink is still
removed, a white trailing minus is still removed (white words are not
re-checked).
"""
from __future__ import annotations

import pytest

from tests.harness import bootstrap as bs
from tests.test_t12_as_printed import make_pdf


@pytest.fixture(autouse=True)
def _boot():
    bs.bootstrap()


def _removed(pdf):
    import perception as P
    perc = P.read_document(pdf, ocr=False)
    return [r["text"] for r in perc["pages"][0]["removed"] if "not drawn" in r["reasons"]]


@pytest.mark.parametrize("size", [2.5, 3.0, 3.5])
def test_a_thin_printed_hyphen_is_kept(tmp_path, size):
    """`Union - 800.952.1972 - acuonline.org` in tiny print: both hyphens print
    (Helvetica's hyphen under 4 pt; acu's Tahoma hyphen at 4.25 pt is thinner)."""
    items = [("t", 40, 760, 12, "Statement", "B"),
             ("t", 60, 700, 9, "Opening balance", "R"), ("t", 300, 700, 9, "5,000.00", "R"),
             ("t", 200, 60, size, "Associated Credit Union", "R"),
             ("t", 200 + 12.4 * size, 60, size, "-", "R"),
             ("t", 200 + 13.6 * size, 60, size, "800.952.1972", "R"),
             ("t", 200 + 19.6 * size, 60, size, "-", "R"),
             ("t", 200 + 20.8 * size, 60, size, "acuonline.org", "R")]
    assert "-" not in _removed(make_pdf(tmp_path / "h.pdf", items))


@pytest.mark.parametrize("tok", ["0", "3", "by"])
def test_a_stray_token_with_no_ink_is_still_removed(tmp_path, tok):
    """Render mode 3 (invisible) puts the token in the text layer and no ink
    on the page - removed, as before."""
    items = [("t", 40, 760, 12, "Statement", "B"),
             ("t", 60, 700, 9, "Opening balance", "R"), ("t", 300, 700, 9, "260.00", "R"),
             ("raw", f"BT 3 Tr /FR 9 Tf 1 0 0 1 300 688 Tm ({tok}) Tj 0 Tr ET"),
             ("t", 60, 676, 9, "Deposits", "R"), ("t", 300, 676, 9, "1,600.00", "R")]
    assert tok in _removed(make_pdf(tmp_path / "s.pdf", items))


@pytest.mark.parametrize("y", [700, 650, 600])
def test_a_white_trailing_minus_is_still_removed(tmp_path, y):
    """A white '-' right after a figure (acu: `$5,000.00` with a hidden
    minus): white words are not re-checked at 300 dpi, so the figure's ink
    beside it does not keep it - a hidden minus must never flip a sign."""
    items = [("t", 40, 760, 12, "Statement", "B"),
             ("t", 60, y, 9, "Loan balance", "R"), ("t", 300, y, 9, "17,965.08", "R"),
             ("raw", f"1 1 1 rg BT /FR 9 Tf 1 0 0 1 339.6 {y} Tm (-) Tj ET 0 0 0 rg")]
    import perception as P
    page = P.read_document(make_pdf(tmp_path / "w.pdf", items), ocr=False)["pages"][0]
    texts = [w["text"] for w in page["words"]]
    assert "17,965.08" in texts and not any("-" in t for t in texts)
    # RUN T21: the page's own drawing order says it first (hidden_text)
    unseen = [w for w in page["hidden"] if w["text"] == "-"]
    assert unseen and "colour of its background" in unseen[0]["why"]


# M1 re-check: a coloured heading painted LAST is still the page's own ------

def _markup(pdf):
    import perception as P
    perc = P.read_document(pdf, ocr=False)
    return {w["text"] for w in perc["pages"][0]["words"] if w.get("markup")}


def _page(tail_font, tail_size, tail_rgb):
    """A statement with coloured section headings painted among its text and
    one more coloured line painted after everything else."""
    items = [("t", 40, 760, 14, "Balance Sheet", "B"),
             ("raw", "0.1 0.4 0.65 rg BT /FB 9 Tf 1 0 0 1 40 720 Tm (ASSETS) Tj ET 0 0 0 rg")]
    y = 706
    for k in range(6):
        items += [("t", 40, y, 9, f"Asset line {k}", "R"), ("t", 300, y, 9, f"{k + 1},000", "R")]
        y -= 14
    items += [("raw", "0.8 0.1 0.1 rg BT /FB 9 Tf 1 0 0 1 40 600 Tm (LIABILITIES) Tj ET 0 0 0 rg"),
              ("t", 40, 586, 9, "Loans", "R"), ("t", 300, 586, 9, "4,000", "R"),
              ("t", 40, 560, 9, "Common stock", "R"), ("t", 300, 560, 9, "2,000", "R")]
    r, g, b = tail_rgb
    items.append(("raw", f"{r} {g} {b} rg BT /F{tail_font} {tail_size} Tf 1 0 0 1 40 574 Tm "
                         f"(EQUITY) Tj ET 0 0 0 rg"))
    return items


@pytest.mark.parametrize("rgb", [(0.1, 0.6, 0.45), (0.1, 0.4, 0.65), (0.8, 0.1, 0.1)])
def test_a_heading_in_the_page_heading_style_painted_last_is_kept(tmp_path, rgb):
    pdf = make_pdf(tmp_path / "h.pdf", _page("B", 9, rgb))
    assert "EQUITY" not in _markup(pdf)


@pytest.mark.parametrize("font,size", [("R", 9), ("B", 12), ("R", 7)])
def test_a_note_in_its_own_style_painted_last_is_markup(tmp_path, font, size):
    pdf = make_pdf(tmp_path / "n.pdf", _page(font, size, (0.8, 0.1, 0.1)))
    assert "EQUITY" in _markup(pdf)
