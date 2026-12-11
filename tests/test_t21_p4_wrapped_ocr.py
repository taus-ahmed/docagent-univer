"""RUN T21 Phase 4: a record's description wrapped onto the next printed line
is ONE cell in As Printed (AP4 `_wrapped_cells`) on a scan as on its digital
twin.

The join asks that the wrapped line stand at most 1.3 line sizes below the
line above. A text-layer piece's size is its TYPE size; an OCR piece's is its
INK (cap height, about 0.7 em). Read as ink, a scan's wrapped line stood
1.55 sizes below and became a row of its own (`NBR 131` under a debit, its
twin one cell). The rule: an OCR piece's size is put in type terms first; a
text-layer piece is never changed. GUARD: a piece joined only in type terms
whose next line is again one piece at the same left edge is an item of a
list (one deduction under another), its own row as before."""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import as_printed as AP  # noqa: E402
import perception as P  # noqa: E402


def word(i, text, x0, top, h, origin):
    return {"id": i, "text": text, "x0": x0, "x1": x0 + 0.6 * h / (0.7 if origin == "ocr" else 1.0) * len(text),
            "top": top, "bottom": top + h, "baseline": top + h, "size": h,
            "conf": 95.0 if origin == "ocr" else None, "origin": origin,
            "page": 1, "bold": False, "italic": False, "color": None, "rotation": 0.0, "font": ""}


RECORDS = (("07/01/2019", "Deposit", "285.58"), ("07/01/2019", "Debit", "21.70"),
           ("07/02/2019", "Deposit", "76.02"), ("07/03/2019", "Debit", "714.56"))


def _page(ws):
    p = {"page": 1, "width": 612.0, "height": 792.0, "words": ws, "edges": {"h": [], "v": []},
         "boxes": [], "removed": [], "side_split": None}
    p["lines"] = P._lines_for(p["words"], 1, None)
    return p


def page(origin, h, wrap_pitch=9.2, pitch=18.0):
    """Four records (date | description | amount); each debit's description
    wraps onto a line `wrap_pitch` pt lower (`NBR 131`)."""
    ws, y = [], 100.0
    for k, (d, t, a) in enumerate(RECORDS):
        ws += [word(f"d{k}", d, 40, y, h, origin), word(f"t{k}", t, 130, y, h, origin),
               word(f"a{k}", a, 400, y, h, origin)]
        if t == "Debit":
            ws += [word(f"w{k}", "NBR", 130, y + wrap_pitch, h, origin),
                   word(f"v{k}", "131", 130 + 3 * 0.6 * h / (0.7 if origin == "ocr" else 1.0) + 3, y + wrap_pitch, h, origin)]
            y += wrap_pitch
        y += pitch
    return _page(ws)


def list_page(origin, h, pitch=9.2):
    """A record (date | item | amount) and under its item two more items,
    each one piece at the same left edge and the same pitch: a LIST of
    items whose amounts were not read, never one item wrapped."""
    return _page([word("d", "07/01/2019", 40, 100, h, origin), word("t", "Withholding", 130, 100, h, origin),
                  word("a", "312.19", 400, 100, h, origin),
                  word("m", "Medicare", 130, 100 + pitch, h, origin),
                  word("o", "Pension", 130, 100 + 2 * pitch, h, origin)])


def texts(p):
    sheet = AP.build(copy.deepcopy({"version": P.PERCEPTION_VERSION, "pages": [p]}))["sheets"][0]
    return [str(c["text"]) for b in sheet["blocks"] for c in b["cells"]]


def joined(ts):
    return sum(1 for t in ts if t.startswith("Debit") and "NBR 131" in t)


def alone(ts):
    return sum(1 for t in ts if t.startswith("NBR"))


def test_digital_wrapped_description_is_one_cell():
    # type 8, wrapped line 9.2 below: 1.15 sizes
    ts = texts(page("text", 8.0))
    assert joined(ts) == 2 and alone(ts) == 0


def test_the_same_description_scanned_is_one_cell_too():
    # ink 5.6 (0.7 of 8): as ink 9.2 / 5.6 = 1.64 sizes made `NBR 131` a row
    # of its own; in type terms 9.2 / 8 = 1.15
    ts = texts(page("ocr", 5.6))
    assert joined(ts) == 2 and alone(ts) == 0


def test_a_digital_line_far_below_is_never_joined():
    # small TYPE on a text layer is not ink: 9.2 / 5.6 stays 1.64, its own row
    ts = texts(page("text", 5.6))
    assert joined(ts) == 0 and alone(ts) == 2


def test_a_scanned_list_of_items_is_never_joined_in_type_terms():
    # as ink 1.64 sizes (own row, as before); in type terms 1.15 would join,
    # but the next line is one more piece at the same edge: a list
    ts = texts(list_page("ocr", 5.6))
    assert not any("Withholding" in t and "Medicare" in t for t in ts)
    assert any(t == "Medicare" for t in ts) and any(t == "Pension" for t in ts)


def test_type_size_is_decided_by_most_of_the_words():
    assert AP._type_size({"size": 7.0, "words": [{"origin": "ocr"}, {"origin": "ocr"}, {"origin": "text"}]}) == 10.0
    assert AP._type_size({"size": 7.0, "words": [{"origin": "ocr"}, {"origin": "text"}]}) == 7.0
    assert AP._type_size({"size": 0.0, "words": []}) == 1.0
