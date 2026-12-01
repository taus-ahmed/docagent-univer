"""RUN T9 stage 4: watermarks by look, operators, boxed code/amount pairs,
Regular headings and title row. Synthetic pages only, three per rule."""
from __future__ import annotations

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

from tests.test_t9_stage3_as_printed import build, make_pdf  # noqa: E402


def _perc(tmp_path, items, name="p"):
    import perception as P
    return P.read_document(make_pdf(tmp_path / f"{name}.pdf", items), ocr=False)


GREY = (0.75, 0.75, 0.75)


@pytest.mark.parametrize("mark", [["DRAFT"], ["DO", "NOT", "FILE"], ["SAMPLE", "COPY"]])
def test_large_pale_grey_text_over_content_is_a_watermark(tmp_path, mark):
    items = [("t", 60, 700 - 14 * k, 9, f"Box {k} label text", "R") for k in range(8)]
    items += [("t", 300, 690, 9, "1,000.00", "R")]
    x = 80
    for wd in mark:
        items.append(("t", x, 660, 60, wd, "R", GREY))
        x += 40 * len(wd) + 40
    perc = _perc(tmp_path, items)
    removed = " ".join(r["text"] for r in perc["pages"][0].get("removed") or [])
    assert all(wd in removed for wd in mark), removed
    import as_printed as AP
    ld = AP.build(perc, "x")
    texts = [c["text"] for b in ld["sheets"][0]["blocks"] for c in b["cells"]]
    assert not any(wd in t for wd in mark for t in texts), texts


def test_large_grey_heading_on_blank_paper_is_kept(tmp_path):
    perc = _perc(tmp_path, [("t", 60, 740, 40, "ANNUAL", "R", GREY),
                            ("t", 60, 600, 9, "Body text line", "R")])
    words = [w["text"] for w in perc["pages"][0]["words"]]
    assert "ANNUAL" in words


@pytest.mark.parametrize("op,amt", [("-", "4,107.00"), ("+", "1600.00"), ("=", "48,736.35")])
def test_an_operator_before_an_amount_is_its_own_cell(tmp_path, op, amt):
    _ld, cells = build(tmp_path, [("t", 60, 700, 9, "Gross pay", "R"),
                                  ("t", 300, 700, 9, op, "R"), ("t", 312, 700, 9, amt, "R")])
    texts = [c["text"] for c in cells]
    assert op in texts and amt in texts, texts
    val = [c for c in cells if c["text"] == amt][0]["value"]
    assert not (isinstance(val, (int, float)) and val < 0), val


def test_a_sign_touching_its_figure_stays_the_number_sign(tmp_path):
    _ld, cells = build(tmp_path, [("t", 60, 700, 9, "Fee", "R"), ("t", 300, 700, 9, "-45.00", "R")])
    assert [c for c in cells if c["text"] == "-45.00"][0]["value"] == -45.0


@pytest.mark.parametrize("code,amt", [("E", "4,107.00"), ("14H", "52.00"), ("DD", "1,250.00")])
def test_box_code_and_amount_are_two_cells(tmp_path, code, amt):
    _ld, cells = build(tmp_path, [("b", 55, 680, 200, 30), ("t", 60, 698, 7, "12a", "R"),
                                  ("t", 80, 686, 9, code, "R"), ("t", 150, 686, 9, amt, "R")])
    texts = [c["text"] for c in cells]
    assert amt in texts and not any(code in t and amt in t for t in texts), texts


@pytest.mark.parametrize("head", ["Amount", "Balance", "Credits"])
def test_regular_heading_aligned_like_its_figures(head):
    from app.services.excel_organized import _heading_align
    cells = [{"row": 0, "col": 2, "value": head}] + [
        {"row": r, "col": 2, "value": v} for r, v in ((1, 10.0), (2, 1250.5), (3, 3.0))]
    assert _heading_align(cells[0], cells) == "right"
    txt = [{"row": 0, "col": 1, "value": "Description"},
           {"row": 1, "col": 1, "value": "Deposit"}, {"row": 2, "col": 1, "value": "Fee"}]
    assert _heading_align(txt[0], txt) is None


