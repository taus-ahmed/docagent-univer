"""RUN T21 7B (run 79): the head and foot line rules (run 77 centred, run 78
flush right) join pieces that held columns; the column fold (T20 P1) ran
BEFORE them and could not see that two columns now share no row. When a line
rule changed the layout, the fold runs once more; when none did, nothing
changes (so no other document can move). Same synthetic draft geometry as
tests/test_t21_7b_flush_right.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import as_printed as AP  # noqa: E402
from test_t21_7b_flush_right import _doc, _run  # noqa: E402


def _lines(out, src, g, pages, excl, perc, refold=True, flush=True, stack=False):
    # run 80: stack=False is the JOIN variant these tests were written for
    was = AP.REFOLD_AFTER_LINES, AP.FLUSH_RIGHT_RUNS, AP.STACK_FACTS
    AP.REFOLD_AFTER_LINES, AP.FLUSH_RIGHT_RUNS, AP.STACK_FACTS = refold, flush, stack
    try:
        AP._head_foot_lines(out, src, g, pages, excl, perc)
    finally:
        AP.REFOLD_AFTER_LINES, AP.FLUSH_RIGHT_RUNS, AP.STACK_FACTS = was
    return out


def _texts(out):
    return sorted(c["text"] for c in out)


def test_a_column_the_line_rules_free_is_folded():
    out, src, g, pages, excl, perc = _doc()
    _lines(out, src, g, pages, excl, perc)
    o2, s2, g2, p2, e2, pc2 = _doc()
    _run(o2, s2, g2, p2, e2, pc2)                        # the line rule alone
    assert len(g[0]) - 1 < len(g2[0]) - 1                 # one column fewer than without the refold
    usd = [c for c in out if c["text"] == "USD"][0]
    ddno = [c for c in out if c["text"] == "DD No:"][0]
    assert usd["col"] == ddno["col"]                      # the two labels of the right block, one column
    amt = [c for c in out if c["text"] == "$18,740.00"][0]
    assert amt["row"] == usd["row"] and amt["col"] > usd["col"]
    assert _texts(out) == _texts(o2)                      # no-loss: same texts, moved sideways only
    assert sorted((c["text"], c["row"]) for c in out) == sorted((c["text"], c["row"]) for c in o2)


def test_no_line_rule_fired_no_refold():
    # no printed mark: the line rule changes nothing, so the fold is not re-run
    # even though the grid has columns it could fold
    out, src, g, pages, excl, perc = _doc(marks=False)
    before = [dict(c) for c in out]
    _lines(out, src, g, pages, excl, perc)
    assert out == before and len(g[0]) - 1 == 9


def test_switch_off_is_the_line_rule_alone():
    out, src, g, pages, excl, perc = _doc()
    _lines(out, src, g, pages, excl, perc, refold=False)
    o2, s2, g2, p2, e2, pc2 = _doc()
    _run(o2, s2, g2, p2, e2, pc2)
    assert out == o2 and g == g2


def test_stacked_facts_then_refold_frees_more_and_keeps_every_cell():
    # RUN T21 7B (run 80): the stacked variant, then the fold once more
    out, src, g, pages, excl, perc = _doc()
    n = len(out)
    _lines(out, src, g, pages, excl, perc, stack=True)
    assert len(out) == n and len(excl) == 4                 # nothing joined, marks still listed
    assert not any(" | " in c["text"] for c in out)
    assert len(g[0]) - 1 <= 8
    cells = {(c["row"], c["col"]) for c in out}
    assert len(cells) == n                                  # no two cells in one place
