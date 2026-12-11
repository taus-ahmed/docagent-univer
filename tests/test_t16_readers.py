"""RUN T16 phase 2: two readers per value on a scanned page."""
import pytest

import two_readers as T


def words(*lines):
    out = []
    for y, ln in enumerate(lines):
        x, row = 10.0, []
        for k, t in enumerate(ln.split()):
            row.append({"id": f"w{y}_{k}", "text": t, "x0": x, "x1": x + 6 * len(t),
                        "top": 20.0 * y, "bottom": 20.0 * y + 10})
            x += 6 * len(t) + 12
        out.append(row)
    return out


@pytest.mark.parametrize("t,v", [("$2,032.15", 2032.15), ("(500)", -500), ("12,345.00-", -12345),
                                 ("-$350.42", -350.42), ("1.65%", 1.65), ("AED 10", 10),
                                 ("10 of 12", None), ("Invoice 12", None)])
def test_number(t, v):
    assert T.number(t) == v


def test_a_value_is_agreed_only_when_the_words_spell_all_of_it():
    p = T.Page(words("Net pay $2,032.15", "Paid to Ada", "Lovelace Ltd", "Change -40.00"))
    assert p.spells("2,032.15") and p.spells("$2032.15")
    assert not p.spells("52,032.15")                    # a sign read as a digit
    assert not p.spells("40.00")                        # the sign is part of it
    assert p.spells("Ada Lovelace Ltd")                 # over a line end
    assert not p.spells("Ada Lovelac")


def test_judge_names_the_other_reading_and_a_third_reading_settles():
    p = T.Page(words("Total 51,204.60"))
    assert T.judge("$1,204.60", p) == ("differ", "51,204.60")
    assert T.judge("$1,204.60", p, lambda ws: "1,204.60")[0] == "settled"
    assert T.judge("$1,204.60", p, lambda ws: "51,204.60")[0] == "differ"
    assert T.judge("Zebra Holdings", p) == ("differ", "")


def ed(**kw):
    d = {"extracted_fields": {"B1": "100.00", "B2": "77.10"},
         "extracted_data": {"Net": {"value": "100.00", "confidence": "unverified", "ref": "B1"},
                            "Tax": {"value": "77.10", "confidence": "unverified", "ref": "B2"}},
         "field_provenance": {r: {"page": 1, "origin": "ocr", "grounded": True, "review_required": True,
                                  "review_reasons": ["ocr_origin"]} for r in ("B1", "B2")},
         "slot_map": {"fields": [{"ref": "B1", "row_label": "Net"}, {"ref": "B2", "row_label": "Tax"}]},
         "table_rows": [{"Item": "Desk", "Amount": "12.00", "_page": 1, "_origin": "ocr",
                         "_confidence": "unverified", "_review_required": True,
                         "_review_reasons": ["ocr_origin"]},
                        {"Item": "Lamp", "Amount": "13.00", "_page": 1, "_origin": "ocr",
                         "_confidence": "unverified", "_review_required": True,
                         "_review_reasons": ["ocr_origin"]}],
         "validation": {"confidence_map": {"B1": "unverified", "B2": "unverified"},
                        "independent_readers": True, "flagged_fields": []}}
    d["validation"].update(kw)
    return d


@pytest.fixture
def page(monkeypatch):
    p = T.Page(words("Net 100.00", "Tax 71.10", "Desk 12.00", "Lamp 18.00", "x x", "x x", "x x", "Chair 13.00"))
    monkeypatch.setattr(T, "pages_for", lambda f, w: {1: p})


def test_agreed_values_lose_the_scan_flag_and_the_others_say_both(page):
    from app.core import review
    d = ed()
    T._apply_one(d, "x.png")
    assert review.field_status(d, "B1", label="Net")["resolved"]
    st = review.field_status(d, "B2", label="Tax")
    assert not st["resolved"] and st["reasons"] == ["readings_disagree:71.10"]
    r0, r1 = d["table_rows"]
    assert review.row_cell_status(d, r0, "Amount")["resolved"]
    # 13.00 is printed on the page, on ANOTHER row: that is not agreement
    assert not review.row_cell_status(d, r1, "Amount")["resolved"]
    assert review.row_cell_status(d, r1, "Item")["resolved"]


def test_a_model_that_was_shown_the_ocr_words_is_not_a_second_reader(page):
    d = ed(independent_readers=False)
    T._apply_one(d, "x.png")
    assert d["validation"]["confidence_map"]["B1"] == "unverified"


def test_another_failed_check_is_kept(page):
    d = ed()
    d["field_provenance"]["B1"]["review_reasons"] = ["ocr_origin", "placement_failed"]
    T._apply_one(d, "x.png")
    assert d["field_provenance"]["B1"]["review_reasons"] == ["placement_failed"]


def test_hidden_text_layer_that_is_not_what_the_page_shows():
    shown = ["Total", "1,240.00", "2,310.55", "8,821.00", "4,400.10", "19/04/2024"]
    assert not T.layer_disagrees(shown, shown + ["noise"])
    assert T.layer_disagrees(["9,911.00", "7,310.55", "1,121.00", "3,400.19"], shown)
    assert not T.layer_disagrees([], shown)


