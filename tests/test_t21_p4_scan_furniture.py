"""RUN T21 Phase 4: what a scan repeats on every page is furniture as on a
digital page, though it never lies at quite the same height; and a nought read
with its point one digit late is written as printed."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import structure_engine as S  # noqa: E402
import two_readers as R  # noqa: E402


def page(no, off, first="RIVER BANK", size=9.0, ocr=True, body="row"):
    lines = [(f"{first}", 60 + off, size), (f"{body} {no} 12.{no}0", 200 + off, 8.0)]
    # RUN T22 step 6: a page read from an image carries the reader's stated
    # placement freedom (`jitter`); layout reads that, never `ocr`
    import perception as P
    return {"page": no, "width": 612.0, "height": 792.0,
            **({"ocr": {"trust": 0.9}, "jitter": P.page_jitter({"height": 792.0})} if ocr else {}),
            "lines": [{"id": f"p{no}l{i}", "page": no, "text": t, "top": y, "bottom": y + s, "baseline": y + s,
                       "x0": 60.0, "x1": 200.0, "size": s, "word_ids": []} for i, (t, y, s) in enumerate(lines)]}


def out(pages):
    return set(S.page_furniture({"pages": pages}))


def test_a_header_that_drifts_over_a_scan_is_kept_once():
    assert out([page(1, 0), page(2, 6), page(3, -4, size=10.0)]) == {"p2l0", "p3l0"}


def test_a_digital_page_keeps_the_strict_rule():
    assert out([page(1, 0, ocr=False), page(2, 6, ocr=False), page(3, -4, ocr=False)]) == set()


@pytest.mark.parametrize("pages", [
    [page(1, 0), page(2, 6)],                                          # two pages prove nothing
    [page(1, 0), page(2, 40), page(3, -30)],                           # not the same place
    [page(1, 0), page(2, 3, first="River 2.50"), page(3, -2, first="Total 9.10")],     # other words
])
def test_content_of_a_scan_is_no_furniture(pages):
    assert out(pages) == set()


def test_a_picture_on_a_page_has_no_furniture_and_proves_none():
    pics = [dict(page(k, 0), page=k + 0.01, picture=[0, 0, 600, 700]) for k in (1, 2, 3)]
    assert out(pics) == set()
    assert out([page(1, 0), page(2, 3), pics[0], pics[1]]) == set()


@pytest.mark.parametrize("read, written", [
    ("00.0", "0.00"), ("$00.0", "$0.00"), ("(00.0)", "(0.00)"), ("-00.0", "-0.00"),
    ("0.0", "0.0"), ("100.0", "100.0"), ("00.05", "00.05"), ("10.0", "10.0"), ("2000.0", "2000.0")])
def test_a_nought_with_its_point_one_digit_late(read, written):
    ws = [{"id": "a", "text": read}, {"id": "b", "text": "12.50"}]
    R._noughts(ws)
    assert ws[0]["text"] == written and (ws[0].get("read_as") == read) == (read != written)


def test_the_second_reader_of_a_picture_speaks_only_of_the_picture():
    p = {"page": 1.01, "picture": [100, 200, 500, 400], "words": []}
    R._seen_by_the_other(p, [("17,500", (120, 220, 160, 230)), ("1545-0119", (520, 40, 580, 50))])
    assert [r["text"] for r in p["removed"]] == ["17,500"]
    q = {"page": 1, "words": []}
    R._seen_by_the_other(q, [("17,500", (120, 220, 160, 230)), ("1545-0119", (520, 40, 580, 50))])
    assert len(q["removed"]) == 2


def test_the_reading_process_is_given_the_file_by_its_whole_path(monkeypatch):
    import os
    import scan_worker as SW
    seen = []

    class Hold:
        def ask(self, name, args, kwargs, page):
            seen.append(args)
    monkeypatch.setattr(SW._T, "hold", Hold(), raising=False)
    SW.call("ocr_words", "docs/a.pdf", 1, 612.0, 792.0, path="docs/a.pdf", page=1)
    assert seen == [(os.path.abspath("docs/a.pdf"), 1, 612.0, 792.0)]


def test_a_spot_is_read_in_a_batch_of_its_own(monkeypatch):
    """Its reading never depends on which other figures of the page are in doubt."""
    from PIL import Image
    import ocr_rapid
    import ocr_source
    import spot_readings as SR
    batches = []
    monkeypatch.setattr(ocr_rapid, "active", lambda: True)
    monkeypatch.setattr(ocr_rapid, "read_lines", lambda pics: batches.append(len(pics)) or [("1.00", 0.9)] * len(pics))
    monkeypatch.setattr(ocr_source, "_configure", lambda: (_ for _ in ()).throw(RuntimeError("no tesseract")))
    ws = [{"id": f"w{k}", "text": "1.00", "x0": 20.0, "x1": 60.0, "top": 20.0 + 30 * k, "bottom": 32.0 + 30 * k}
          for k in range(3)]
    got = SR.read_spots(Image.new("RGB", (200, 200), "white"), ws, 1.0, 1.0)
    one = len(SR.variants(Image.new("L", (48, 16), 255)))
    assert batches == [one] * 3 and all(len(v) == one for v in got.values())


def test_not_on_a_page_that_prints_no_cents():
    ws = [{"id": "a", "text": "00.0"}, {"id": "b", "text": "12.5"}]
    R._noughts(ws)
    assert ws[0]["text"] == "00.0"
