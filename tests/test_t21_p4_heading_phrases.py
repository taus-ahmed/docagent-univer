"""RUN T21 Phase 4: a heading phrase (words of one heading line closer than
the page's gutter) is not cut in two to sit beside another phrase of the
same line in one column. Over right-aligned figures the first word of a
phrase can stand left of the column edge (`TOTAL` | `FED TAXABLE GROSS`:
`FED` went into TOTAL's column). A phrase alone in each column it touches
(two headings printed run together) stays split, as before."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import structure_geometry as G  # noqa: E402


def w(text, x0, x1, top=100):
    return {"text": text, "x0": x0, "x1": x1, "top": top, "bottom": top + 7}


def col(x0, x1):
    return {"x0": x0, "x1": x1, "align": "right", "numeric": True}


COLS = [col(64, 137), col(137, 252), col(252, 362), col(362, 482)]
UPPER = [w("TOTAL", 164, 187), w("FED", 240, 253), w("TAXABLE", 256, 290),
         w("GROSS", 293, 318), w("TOTAL", 380, 405)]
LOWER = [w("GROSS", 191, 216, 101), w("TAXES", 407, 432, 101)]
GUT = 12.0


def labels(cols, lines, gut):
    out = G.header_labels(lines[:1], cols, gut)
    for ln in lines[1:]:
        sub = G.header_labels([ln], cols, gut)
        out = [a if not b else f"{a} {b}".strip() for a, b in zip(out, sub)]
    return out


def test_phrase_left_of_a_right_aligned_edge_stays_whole():
    assert labels(COLS, [UPPER, LOWER], GUT) == ["", "TOTAL GROSS", "FED TAXABLE GROSS", "TOTAL TAXES"]


def test_without_the_gutter_the_old_per_word_reading():
    # the rule is opt-in: callers that pass no gutter read word by word
    assert labels(COLS, [UPPER, LOWER], None)[1:3] == ["TOTAL FED GROSS", "TAXABLE GROSS"]


def test_two_headings_run_together_alone_in_their_columns_stay_split():
    cols = [col(0, 100), col(100, 200)]
    run = [w("Earnings", 60, 98), w("Description", 102, 150)]   # gap 4 < gutter
    assert G.header_labels([run], cols, GUT) == ["Earnings", "Description"]


def test_a_phrase_is_never_moved_across_a_column():
    # the piece sits two columns from the phrase's main part: not moved
    cols = [col(0, 50), col(50, 60), col(60, 200)]
    line = [w("A", 10, 20), w("Net", 40, 48), w("pay", 62, 120), w("total", 122, 190)]
    got = G.header_labels([line], cols, 15.0)
    assert got == ["A Net", "", "pay total"]


def test_every_word_is_kept():
    got = labels(COLS, [UPPER, LOWER], GUT)
    assert sorted(" ".join(got).split()) == sorted(x["text"] for x in UPPER + LOWER)
