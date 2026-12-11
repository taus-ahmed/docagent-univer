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


def test_the_words_of_a_picture_are_a_page_of_their_own_and_the_layers_stay():
    layer = [word("w0", "How", 60, 100, origin="text"), word("w1", "to", 90, 100, origin="text")]
    seen = stub() + [word("x", "How", 60, 100), word("y", "outside", 60, 600)]
    e = entry(layer)
    lines = {"h": [[100, 480, 300.0], [100, 480, 700.0]], "v": [[200, 390, 180.0], [600, 700, 180.0]]}
    [q] = T.read(e, "f.pdf", lambda *a: (seen, {"reader": "x", "_edges": lines}))
    assert [w["text"] for w in e["words"]] == ["How", "to"] and "pictures" not in e
    assert [w["text"] for w in q["words"]] == [w["text"] for w in stub()]
    assert q["page"] == 1.01 and int(q["page"]) == 1 and T.is_one(q) and not T.is_one(e)
    assert all(w["origin"] == "ocr" and w["page"] == 1.01 for w in q["words"])
    assert len({w["id"] for w in q["words"] + e["words"]}) == 18
    assert q["edges"] == {"h": [[100, 480, 300.0]], "v": [[200, 390, 180.0]]}        # the picture's own lines
    assert q["ocr"]["words"] == 16 and q["ocr"]["trust"] == 0.95


def test_a_last_line_on_the_pictures_border_is_the_pictures():
    """OCR's box of a picture's last line runs a point or two past the
    picture's edge (its centre outside): the line is the picture's. A line
    further out, or a word of the page's own layer there, is not."""
    on_edge = [word("t0", "TOTAL:", 120, 397), word("t1", "618.44", 300, 397)]
    beyond = [word("b0", "1,234.00", 300, 412)]
    layer = [word("w0", "caption", 400, 397, origin="text")]
    seen = stub() + on_edge + beyond + [word("c", "caption", 400, 397)]
    [q] = T.read(entry(layer), "f.pdf", lambda *a: (seen, {}))
    got = [w["text"] for w in q["words"]]
    assert got[-2:] == ["TOTAL:", "618.44"] and "1,234.00" not in got and "caption" not in got
    assert T._edge_in(word("x", "ab", 200, 300), [100, 200, 500, 400])
    assert not T._edge_in(word("x", "ab", 200, 406), [100, 200, 500, 400])     # centre 6 pt out, half height 5


def test_how_such_a_page_is_named():
    assert T.said("page 4.01: read by OCR") == "page 4 (picture 1): read by OCR"
    assert T.said("left out (page 12.1)") == "left out (page 12 (picture 10))"
    assert T.said("Page 3 of 4.50") == "Page 3 of 4.50"
    import fidelity_invariants as FI
    assert FI.page_named("page 4 (picture 1) not read", 4.01)
    assert not FI.page_named("page 1 not read", 4.01) and not FI.page_named("page 4 (picture 1)", "2.4.02")
    assert FI.page_named("page 4 not read", 4) and FI.page_named("page 4 not read", "1.4")


@pytest.mark.parametrize("seen", [
    [word("a", "ACME", 120, 220), word("b", "BANK", 160, 220), word("c", "1886", 200, 240)],      # a logo
    stub(conf=66.0),                                                                             # too small to read
    [word(f"p{i}", "word", 120 + 30 * (i % 6), 220 + 16 * (i // 6)) for i in range(18)],         # no figure, no label
])
def test_a_logo_or_an_unreadable_illustration_is_left_out_and_listed(seen):
    e = entry([word("w0", "How", 60, 100, origin="text")])
    assert T.read(e, "f.pdf", lambda *a: (seen, {})) == []
    assert [w["text"] for w in e["words"]] == ["How"]
    assert [r["text"] for r in e["removed"]] == [w["text"] for w in seen]
    assert all(r["reasons"] == [T.LOGO] for r in e["removed"])


def test_a_picture_that_cannot_be_read_leaves_the_page_as_it_was():
    def broken(*a):
        raise RuntimeError("no engine")
    e = entry([word("w0", "How", 60, 100, origin="text")])
    assert T.read(e, "f.pdf", broken) == [] and len(e["words"]) == 1 and e["picture_ocr"]["error"] == "RuntimeError"


def test_the_picture_stands_after_its_page_with_lines_of_its_own(monkeypatch):
    monkeypatch.setattr(P, "ocr_words", lambda *a: (stub(), {}))
    e = entry([word("w0", "How", 60, 100, origin="text")])
    plain = dict(entry([word("w0", "How", 60, 100, origin="text")]))
    plain.pop("pictures")
    plain["page"] = 2
    doc = {"pages": [e, plain]}
    assert P.ocr_pages(doc, "f.pdf") == 1
    assert [p["page"] for p in doc["pages"]] == [1, 1.01, 2]
    assert [ln["text"] for ln in doc["pages"][1]["lines"]][0] == "Regular pay 120.50 340.75"
    assert "lines" not in plain and "lines" not in e and "ocr" not in e and "needs_ocr" not in e
    assert P.ocr_pages(doc, "f.pdf") == 0 and len(doc["pages"]) == 3                 # once


def laid(*pages):
    import as_printed as AP
    import structure_engine as S
    for p in pages:
        p.setdefault("removed", [])
        p["side_split"] = None
        p["lines"] = P._lines_for(p["words"], p["page"], None)
    perc = {"version": P.PERCEPTION_VERSION, "pages": list(pages)}
    import copy
    org = S.layout_document(copy.deepcopy(perc))["pages"]
    return org, AP.build(copy.deepcopy(perc))["sheets"][0]


def test_a_picture_changes_nothing_of_the_page_it_stands_on():
    """The layer's own cells keep the rows and columns they have without it."""
    def own():
        out = []
        for k, (a, b) in enumerate((("Item", "Amount"), ("Paper", "12.50"), ("Ink", "30.00"), ("Total", "42.50"))):
            out += [word(f"a{k}", a, 60, 100 + 16 * k, origin="text"), word(f"b{k}", b, 300, 100 + 16 * k, origin="text")]
        return {"page": 1, "width": 612.0, "height": 792.0, "words": out, "edges": {"h": [], "v": []}, "boxes": []}
    [pic] = T.read(entry([], (100, 200, 500, 400)), "f.pdf", lambda *a: (stub(), {}))
    (alone, sheet), (both, sheet2) = laid(own()), laid(own(), pic)
    say = lambda cs: [(c["row"], c["text"]) for c in cs if str(c["word_ids"][0])[0] in "ab"]   # noqa: E731
    assert [c.get("value") for c in both[0]] == [c.get("value") for c in alone[0]]
    every = [c for b in sheet2["blocks"] for c in b["cells"]]
    assert say(every) == say([c for b in sheet["blocks"] for c in b["cells"]])
    got = {str(c["text"]) for c in every}
    assert {"120.50", "340.75", "420.50", "640.75"} <= got
    assert len(both) == 2 and len(both[1]) >= 12