def test_regular_title_row_has_no_file_name(tmp_path):
    import openpyxl
    import structure_engine as S
    from app.services.excel_organized import write_layout
    perc = _perc(tmp_path, [("t", 60, 740, 14, "Lakeshore Bank", "B"),
                            ("t", 400, 740, 9, "09/30/2026", "R")])
    wb = openpyxl.Workbook()
    write_layout(wb.active, S.layout_document(perc), filename="flowparse_bank_us.pdf")
    vals = [x.value for row in wb.active.iter_rows() for x in row if x.value is not None]
    assert "flowparse_bank_us.pdf" not in vals


def test_layout_check_lists_one_row_per_line():
    from app.services.excel_organized import grouped_exclusions
    ex = [{"page": 1, "text": t, "reason": "watermark", "line": None}
          for t in ("TREASURY/IRS", "AND", "OMB")]
    ex += [{"page": 1, "text": t, "reason": "repeated on 3 pages", "line": 4}
           for t in ("JOHN", "TEST")]
    rows = grouped_exclusions(ex)
    assert [r["text"] for r in rows] == ["TREASURY/IRS AND OMB", "JOHN TEST"]


@pytest.mark.parametrize("prev,first,want", [
    ([(0, "a"), (2, "b"), (4, 1.0)], [(0, "c"), (2, "d"), (4, 2.0)], True),
    ([(0, "a"), (2, "b"), (4, 1.0)], [(0, "Totals")], False),
    ([(1, "x"), (2, "y"), (3, 1.0)], [(0, "Header"), (5, "p"), (6, "q")], False)])
def test_regular_table_carried_to_next_page_has_no_blank_row(prev, first, want):
    from app.services.excel_organized import _continues_rows
    pr = [{"row": 9, "col": k, "value": v} for k, v in prev]
    cs = [{"row": 0, "col": k, "value": v} for k, v in first]
    assert _continues_rows(pr, cs) is want


@pytest.mark.parametrize("text,want", [
    ("may have to pay the amount in question. While we investigate", True),
    ("Tell us your name and account number (if any).", True),
    ("We cannot try to collect the amount in question, or report you as", True),
    ("Visit our web site at:", False),
    ("ACH DEBIT BLUE RIVER WHOLESALE INV 8841", False),
    ("Card payment Fernwood Coffee", False)])
def test_prose_by_look(text, want):
    import structure_engine as S
    assert S._prose_cell(text) is want


def test_prose_rows_left_out_figure_rows_kept():
    import structure_engine as S
    out = {"pages": [[
        {"row": 0, "col": 0, "text": "We cannot collect the amount in question. While we look", "value": "x"},
        {"row": 0, "col": 1, "text": "•", "value": "•"},
        {"row": 1, "col": 0, "text": "delinquent on that amount.", "value": "x"},
        {"row": 2, "col": 0, "text": "Monthly maintenance fee for the account", "value": "x"},
        {"row": 2, "col": 1, "text": "12.00", "value": 12.0}]], "excluded": [],
        "plan_source": {1: {}}}
    S._prose_out(out)
    assert [c["text"] for c in out["pages"][0]] == ["Monthly maintenance fee for the account",
                                                    "12.00"]
    assert len(out["excluded"]) == 1 and "(3 pieces)" in out["excluded"][0]["text"]
    # the whole paragraph is listed, not its first 80 characters
    assert "delinquent on that amount." in out["excluded"][0]["text"]


@pytest.mark.parametrize("label", ["3 Excess golden parachute payments made to you",
                                   "e Employee's first name and initial last name",
                                   "City or town, state or province, country, and ZIP or foreign"])
