"""RUN T16, phase 6: how the Organized and As Printed sheets read a page. Invented pages only."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import checkboxes  # noqa: E402
import perception  # noqa: E402
import structure_engine as S  # noqa: E402

#: Helvetica's widths, in thousandths; the bold face is close enough
_W = {**dict.fromkeys("0123456789", 556), **dict.fromkeys(".,ijlt ", 278), "-": 333, "r": 333, **dict.fromkeys("CDO", 722)}


def pdf(path, texts, rules=(), squares=(), ticks=()):
    """texts: (x, y from the top, text, right-aligned, bold)."""
    ops = ["0.6 w"]
    for x, y, t, *more in texts:
        right, bold = (list(more) + [False, False])[:2]
        if right:
            x -= sum(_W.get(ch, 556) for ch in t) * 9 / 1000
        ops.append(f"BT /F{2 if bold else 1} 9 Tf {x:.2f} {792 - y} Td ({t}) Tj ET")
    lines = [(x0, y, x1, y) for x0, x1, y in rules]
    for x, y in ticks:
        lines += [(x + 1, y - 1, x + 7, y - 7), (x + 1, y - 7, x + 7, y - 1)]
    ops += [f"{a} {792 - b} m {c} {792 - d} l S" for a, b, c, d in lines]
    ops += [f"{x} {792 - y} 8 8 re S" for x, y in squares]
    body = "\n".join(ops).encode("latin-1")
    font = b"<</Type/Font/Subtype/Type1/BaseFont/%s/Encoding/WinAnsiEncoding>>"
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R/F2 6 0 R>>>>>>",
            b"<</Length %d>>stream\n%s\nendstream" % (len(body), body), font % b"Helvetica", font % b"Helvetica-Bold"]
    out, at = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        at.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (i, o)
    xref = b"".join(b"%010d 00000 n \n" % n for n in at)
    Path(path).write_bytes(out + b"xref\n0 7\n0000000000 65535 f \n" + xref
                           + b"trailer<</Size 7/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % len(out))
    return str(path)


def cells(path):
    return [c for p in S.layout_document(perception.read_document(path))["pages"] for c in p]


STATEMENT = [("Sales", "5,100.00", "4,200.00"), ("Fees", "250.25", "199.00"), ("Total revenue", "5,350.25", "4,399.00"),
             ("Wages", "1,000.00", "900.00"), ("Rent", "640.40", "610.10"), ("Total expenses", "1,640.40", "1,510.10")]


def statement(tmp_path):
    t = [(380, 60, "2031", True, True), (480, 60, "2030", True, True)]
    rules = []
    for i, (lab, a, b) in enumerate(STATEMENT):
        y = 80 + 15 * i
        t += [(60, y, lab), (380, y, a, True), (480, y, b, True)]
        if lab.startswith("Total"):
            for yy in (y - 11, y + 4):
                rules += [(330, 380, yy), (430, 480, yy)]
    return pdf(tmp_path / "s.pdf", t, rules)


def test_subtotal_rules_never_lift_figures_from_their_labels(tmp_path):
    got = cells(statement(tmp_path))
    rows = {}
    for c in got:
        rows.setdefault(c["row"], {})[c["col"]] = c["value"]
    for lab, a, b in STATEMENT:
        row = next(r for r in rows.values() if lab in r.values())
        assert float(a.replace(",", "")) in row.values() and float(b.replace(",", "")) in row.values(), lab


def test_periods_stand_over_their_own_figures(tmp_path):
    got = cells(statement(tmp_path))
    col = {str(c["value"]): c["col"] for c in got}
    assert col["2031"] == col["5100.0"] and col["2030"] == col["4200.0"]


def test_a_subtotal_rule_is_a_border_not_an_underline(tmp_path):
    got = cells(statement(tmp_path))
    assert not any(c.get("underline") for c in got)
    assert any(c.get("border_bottom") == "thin" for c in got if isinstance(c["value"], float))


def test_a_short_rule_under_words_is_an_underline_a_grid_is_not(tmp_path):
    f = pdf(tmp_path / "u.pdf", [(60, 100, "Important notice"), (60, 130, "Plain words")], [(60, 128, 102)])
    by = {c["value"]: c for c in cells(f)}
    assert by["Important notice"].get("underline") and not by["Plain words"].get("underline")
    texts = [(60, 100 + 14 * i, f"Item {w}") for i, w in enumerate("abcdefg")]
    f = pdf(tmp_path / "g.pdf", texts, [(58, 98, 103 + 14 * i) for i in range(7)])
    assert not any(c.get("underline") for c in cells(f))


def test_a_date_in_three_words_is_one_cell(tmp_path):
    t = [(60, 60, "Posted"), (150, 60, "Details"), (400, 60, "Amount", True)]
    for i in range(6):
        t += [(60, 80 + 15 * i, f"March {i + 10}, 2031"), (150, 80 + 15 * i, ["Paper", "Ink", "Fuel", "Stamps", "Tea", "Rent"][i]),
              (400, 80 + 15 * i, f"{i + 1}1.50", True)]
    got = cells(pdf(tmp_path / "d.pdf", t))
    assert sum(hasattr(c["value"], "year") for c in got) == 6


def test_headings_with_figures_head_their_table(tmp_path):
    t = [(60, 60, "Client", False, True)] + [(x, 60, h, True, True) for x, h in
                                             ((300, "Current"), (380, "1-30 days"), (460, "Over 30"), (540, "Total"))]
    for i in range(8):
        t += [(60, 80 + 20 * i, f"Invented Client Name {i}")] + [(x, 80 + 20 * i, f"{i + 1}{k}0.25", True)
                                                                for k, x in enumerate((300, 380, 460, 540))]
    got = cells(pdf(tmp_path / "a.pdf", t))
    assert {f"Invented Client Name {i}" for i in range(8)} <= {c["value"] for c in got}
    col = {c["value"]: c["col"] for c in got if c.get("role") == "header"}
    assert len(col) == 5 and all(c["col"] == col["Current"] for c in got if c["value"] in (100.25, 200.25))


def test_a_statement_in_groups_is_not_folded_into_cards(tmp_path):
    t = [(300, 60, "2031", True), (380, 60, "2030", True)]
    y = 80
    for g in ("North", "South", "West"):
        t.append((60, y, g))
        for k, lab in enumerate((f"{g} sales", f"{g} costs", f"{g} profit")):
            y += 15
            t += [(60, y, lab), (300, y, f"{k + 2}00", True), (380, y, f"{k + 4}10", True)]
        y += 22
    got = cells(pdf(tmp_path / "c.pdf", t))
    assert not any(str(c["value"]).startswith(("Description", "Amount")) for c in got)


def test_drawn_checkboxes_are_written_as_the_page_shows_them(tmp_path):
    f = pdf(tmp_path / "k.pdf", [(80, 100, "Single"), (180, 100, "Married"), (280, 100, "Widowed")],
            squares=[(68, 100), (168, 100), (268, 100)], ticks=[(168, 100)])
    words = {w["text"] for w in perception.read_document(f)["pages"][0]["words"]}
    assert words == {"[ ] Single", "[X] Married", "[ ] Widowed"}
    said = " | ".join(str(c["value"]) for c in checkboxes.tidy_cells(cells(f), []))
    # RUN T20 P5 (F21): the tick is the check-mark symbol, no word is added
    assert "✓ Married" in said and "checked" not in said and "[" not in said


@pytest.mark.parametrize("text,want", [
    ("[X] Cash [ ] Accrual", "✓ Cash Accrual"),
    ("Third party network ✔", "Third party network ✓"),
    ("VOID [ ]", "VOID"),
    ("[ ]", ""), ("Total due", "Total due"), ("x 12", "x 12")])
def test_marks_in_words(text, want):
    assert checkboxes.said(text) == want


def test_a_symbol_no_font_shows_is_left_out_and_said():
    notes = []
    got = checkboxes.tidy_cells([{"row": 0, "col": 0, "value": " Bank"}, {"row": 0, "col": 1, "value": 5.0},
                                 {"row": 1, "col": 0, "value": "(cid:9)"}], notes)
    assert [c["value"] for c in got] == ["Bank", 5.0] and len(notes) == 2


def test_bold_is_read_from_the_ink(tmp_path):
    from PIL import Image, ImageDraw, ImageFont
    import ink_weight
    font = ImageFont.load_default(size=30)
    im = Image.new("L", (1200, 900), 255)
    d = ImageDraw.Draw(im)
    words = []
    for i in range(20):
        x0, y0, x1, y1 = d.textbbox((50, 20 + 42 * i), f"Ledger entry {i}", font=font)
        d.text((50, 20 + 42 * i), f"Ledger entry {i}", font=font, fill=0,
               stroke_width=1 if i in (0, 19) else 0)
        words.append({"text": f"Ledgerentry{i}", "x0": x0, "x1": x1, "top": y0, "bottom": y1, "baseline": y1, "size": 30})
    assert ink_weight.mark(im, words, 1200, 900) == 2
    assert [i for i, w in enumerate(words) if w.get("bold")] == [0, 19]


def test_a_figure_inside_a_label_is_never_a_value():
    from form_boxes import in_words
    w = [dict(text=t, x0=x, x1=x + 20, baseline=100, size=7, bold=False) for t, x in
         (("totaling", 10), ("$5,000", 32), ("or", 54), ("more", 76))]
    assert in_words(w[1], w)
    assert not in_words(w[1], w[:2]) and not in_words(dict(w[1], bold=True), w)


def test_one_statement_keeps_its_amount_levels(tmp_path):
    # RUN T20 (F10) reverses T16's "one column of figures": items (right
    # edge 340) and totals (420) are two amount levels, two columns, totals
    # right; the one figure at 480 has no second row to earn a column of its
    # own (P1 rule 4) and shares the totals column
    rows = [("Sales", "5,100", 420), ("Expenses", None, 0), ("Wages", "1,000", 340), ("Rent", "640", 340),
            ("Total expenses", "1,640", 420), ("Operating income", "3,460", 420), ("Interest", "60", 340),
            ("Tax", "400", 340), ("Net income", "3,000", 480)]
    t = [(60, 60, "Invented Ltd", False, True)]
    for i, (lab, v, x) in enumerate(rows):
        t += [(60, 90 + 15 * i, lab)] + ([(x, 90 + 15 * i, v, True)] if v else [])
    got = [c for c in cells(pdf(tmp_path / "o.pdf", t)) if isinstance(c["value"], float | int)]
    assert len(got) == 8
    col = {c["value"]: c["col"] for c in got}
    items = {col[v] for v in (1000.0, 640.0, 60.0, 400.0)}
    totals = {col[v] for v in (5100.0, 1640.0, 3460.0, 3000.0)}
    assert len(items) == 1 and len(totals) == 1 and items.pop() < totals.pop()


def test_two_sides_stay_two_blocks(tmp_path):
    left = [("Cash", "1,550"), ("Receivables", "770"), ("Supplies", "40"), ("Total current", "2,360")]
    right = [("Payables", "60"), ("Interest due", "80"), ("Wages due", "100"), ("Taxes due", "405"),
             ("Utilities due", "250"), ("Total owed", "895")]
    t = [(60, 60, "Assets", False, True), (330, 60, "Liabilities", False, True)]
    for side, x, xv in ((left, 60, 260), (right, 330, 540)):
        for i, (lab, v) in enumerate(side):
            t += [(x, 80 + 15 * i, lab), (xv, 80 + 15 * i, v, True)]
    got = cells(pdf(tmp_path / "b.pdf", t))
    col = {c["value"]: c["col"] for c in got}
    assert {col[float(v)] for _l, v in right if float(v) != 60} == {col[60.0]}
    assert len({col[lab] for lab, _v in right}) == 1 and col["Cash"] < col[60.0]
    assert {col[float(v.replace(",", ""))] for _l, v in left} == {col[40.0]} and col[40.0] < col["Payables"]


def test_rows_that_do_not_pair_leave_the_sheet_as_it_is():
    """Two labelled figures a row, whose second labels line up nowhere: not two sides, and no crash."""
    page, cs = {"words": []}, []
    for r, x in enumerate((200, 260, 320, 380, 440, 500)):
        for k, (x0, v) in enumerate(((10, "a"), (100, 1.0), (x, "b"), (x + 40, 2.0))):
            page["words"].append({"id": f"{r}.{k}", "x0": x0, "x1": x0 + 20, "top": 20 * r, "bottom": 20 * r + 9})
            cs.append({"row": r, "col": k, "value": v, "word_ids": [f"{r}.{k}"]})
    assert S._two_sides(cs, page) == 0
