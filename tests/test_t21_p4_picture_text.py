"""RUN T21 Phase 4, step 3: what a picture placed on a page of text prints is read."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import perception as P  # noqa: E402
import picture_text as T  # noqa: E402


def word(i, text, x0, top, conf=95.0, origin="ocr"):
    return {"id": i, "text": text, "x0": x0, "x1": x0 + 6 * len(text), "top": top, "bottom": top + 10,
            "baseline": top + 8, "size": 8, "conf": conf, "origin": origin, "page": 1, "bold": False,
            "italic": False, "color": None, "rotation": 0.0, "font": ""}


def stub(x=120, top=220, conf=95.0):
    """Four printed lines of a pay stub: a label and two amounts each."""
    out = []
    for k, name in enumerate(("Regular", "Overtime", "Holiday", "Bonus")):
        for j, t in enumerate((name, "pay", f"{k + 1}20.50", f"{k + 3}40.75")):
            out.append(word(f"s{k}{j}", t, x + 60 * j, top + 16 * k, conf))
    return out


def im(x0, top, x1, bottom):
    return {"x0": x0, "top": top, "x1": x1, "bottom": bottom}


def page(*images, words=()):
    return T.areas(SimpleNamespace(width=612, height=792, images=list(images)), list(words))


def entry(words, box=(100, 200, 500, 400)):
    return {"page": 1, "width": 612.0, "height": 792.0, "words": list(words), "pictures": [list(box)],
            "edges": {"h": [], "v": []}}


def test_which_pictures_are_read():
    assert page(im(100, 200, 500, 400)) == [[100, 200, 500, 400]]
    assert page(im(50, 30, 130, 60)) == []                         # a mark
    assert page(im(0, 0, 612, 792)) == []                          # the page itself
    assert page(*[im(100, 200 + 20 * k, 500, 220 + 20 * k) for k in range(10)]) == [[100, 200, 500, 400]]   # its strips
    callouts = [word(i, "text", 120 + 40 * i, 250, origin="text") for i in range(6)]
    assert page(im(100, 200, 500, 400), words=callouts) == [[100, 200, 500, 400]]
    on = [word(f"{k}{i}", "printed", 104 + 48 * i, 202 + 14 * k, origin="text") for i in range(8) for k in range(14)]
    assert page(im(100, 200, 500, 400), words=on) == []            # a ground printed on


def test_the_words_of_a_picture_join_the_page_and_the_layers_stay():
    layer = [word("w0", "How", 60, 100, origin="text"), word("w1", "to", 90, 100, origin="text")]
    seen = stub() + [word("x", "How", 60, 100), word("y", "outside", 60, 600)]
    e = entry(layer)
    assert T.read(e, "f.pdf", lambda *a: (seen, {})) == 16
    assert [w["text"] for w in e["words"][:2]] == ["How", "to"] and "pictures" not in e
    assert [w["text"] for w in e["words"][2:]] == [w["text"] for w in stub()]
    assert all(w["origin"] == "ocr" and w["picture"] for w in e["words"][2:])
    assert len({w["id"] for w in e["words"]}) == 18


@pytest.mark.parametrize("seen", [
    [word("a", "ACME", 120, 220), word("b", "BANK", 160, 220), word("c", "1886", 200, 240)],      # a logo
    stub(conf=66.0),                                                                             # too small to read
    [word(f"p{i}", "word", 120 + 30 * (i % 6), 220 + 16 * (i // 6)) for i in range(18)],         # no figure, no label
])
def test_a_logo_or_an_unreadable_illustration_is_left_out_and_listed(seen):
    e = entry([word("w0", "How", 60, 100, origin="text")])
    assert T.read(e, "f.pdf", lambda *a: (seen, {})) == 0
    assert [w["text"] for w in e["words"]] == ["How"]
    assert [r["text"] for r in e["removed"]] == [w["text"] for w in seen]
    assert all(r["reasons"] == [T.LOGO] for r in e["removed"])


def test_a_picture_that_cannot_be_read_leaves_the_page_as_it_was():
    def broken(*a):
        raise RuntimeError("no engine")
    e = entry([word("w0", "How", 60, 100, origin="text")])
    assert T.read(e, "f.pdf", broken) == 0 and len(e["words"]) == 1 and e["picture_ocr"]["error"] == "RuntimeError"


def test_the_page_gets_its_lines_again(monkeypatch):
    monkeypatch.setattr(P, "ocr_words", lambda *a: (stub(), {}))
    e = entry([word("w0", "How", 60, 100, origin="text")])
    plain = dict(entry([word("w0", "How", 60, 100, origin="text")]))
    plain.pop("pictures")
    doc = {"pages": [e, plain]}
    assert P.ocr_pages(doc, "f.pdf") == 1
    assert [ln["text"] for ln in e["lines"]][0] == "How" and "Regular pay 120.50 340.75" in [ln["text"] for ln in e["lines"]]
    assert "lines" not in plain and "needs_ocr" not in e and "ocr" not in e