def test_a_lone_form_label_is_never_prose(label):
    import structure_engine as S
    out = {"pages": [[{"row": 0, "col": 0, "text": label, "value": label},
                      {"row": 1, "col": 0, "text": "FAST EATS", "value": "FAST EATS"}]],
           "excluded": [], "plan_source": {1: {}}}
    S._prose_out(out)
    assert [c["text"] for c in out["pages"][0]] == [label, "FAST EATS"]


def test_printed_before_helper_kept_but_unused():
    """RUN T9: the rule was reverted (it removed a second statement's header
    and table heading); the helper stays for a narrower rule later."""
    import structure_engine as S
    info = [[(None, ["john", "test"], 0, 0, 9), (None, ["account", "number", "6547"], 0, 0, 9)],
            [(None, ["john", "test", "account", "number", "6547"], 0, 0, 9)]]
    assert S._printed_before(info, 1, ["john", "test", "account", "number", "6547"])
    assert not S._printed_before(info, 1, ["jane", "test"])
    assert not S._printed_before(info, 0, ["john", "test"])


@pytest.mark.parametrize("text", ["Partial payment. Balance of approx. $5,498 remains outstanding.",
                                  "The amounts shown for this box are always $0.00 here.",
                                  "Interest of 12.50 was charged on the unpaid balance."])
def test_a_sentence_with_an_amount_is_never_left_out(text):
    import structure_engine as S
    assert S._prose_cell(text) is False


@pytest.mark.parametrize("lines", [
    ["You must contact us within 60 days after the error appeared.",
     "We will answer within 90 days of your letter."],
    ["Draft policy to be completed by June 30, 2031.", "Memorandum to be prepared for FY 2031 audit.",
     "Bad debt expense in 2030 was material."],
    ["Fees of $12.50 apply after 3 transfers.", "Call 1-800-555-0100 for help."],
])
def test_layout_check_lists_left_out_text_in_full(lines):
    """RUN T9 (value identity): left-out paragraph lines grouped on one Layout
    check row keep every word, so a figure inside them is still readable."""
    from app.services import excel_organized as EO
    ex = [{"page": 1, "line": f"l{i}", "text": t, "reason": "paragraph text not copied"}
          for i, t in enumerate(lines)]
    rows = EO.grouped_exclusions(ex)
    assert len(rows) == 1 and f"({len(lines)} lines)" in rows[0]["text"]
    for t in lines:
        assert t in rows[0]["text"]


@pytest.mark.parametrize("n,footer", [(3, "Report generated: 01/02/2031 User: 4455"),
                                      (4, "Printed by ledger system run 77"),
                                      (5, "Confidential - prepared 03/04/2031")])
def test_a_repeated_footer_is_kept_once_after_the_last_row(tmp_path, n, footer):
    """RUN T9 (4.3): a report footer printed at the foot of every page is
    kept ONCE, on the last page - never between the rows of a table carried
    over the page break."""
    import perception as P
    import structure_engine as S
    from tests import t1_pdf
    pages = []
    for k in range(n):
        it = [{"x": 40, "y": 700, "text": "Invoice", "size": 9},
              {"x": 300, "y": 700, "text": "Amount", "size": 9}]
        for j in range(5):
            it += [{"x": 40, "y": 680 - 14 * j, "text": f"INV-{k}{j:02d}", "size": 9},
                   {"x": 300, "y": 680 - 14 * j, "text": f"{10 * k + j + 1}.50", "size": 9}]
        it.append({"x": 40, "y": 40, "text": footer, "size": 7})
        pages.append(it)
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "f.pdf", pages)))
    cells = [dict(c, _p=i) for i, pg in enumerate(lay["pages"]) for c in pg]
    foot = [c for c in cells if str(c["text"]).split()[0] == footer.split()[0]]
    assert len({c["_p"] for c in foot}) == 1 and foot[0]["_p"] == len(lay["pages"]) - 1
    last_row = max(c["row"] for c in cells if c["_p"] == foot[0]["_p"] and str(c["text"]).startswith("INV-"))
    assert foot[0]["row"] > last_row
