"""RUN T21 Phase 4: a line the scan's line finder reports THROUGH the text of
two scanned lines or more is no rule that cuts cells (As Printed,
`as_printed._rules_clear_of_words`).

Light text set on a dark panel (a callout): the finder reads the dark ground
between the letters as thin vertical lines; `_rule_between` then cut one
sentence into a cell per word (`Summary | of | account`). A printed rule never
runs through printed text. GUARDS: a line passing through ONE scanned word
(the reader ran a word over a rule) stays a rule; a text-layer page keeps
every rule it draws."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import as_printed as AP  # noqa: E402
import perception as P  # noqa: E402

GUT = 7.7


def word(i, text, x0, top, origin="ocr", h=4.2):
    k = 0.6 * h / (0.7 if origin == "ocr" else 1.0)
    return {"id": i, "text": text, "x0": x0, "x1": x0 + k * len(text),
            "top": top, "bottom": top + h, "baseline": top + h, "size": h,
            "conf": 95.0 if origin == "ocr" else None, "origin": origin,
            "page": 1, "bold": False, "italic": False, "color": None, "rotation": 0.0, "font": ""}


def sentence(words_per_line, origin="ocr", x=316.0, top=310.0, pitch=10.5):
    """Lines of words one ordinary space apart; returns the words."""
    out, n = [], 0
    for k, line in enumerate(words_per_line):
        cx = x
        for t in line:
            w = word(f"w{n}", t, cx, top + k * pitch, origin)
            n += 1
            out.append(w)
            cx = w["x1"] + 2.6
    return out


def page(ws, v):
    p = {"page": 1, "width": 612.0, "height": 792.0, "words": ws,
         "edges": {"h": [], "v": v}, "boxes": [], "removed": [], "side_split": None}
    p["lines"] = P._lines_for(p["words"], 1, None)
    return p


LINES = (("This", "section", "reflects", "the"), ("Summary", "of", "account"),
         ("activity", "received", "and"), ("processed", "during", "the"))


def cut(p, text):
    ln = next(ln for ln in p["lines"] if text in ln["text"])
    return [" ".join(w["text"] for w in s) for s, _b in AP._segments(p, ln, [], GUT)]


def gaps_x(ws, first, second):
    a = next(w for w in ws if w["text"] == first)
    b = next(w for w in ws if w["text"] == second)
    return (a["x1"] + b["x0"]) / 2


def test_ground_between_light_letters_cuts_no_sentence():
    ws = sentence(LINES)
    x = gaps_x(ws, "Summary", "of")
    # the line runs from the panel's top down through every text line
    p = page(ws, [[300.0, 350.0, x]])
    assert cut(p, "Summary") == ["Summary of account"]


def test_without_the_rule_the_finder_line_cut_it():
    ws = sentence(LINES)
    x = gaps_x(ws, "Summary", "of")
    p = page(ws, [[300.0, 350.0, x]])
    p["_cut_rules"] = [(300.0, 350.0, x)]          # the rule off: every line kept
    assert cut(p, "Summary") == ["Summary", "of account"]


def test_a_rule_through_one_scanned_word_stays():
    ws = sentence(LINES)
    x = gaps_x(ws, "Summary", "of")
    a = next(w for w in ws if w["text"] == "Summary")
    p = page(ws, [[a["top"] - 1, a["bottom"] + 1, x]])   # crosses this line only
    assert cut(p, "Summary") == ["Summary", "of account"]


def test_a_text_layer_page_keeps_its_rules():
    ws = sentence(LINES, origin="pdf")
    x = gaps_x(ws, "Summary", "of")
    p = page(ws, [[300.0, 350.0, x]])
    assert cut(p, "Summary") == ["Summary", "of account"]


def test_a_box_drawn_by_a_line_through_text_is_no_cell():
    ws = sentence(LINES)
    x = gaps_x(ws, "Summary", "of")
    p = page(ws, [[300.0, 350.0, x]])
    left = {"x0": 300.0, "x1": x, "top": 300.0, "bottom": 350.0, "fill": None, "source": "ruled"}
    filled = {"x0": 300.0, "x1": x, "top": 300.0, "bottom": 350.0, "fill": "#1f4e79", "source": "fill"}
    assert AP._boxes_clear_of_words(p, [left, filled]) == [filled]
    p2 = page(ws, [])                                # no refused line: every box kept
    assert AP._boxes_clear_of_words(p2, [left]) == [left]


def test_a_rule_in_a_wide_gap_between_columns_stays():
    ws = []
    for k in range(4):
        ws.append(word(f"a{k}", "Fees", 100.0, 310.0 + 10.5 * k))
        ws.append(word(f"b{k}", "12.50", 160.0, 310.0 + 10.5 * k))
    p = page(ws, [[300.0, 360.0, 140.0]])
    ln = p["lines"][0]
    assert [" ".join(w["text"] for w in s) for s, _b in AP._segments(p, ln, [], 100.0)] \
        == ["Fees", "12.50"]
