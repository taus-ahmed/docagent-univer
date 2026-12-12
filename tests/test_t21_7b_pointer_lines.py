"""RUN T21 phase 7B: a line drawn ACROSS printed text-layer words (a callout's
pointer from a marker to the part of a form it names) is no border between two
cells (As Printed, `as_printed._drawn_across`).

Seen on a tax form's explanation page: thin pointer strokes from lettered
markers run down over the form's labels; `_rule_between` cut one label into
two cells (`Issuer | Name:`, a word the stroke covers `Appli | able`) and the
pieces took sheet columns of their own. PROPERTY: the one stroke between two
words either overlaps a word's box, or comes within 0.5 pt of one while the
two words stand no further apart than one ordinary word space (0.35 em). A
cell's border leaves room on both sides. GUARDS: a border with room on both
sides still cuts; two strokes in one gap (a double rule) still cut; scan words
keep `_rules_clear_of_words`; the switch off restores the cut."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import as_printed as AP  # noqa: E402
import perception as P  # noqa: E402

GUT = 7.7


def setup_module(_m):
    # the switch ships OFF until a full DEV build measures it (run 75)
    AP.RULE_ACROSS_TEXT = True


def teardown_module(_m):
    AP.RULE_ACROSS_TEXT = False


def word(i, text, x0, x1, top=342.8, size=4.56, origin="pdf"):
    return {"id": i, "text": text, "x0": x0, "x1": x1, "top": top,
            "bottom": top + size, "baseline": top + size, "size": size,
            "conf": None, "origin": origin, "page": 1, "bold": False,
            "italic": False, "color": None, "rotation": 0.0, "font": ""}


def page(ws, v):
    p = {"page": 1, "width": 612.0, "height": 792.0, "words": ws,
         "edges": {"h": [], "v": v}, "boxes": [], "removed": [], "side_split": None}
    p["lines"] = P._lines_for(p["words"], 1, None)
    return p


def cut(p):
    ln = p["lines"][0]
    return [" ".join(w["text"] for w in s) for s, _b in AP._segments(p, ln, [], GUT)]


# the real geometry: a stroke 73.4-73.9 (two edges) through the word space
LABEL = [("Issuer", 62.64, 72.64), ("Name:", 74.16, 85.40), ("FULL", 86.76, 96.16)]
STROKE = [[341.9, 349.3, 73.4], [341.9, 349.3, 73.9]]


def label_words(origin="pdf"):
    return [word(f"w{k}", t, a, b, origin=origin) for k, (t, a, b) in enumerate(LABEL)]


def test_a_pointer_through_a_word_space_cuts_no_label():
    assert cut(page(label_words(), STROKE)) == ["Issuer Name: FULL"]


def test_a_pointer_over_a_word_cuts_no_label():
    ws = [word("a", "Appli", 64.20, 73.73, 350.1, 5.52), word("b", "able", 75.84, 83.64, 350.1, 5.52)]
    v = [[349.3, 355.7, 73.4], [349.3, 355.7, 73.9]]
    assert cut(page(ws, v)) == ["Appli able"]


def test_switch_off_restores_the_cut():
    AP.RULE_ACROSS_TEXT = False
    try:
        assert cut(page(label_words(), STROKE)) == ["Issuer", "Name: FULL"]
    finally:
        AP.RULE_ACROSS_TEXT = True                   # back to this module's setting


def test_a_border_with_room_on_both_sides_still_cuts():
    ws = [word("a", "Wages", 60.0, 80.0, size=8.0), word("b", "Tips", 83.0, 95.0, size=8.0)]
    assert cut(page(ws, [[330.0, 360.0, 81.5]])) == ["Wages", "Tips"]


def test_a_border_touching_a_word_in_a_wide_gap_still_cuts():
    # text set hard against its border, but the next cell's word far off
    ws = [word("a", "Wages", 60.0, 80.0, size=8.0), word("b", "Tips", 85.0, 97.0, size=8.0)]
    assert cut(page(ws, [[330.0, 360.0, 80.3]])) == ["Wages", "Tips"]


def test_text_overflowing_its_border_beside_a_far_cell_still_cuts():
    ws = [word("a", "Wages", 60.0, 80.0, size=8.0), word("b", "Tips", 86.0, 98.0, size=8.0)]
    assert cut(page(ws, [[330.0, 360.0, 79.7]])) == ["Wages", "Tips"]


def test_two_strokes_in_one_gap_still_cut():
    v = [[341.9, 349.3, 73.0], [341.9, 349.3, 74.1]]       # 1.1 pt apart: two rules
    assert cut(page(label_words(), v)) == ["Issuer", "Name: FULL"]


def test_scan_words_are_left_to_the_scan_rule():
    # one scanned line only: `_rules_clear_of_words` keeps the line, and the
    # text-layer property does not speak for scan words
    assert cut(page(label_words("ocr"), STROKE)) == ["Issuer", "Name: FULL"]
