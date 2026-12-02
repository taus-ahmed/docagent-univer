"""RUN T14 P1: coloured headings are the page's own text; headings are not
paragraphs; a large-type paragraph's last line goes with it.

1. markup (perception._mark_markup): coloured text is an annotation drawn
   OVER the page only when every coloured glyph is painted after the page's
   own text - or, on an OCR layer over a scan (where paint order says
   nothing), by colour alone as before. A navy heading painted among the
   body text is kept (boa `Welcome to your new, enhanced banking statement`,
   BS `CURRENT ASSETS`).
2. a heading is not paragraph text (structure_engine._prose_out): one short
   line printed larger than the page's usual text, starting with a capital,
   not a sentence, no large line directly over or under it.
3. the line above a run-on tail may be two rows up when nothing is printed
   between (large type leaves a blank row between its lines).

Three synthetic pages per rule (not from the corpus).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

from tests import t7_pdf  # noqa: E402

NAVY = (0.0, 0.12, 0.74)
RED = (0.99, 0.0, 0.0)
BODY = [(72, 700 - 16 * i, t) for i, t in enumerate([
    "Your statement has been redesigned to help you find what you need",
    "more easily. Please refer to the descriptions inside for details.",
    "Now that your statement has been enhanced, we also want to remind",
    "you that you have many other ways to access your information.",
    "Call us at any time with questions about your account today.",
    "We are glad to serve you and thank you for being a client."])]


def _items(head_first=True, note_last=False):
    body = [{"x": x, "y": y, "text": t, "size": 11} for x, y, t in BODY]
    head = {"x": 72, "y": 730, "text": "Welcome to your new statement", "size": 18, "rgb": NAVY}
    mid = {"x": 72, "y": 600, "text": "Easy access anytime", "size": 18, "rgb": NAVY}
    note = {"x": 300, "y": 760, "text": "1. Check this name", "size": 14, "rgb": RED}
    items = ([head] if head_first else []) + body[:3] + [mid] + body[3:]
    if note_last:
        items = body + [note]
    return items


def _words(tmp_path, name, items, overlay=False, monkeypatch=None):
    import perception as P
    if overlay:
        real = P.quality
        monkeypatch.setattr(P, "quality", lambda pg, ws: dict(real(pg, ws), overlay=True))
    pdf = t7_pdf.make(tmp_path / f"{name}.pdf", [dict(items=items)])
    return P.read_document(pdf)["pages"][0]["words"]


# ── 1. markup by paint order ────────────────────────────────────────────────

def test_headings_painted_among_the_text_are_not_markup(tmp_path):
    ws = _words(tmp_path, "heads", _items())
    heads = [w for w in ws if w["text"] in ("Welcome", "Easy")]
    assert heads and not any(w.get("markup") for w in ws)
    assert not any("markup_ink" in w for w in ws)


def test_note_painted_after_the_page_is_markup(tmp_path):
    ws = _words(tmp_path, "note", _items(note_last=True))
    note = [w for w in ws if w["text"] in ("1.", "Check", "this", "name")]
    assert len(note) == 4 and all(w.get("markup") for w in note)
    assert not any(w.get("markup") for w in ws if w not in note)


def test_on_an_ocr_overlay_colour_alone_decides(tmp_path, monkeypatch):
    ws = _words(tmp_path, "overlay", _items(), overlay=True, monkeypatch=monkeypatch)
    heads = [w for w in ws if w["text"] in ("Welcome", "Easy")]
    assert heads and all(w.get("markup") for w in heads)


# ── 2. a heading is not paragraph text ─────────────────────────────────────

def _out(cells):
    return {"pages": [cells], "excluded": [], "plan_source": {}}


def _c(row, text, size=11, col=0):
    return {"row": row, "col": col, "text": text, "value": text, "size": size}


PARA = ["Your statement has been redesigned to help you find things.",
        "Please refer to the descriptions inside for the details.",
        "Thank you for being a valued client of ours for so long."]


def _texts(out):
    return [c["text"] for c in out["pages"][0]]


def test_large_heading_over_its_paragraph_is_kept():
    import structure_engine as S
    out = _out([_c(0, "Welcome to your new, enhanced banking statement", 16)]
               + [_c(2 + i, t) for i, t in enumerate(PARA)])
    S._prose_out(out)
    assert _texts(out) == ["Welcome to your new, enhanced banking statement"]


def test_large_type_running_over_lines_stays_a_paragraph():
    import structure_engine as S
    out = _out([_c(0, "Darryl and Terri bring Alicia along to help", 16),
                _c(1, "teach Cheryl how to keep her checkbook register", 16),
                _c(2, "and write checks for her bills every month.", 16)]
               + [_c(5 + i, t) for i, t in enumerate(PARA)])
    S._prose_out(out)
    assert _texts(out) == []


def test_page_set_large_throughout_has_no_heading_by_size():
    import structure_engine as S
    out = _out([_c(0, "Darryl and Terri bring Alicia to help", 15)]
                + [_c(2 + i, t, 15) for i, t in enumerate(PARA)]
                + [_c(6, "Synopsis", 15), _c(8, "Outside rural ambience", 15)])
    S._prose_out(out)
    assert "Darryl and Terri bring Alicia to help" not in _texts(out)


# ── 3. a large-type tail two rows under its line ───────────────────────────

def test_tail_two_rows_under_with_nothing_between_goes_with_its_line():
    import structure_engine as S
    out = _out([_c(0, "Statement", 11),
                _c(2, "This statement shows all of your activity in one place.", 28),
                _c(4, "and simple format.", 28)])
    S._prose_out(out)
    assert "and simple format." not in _texts(out)


def test_tail_with_something_printed_between_is_not_joined():
    import structure_engine as S
    out = _out([_c(2, "This statement shows all of your activity in one place.", 28),
                _c(3, "Account 1234", 11, col=3),
                _c(4, "and simple format.", 28)])
    S._prose_out(out)
    assert "and simple format." in _texts(out)


def test_tail_directly_under_still_joins():
    import structure_engine as S
    out = _out([_c(2, "This statement shows all of your activity in one place.", 11),
                _c(3, "and simple format.", 11)])
    S._prose_out(out)
    assert "and simple format." not in _texts(out)
