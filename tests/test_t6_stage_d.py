"""RUN T6 Stage D: the templated path - a slot whose value the page prints is
extracted. Synthetic inputs only (no document text):

- a value printed once per block belongs to each block that quotes its own
  line (ownership rule 3);
- a dingbat font's check-mark code is the mark it prints, and a mark answer
  is grounded by its glyph beside the option's own label;
- a word printed far from a label, in another size, is not its value;
- a line of blank boxes (`$  $`) or of amounts already extracted as fields is
  no row a table missed;
- a colour page is also read by OCR in grayscale, the more confident reading
  kept;
- on an OCR page, text the page's words do not print is rejected;
- side-by-side bands under one repeated heading: a row printed under another
  band's heading is moved or removed.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import glyphs                 # noqa: E402
import ownership as OW        # noqa: E402
import slot_extractor as SX   # noqa: E402
import source_inventory as SI  # noqa: E402


def _w(text, x0, top=100.0, page=1, size=8.0):
    return {"text": text, "x0": x0, "x1": x0 + 5.0 * len(text), "top": top,
            "bottom": top + size, "size": size, "page": page}


def _line(words, top, page=1):
    out, x = [], 40.0
    for t in words:
        if isinstance(t, tuple):
            t, x = t
        out.append(_w(t, x, top, page))
        x += 5.0 * len(t) + 4.0
    return out


def test_a_value_printed_once_per_block_is_each_blocks_own():
    lines = [_line(["Town", "of", "the", "seller"], 100), _line(["NORTHVALE,", "ZONE", "7"], 110),
             _line(["Town", "of", "the", "buyer"], 200), _line(["NORTHVALE,", "ZONE", "7"], 210)]
    fields = [{"ref": "B1", "row_label": "Town of the seller"},
              {"ref": "B2", "row_label": "Town of the buyer"}]
    values = {"B1": "NORTHVALE, ZONE 7", "B2": "NORTHVALE, ZONE 7"}
    prov = {"B1": {"source": "NORTHVALE, ZONE 7"}, "B2": {"source": "NORTHVALE, ZONE 7"}}
    assert OW.unwitnessed_duplicates(fields, values, prov, lines) == []
    assert OW._printed_line_count("NORTHVALE, ZONE 7", lines) == 2


def test_a_dingbat_tick_is_the_mark_it_prints():
    chars = [{"text": "4", "fontname": "ABCDEF+ZapfDingbats"},
             {"text": "4", "fontname": "ABCDEF+Helvetica"},
             {"text": "3", "fontname": "Dingbats"}]
    assert glyphs.remap(chars) == 2
    assert [c["text"] for c in chars] == ["✔", "4", "✓"]
    assert glyphs.remap(chars) == 0                     # idempotent
    assert glyphs.is_mark("✔") and not glyphs.is_mark("4")


def test_a_mark_answer_is_grounded_by_glyph_beside_its_label():
    lines = [_line(["Courier", "pickup", "✔", "Postal", "drop", "Locker"], 300)]
    assert SX._mark_beside("Courier pickup", lines) is not None
    assert SX._mark_beside("Postal drop", lines) is not None      # the mark precedes it
    assert SX._mark_beside("Locker", lines) is None


def test_a_word_far_off_in_another_size_is_not_the_labels_value():
    label_last = _w("code", 447.8, size=7.0)
    far = _w("Copy", 517.9, size=9.9)
    near = _w("Alpha", 466.0, size=7.0)
    assert not SI._close_beside(label_last, far)
    assert SI._close_beside(label_last, near)


def test_blank_boxes_and_amounts_already_in_fields_are_no_missed_rows():
    page = {"item_rows": 3, "row_lines": {"item": [0, 1, 2]},
            "amounts": [{"line": 1, "norm": "750.0"}, {"line": 1, "norm": "1000.0"},
                        {"line": 2, "norm": "12.5"}]}
    # line 0 prints no amount (blank boxes); line 1's amounts are field values
    assert SI._open_candidates(page, "item", {750.0, 1000.0}) == 1
    assert SI._open_candidates({"item_rows": 4}, "item", set()) == 4   # older inventory


def test_a_colour_page_keeps_the_more_confident_reading():
    from PIL import Image
    import ocr_source as O
    img = Image.new("RGB", (200, 100), (255, 255, 255))
    for x in range(0, 200):
        for y in range(0, 10):
            img.putpixel((x, y), (250, 220, 0))           # a yellow bar
    src = O.OcrPageSource.__new__(O.OcrPageSource)
    src._image, src.applied = img, {}
    src._data = {"text": ["a"], "conf": [30]}
    src._read_gray_if_better(lambda im: {"text": ["a", "b"], "conf": [90, 90]})
    assert src.applied.get("gray") and src._data["conf"] == [90, 90]
    src._data, src.applied = {"text": ["a", "b", "c"], "conf": [90, 90, 90]}, {}
    src._read_gray_if_better(lambda im: {"text": ["a"], "conf": [90]})
    assert not src.applied.get("gray")
    gray = O.OcrPageSource.__new__(O.OcrPageSource)
    gray._image, gray.applied, gray._data = Image.new("L", (50, 50), 255), {}, {"text": [], "conf": []}
    gray._read_gray_if_better(lambda im: (_ for _ in ()).throw(AssertionError("read twice")))


def test_text_not_printed_on_an_ocr_page_is_rejected():
    page = "Shift Briefing 1.75 41.03 Holiday Pay Night Shift Differential 2.00 Long-Term Care"
    assert SX._ocr_prints("Shift Briefng", page)              # one OCR misread
    assert SX._ocr_prints("Long-Term Care", page)
    assert not SX._ocr_prints("Weekend Bonus", page)
    rows = {"earnings": [{"Description": "Weekend Bonus", "_origin": "ocr", "_page": 1,
                          "_ungrounded": ["Description"]},
                         {"Description": "Holiday Pay", "_origin": "ocr", "_page": 1,
                          "_ungrounded": ["Description"]},
                         {"Description": "Weekend Bonus", "_origin": "native", "_page": 1,
                          "_ungrounded": ["Description"]}]}
    lines = [[dict(_w(t, 40.0 + 30 * i), page=1) for i, t in enumerate(page.split())]]
    out = SX._reject_unprinted_ocr_text(rows, {}, {}, {}, {}, lines)
    assert [v for _r, v, _l in out] == ["Weekend Bonus"]
    assert rows["earnings"][0]["Description"] == "" and rows["earnings"][1]["Description"] \
        == "Holiday Pay" and rows["earnings"][2]["Description"] == "Weekend Bonus"


def test_side_by_side_bands_take_only_rows_printed_under_their_own_heading():
    cols = [{"key": "Item", "header": "Item", "col": 0}, {"key": "Now", "header": "Now", "col": 1}]
    def band(name, c0):
        return {"name": name, "header_row": 5,
                "columns": [dict(c, col=c["col"] + c0) for c in cols]}
    slots = {"tables": [band("left", 0), band("middle", 3), band("right", 6)]}
    lines = [_line([("Item", 40.0), ("Now", 120.0), ("Item", 240.0), ("Now", 320.0),
                    ("Item", 440.0), ("Now", 520.0)], 100),
             _line([("Rent", 40.0), ("9.00", 120.0), ("Fuel", 240.0), ("3.00", 320.0),
                    ("Rent", 440.0), ("7.00", 520.0)], 112),
             _line([("Water", 440.0), ("2.00", 520.0)], 124)]
    tables = {"left": [{"Item": "Rent", "Now": "9.00"}],
              "middle": [{"Item": "Fuel", "Now": "3.00"}, {"Item": "Rent", "Now": "7.00"},
                         {"Item": "Water", "Now": "2.00"}],
              "right": [{"Item": "Rent", "Now": "7.00"}]}
    out = SX._regroup_repeated_bands(slots, tables, lines)
    assert [r["Item"] for r in tables["middle"]] == ["Fuel"]
    assert [r["Item"] for r in tables["right"]] == ["Rent", "Water"]     # Water moved
    assert any("removed" in m for m, _r, _v in out) and any("moved" in m for m, _r, _v in out)