def test_the_prompt_hides_an_ocr_page_and_shows_a_digital_one():
    import slot_extractor as S
    slots = {"fields": [{"slot_id": "F1", "row_label": "Total", "section": ""}], "tables": []}
    p = S.build_prompt(slots, ["native words", S.OcrText("machine words")])
    assert "native words" in p and "machine words" not in p and "read it from the page image" in p


@pytest.mark.parametrize("mark, stays", [("d.", False), ("i", False), ("door", True)])
def test_a_low_confidence_mark_is_taken_off_and_an_unconfirmed_figure_named(monkeypatch, mark, stays):
    """RUN T21 P4 (owner: every word a scan prints reaches the file): a mark is
    taken off as before; a whole word read unsurely stays, and is named."""
    import ocr_rapid
    monkeypatch.setattr(ocr_rapid, "active", lambda: True)
    ws = [dict(w, origin="ocr", conf=99.0, baseline=w["bottom"], size=9.0, rotation=0.0, page=1,
               id=f"p1o{i}") for i, w in enumerate(w for ln in words("Net 100.00", f"{mark} 55.00", "Tax 9.00") for w in ln)]
    ws[2]["conf"] = 30.0
    p = {"page": 1, "width": 600.0, "height": 800.0, "words": ws, "lines": []}
    monkeypatch.setattr(T, "_tesseract_page", lambda path, pg: {
        "at": lambda w: {"9.00": "9.00", "55.00": "85.00"}.get(w["text"], ""), "spots": lambda ws: {w["id"]: "" for w in ws}})
    bad = T.reconcile_perception({"pages": [p]}, "a.pdf", {"validation": {"independent_readers": True},
                                                                  "extracted_fields": {"B1": "100.00"}})
    assert [(b["text"], b["other"]) for b in bad[1]] == ([(mark, "")] if stays else []) + [("55.00", "85.00")]
    assert (mark in [w["text"] for w in p["words"]]) is stays
    assert stays or p["removed"][0]["text"] == mark


def test_rapid_reads_a_crooked_page_level():
    import ocr_rapid
    if not ocr_rapid.installed():
        pytest.skip("rapidocr is not installed")
    from PIL import Image, ImageDraw, ImageFont
    font = None
    for f in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            font = ImageFont.truetype(f, 34)
            break
        except OSError:
            pass
    if font is None:
        pytest.skip("no font")
    im = Image.new("RGB", (1700, 900), "white")
    d = ImageDraw.Draw(im)
    for k, (a, b) in enumerate([("Rent", "$2,032.15"), ("Power", "(500.10)"), ("Water", "71.00"),
                                ("Phone", "88.45"), ("Fees", "1,310.00"), ("Post", "12.75")]):
        d.text((120, 100 + 110 * k), a, font=font, fill="black")
        d.text((1300, 100 + 110 * k), b, font=font, fill="black")
    _img, data, applied = ocr_rapid.read(im.rotate(1.2, fillcolor="white"))
    assert abs(applied["deskewed"] + 1.2) < 0.25
    rows = {}
    for t, n in zip(data["text"], data["line_num"]):
        rows.setdefault(n, []).append(t)
    assert ["Rent", "$2,032.15"] in rows.values() and len(rows) == 6


# ── tables running over pages, and a value answered one column off ──────────

def _ln(page, text, x=10):
    import text_layer
    out = []
    for t in text.split():
        out.append({"text": t, "x0": x, "x1": x + 6 * len(t), "top": 0, "bottom": 9})
        x += 6 * len(t) + 10
    text_layer.stamp_page([out], page)
    return out


def test_a_heading_reprinted_under_continued_is_the_same_table():
    import slot_extractor as S
    heads = ["Customer", "Current", "Total"]
    a = [_ln(1, "Ageing report"), _ln(1, "Customer Current Total"), _ln(1, "Ada 1.00 1.00")]
    same = a + [_ln(2, "Ageing report (continued)"), _ln(2, "Customer Current Total"), _ln(2, "Bob 2.00 2.00")]
    new = a + [_ln(2, "Another table altogether"), _ln(2, "Customer Current Total"), _ln(2, "Bob 2.00 2.00")]
    first = a + [_ln(2, "Customer Current Total"), _ln(2, "Bob 2.00 2.00")]
    assert S._running_heading(1, 2, same, heads)
    assert S._running_heading(1, 2, first, heads)
    assert not S._running_heading(1, 2, new, heads)


@pytest.mark.parametrize("t,k", [("01-Jan-2024", (2024, 1, 1)), ("2024-02-03", (2024, 2, 3)),
                                 ("Mar 4, 2024", (2024, 3, 4)), ("4 March 2024", (2024, 3, 4)), ("Total", None)])
def test_date_order_reads_months_by_name(t, k):
    import slot_extractor as S
    assert S._date_key(t) == k
