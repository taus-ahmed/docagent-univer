"""RUN T21 Phase 4: As Printed's blank rows (AP4) on a scan.

AP4 leaves one blank row where the vertical gap between two printed lines is
over BLANK_ROW_GAP x the line's size. A text-layer line's size and box are
its TYPE size (the em box); an OCR line's are its INK (cap height to the
baseline, about 0.7 em). Read as ink, every record of a scan's table had a
blank row under it that its digital twin does not have. The rule: an OCR
line is put in type terms first; a text-layer line is never changed."""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import as_printed as AP  # noqa: E402
import perception as P  # noqa: E402


def word(i, text, x0, top, h, origin):
    return {"id": i, "text": text, "x0": x0, "x1": x0 + 6 * len(text), "top": top, "bottom": top + h,
            "baseline": top + h, "size": h, "conf": 95.0 if origin == "ocr" else None, "origin": origin,
            "page": 1, "bold": False, "italic": False, "color": None, "rotation": 0.0, "font": ""}


def page(origin, h, pitch, gap_after=None, extra=0.0):
    """Five records of a two-column table, `pitch` pt apart; `extra` pt more
    after record `gap_after` (a real gap on the page)."""
    ws, y = [], 100.0
    for k, (a, b) in enumerate((("Item", "Amount"), ("Paper", "12.50"), ("Ink", "30.00"),
                                ("Toner", "41.00"), ("Total", "83.50"))):
        ws += [word(f"a{k}", a, 60, y, h, origin), word(f"b{k}", b, 300, y, h, origin)]
        y += pitch + (extra if k == gap_after else 0.0)
    p = {"page": 1, "width": 612.0, "height": 792.0, "words": ws, "edges": {"h": [], "v": []},
         "boxes": [], "removed": [], "side_split": None}
    p["lines"] = P._lines_for(p["words"], 1, None)
    return p


def rows(p):
    sheet = AP.build(copy.deepcopy({"version": P.PERCEPTION_VERSION, "pages": [p]}))["sheets"][0]
    cs = [c for b in sheet["blocks"] for c in b["cells"] if str(c["text"]) in ("Item", "Paper", "Ink", "Toner", "Total")]
    return [c["row"] for c in sorted(cs, key=lambda c: c["row"])]


def blanks(rs):
    return sum(b - a - 1 for a, b in zip(rs, rs[1:]))


def test_a_digital_table_has_no_blank_rows():
    # type size 8, box 8 high, pitch 18: gap 10 / 8 = 1.25
    assert blanks(rows(page("text", 8.0, 18.0))) == 0


def test_the_same_table_scanned_has_no_blank_rows_either():
    # ink 5.6 (0.7 of 8), pitch 18: as ink, gap 12.4 / 5.6 = 2.2 made a blank
    # row under every record; in type terms 10 / 8 = 1.25
    assert blanks(rows(page("ocr", 5.6, 18.0))) == 0


def test_a_real_gap_on_a_scan_is_still_one_blank_row():
    rs = rows(page("ocr", 5.6, 18.0, gap_after=2, extra=20.0))
    assert blanks(rs) == 1 and rs[3] - rs[2] == 2


def test_a_digital_line_is_never_changed():
    # a digital page whose type really is small keeps its blank rows
    assert blanks(rows(page("text", 5.6, 18.0))) == 4


def test_ocr_line_is_decided_by_most_of_its_words():
    ws = {1: {"origin": "ocr"}, 2: {"origin": "ocr"}, 3: {"origin": "text"}}
    assert AP._ocr_line({"word_ids": [1, 2, 3]}, ws)
    assert not AP._ocr_line({"word_ids": [1, 3]}, ws)
    assert not AP._ocr_line({"word_ids": []}, ws)
