"""RUN T22 step 6: page furniture with ONE tolerance per page, stated by the
reader (`jitter`), and the same print recognised however its gaps and stops
were read. Synthetic pages, neutral text; layout never asks where a page came
from."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import perception as P  # noqa: E402
import structure_engine as S  # noqa: E402


def page(no, off, lines, jitter=True):
    """lines: [(text, top, size)], each moved by `off` (the page lying lower)."""
    return {"page": no, "width": 612.0, "height": 792.0,
            **({"jitter": P.page_jitter({"height": 792.0})} if jitter else {}),
            "lines": [{"id": f"p{no}l{i}", "page": no, "text": t, "top": y + off, "bottom": y + off + s,
                       "baseline": y + off + s, "x0": 60.0, "x1": 300.0, "size": s, "word_ids": []}
                      for i, (t, y, s) in enumerate(lines)]}


def out(pages):
    return set(S.page_furniture({"pages": pages}))


def head(stop):
    return [("NORTH FIELD CO", 40, 14.0), (stop, 62, 7.0), ("Page {n} of 4", 90, 8.0),
            ("Ann Example Ref 5501", 110, 8.0), ("item {n} row 1{n}.50", 200, 8.0)]


def doc(stops, jitter=True, offs=(0, 7, -5, 4)):
    return [page(n, off, [(t.replace("{n}", str(n)), y, s) for t, y, s in head(stop)], jitter)
            for n, (stop, off) in enumerate(zip(stops, offs), start=1)]


def test_a_header_read_with_other_gaps_and_stops_is_the_same_print():
    """The old rule stopped the run of repeated lines at the first line whose
    reading differed in a stop or a gap, so the page counter and the running
    header under it stayed in the sheet on every page."""
    got = out(doc(["EST. 1900", "EST.1900", "EST 1900", "EST. 1900"]))
    for n in (2, 3, 4):
        assert {f"p{n}l0", f"p{n}l1", f"p{n}l2", f"p{n}l3"} <= got
    assert "p1l2" in got                        # a page counter: on every page
    assert not {"p1l0", "p1l1", "p1l3"} & got   # a running header: kept once
    assert not any(k.endswith("l4") for k in got)


def test_letters_read_apart_are_the_same_word():
    got = out(doc(["E S T 1900", "EST 1900", "EST. 19 00", "EST 1900"]))
    assert {"p2l1", "p3l1", "p4l1"} <= got


def test_other_letters_are_other_print():
    got = out(doc(["ALPHA one", "BETA one", "GAMMA one", "DELTA one"]))
    assert not any(k.endswith("l1") for k in got)


def test_the_tolerance_is_the_readers_and_none_is_exact():
    """No stated jitter = a text-layer page: the strict 2 pt rule, so the same
    pages lying 7 pt apart repeat nothing."""
    assert out(doc(["EST 1900"] * 4, jitter=False)) == set()
    assert out(doc(["EST 1900"] * 4, jitter=False, offs=(0, 0, 0, 0)))


def test_the_reader_states_jitter_for_an_image_page_only():
    j = P.page_jitter({"height": 1000.0})
    assert j["pos"] == P.PLACEMENT_JITTER * 1000.0 and j["size"] == P.SIZE_JITTER
    assert S._jitter({"page": 1}) == (0.0, 0.0)
    assert S._jitter({"page": 1, "ocr": {"trust": 1.0}}) == (0.0, 0.0)   # origin alone says nothing
