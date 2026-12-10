"""RUN T21 P1 (item 2): two panels beside a white gap, Organized. Invented page."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "engine"))
import structure_engine as S  # noqa: E402

N = 18


def _page(pitch_left, pitch_right, rules=(), shift=0.0):
    words = []

    def put(x, y, text):
        for t in text.split():
            words.append(dict(id=f"w{len(words)}", text=t, x0=x, x1=x + 5.0 * len(t), top=y, bottom=y + 9,
                              size=9))
            x += 5.0 * len(t) + 2.5
    for k in range(N):
        put(40, 100 + pitch_left * k, f"garden item {k}")
        put(330, 100 + shift + pitch_right * k, f"harbour item number {k}")
    return dict(page=1, width=612, height=792, words=words, lines=[], boxes=[],
                edges=dict(h=[list(r) for r in rules], v=[]))


def test_sides_set_at_different_pitches_are_two_panels():
    got = S._gap_bands(_page(12, 15))
    assert len(got) == 1 and [round(p["x0"]) for p in got[0]] == [40, 330]
    assert sum(len(p["word_ids"]) for p in got[0]) == 7 * N    # no word in both, none lost


def test_rows_printed_level_are_a_table_even_when_the_page_is_tilted():
    assert S._gap_bands(_page(12, 12)) == []
    assert S._gap_bands(_page(12, 12, shift=4.0)) == []


def test_a_rule_drawn_across_the_gap_keeps_the_block_whole():
    rules = [(40, 560, 100 + 12 * k) for k in range(0, 23, 2)]
    assert S._gap_bands(_page(12, 15, rules=rules)) == []


def test_a_page_footer_is_never_a_panels():
    page = _page(12, 15)
    foot = [dict(id="f", text="Northern", x0=330, x1=370, top=380, bottom=389, size=9)]
    page["words"] += foot
    page["lines"] = [dict(id="lf", word_ids=["f"])]
    got = S._gap_bands(page, {"lf"})
    assert got and not any("f" in p["word_ids"] for p in got[0])


def test_lines_printed_level_share_a_row_and_the_others_leave_no_gap():
    by = {}

    def cells(tag, ys):
        out = []
        for r, y in enumerate(ys):
            by[f"{tag}{r}"] = dict(top=y - 9.0, bottom=float(y))
            out.append(dict(row=2 * r, word_ids=[f"{tag}{r}"]))      # own blank rows
        return out
    a, b = cells("a", [10, 22, 34, 60]), cells("b", [10, 28, 60, 72])
    got = S._level_rows([a, b], by)
    assert [got[id(a)][c["row"]] for c in a] == [0, 1, 2, 3]
    assert [got[id(b)][c["row"]] for c in b] == [0, 1, 3, 4]


def test_figures_named_by_text_across_the_gap_are_not_a_panel_of_their_own():
    page = _page(12, 15)
    y = next(w["bottom"] for w in page["words"] if w["id"] == "w0")
    page["words"] = [w for w in page["words"] if not (w["x0"] >= 330 and abs(w["bottom"] - y) < 1)]
    page["words"].append(dict(id="fig", text="1,250.00", x0=330, x1=370, top=y - 9, bottom=y, size=9))
    assert S._gap_bands(page) == []
