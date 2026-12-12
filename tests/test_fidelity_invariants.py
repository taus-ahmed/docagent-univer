"""RUN T20 phase 0: the fidelity RATCHET and the checker's detector tests.

The ratchet builds Organized and As Printed of a small FIXED subset of the DEV
set (real documents committed in the repo, digital, quick) with today's code,
measures every invariant (backend/engine/fidelity_invariants.py) and fails when
any invariant is WORSE than its recorded value in
tests/fixtures/fidelity_ratchet.json. Tighten after every phase:

    backend\\.venv\\Scripts\\python.exe tests\\test_fidelity_invariants.py --record

The detector tests below use tiny hand-made inputs; they test ONE detector of
the checker each and are never proof that a layout fix is general."""
from __future__ import annotations

import contextlib
import datetime as dt
import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
RATCHET = ROOT / "tests" / "fixtures" / "fidelity_ratchet.json"
SUBSET = ["tests/test_pdfs/round2/bank-statement-sample.pdf",
          "tests/test_pdfs/round2/SampleBill.pdf",
          "tests/test_pdfs/round2/feb2225.pdf",
          "tests/test_pdfs/round2/201403_cfpb_closing-disclosure_cover-H25B.pdf"]


def _boot():
    sys.path.insert(0, str(ROOT))
    from tests.harness import bootstrap as bs
    with contextlib.redirect_stdout(io.StringIO()):
        bs.bootstrap()


def measure_subset() -> dict:
    """{document: {"organized": {I: n}, "as_printed": {I: n}, "I17": n}}"""
    _boot()
    import openpyxl
    import perception as P
    import fidelity_invariants as FI
    from app.services.excel_cells import _add_review_legend
    from app.services.excel_organized import structure_result
    out = {}
    for rel in SUBSET:
        p = ROOT / rel
        with contextlib.redirect_stdout(io.StringIO()):
            pages = P.read_document(p)["pages"]
        books, row = {}, {}
        for rend, kind in (("regular", "organized"), ("as_printed", "as_printed")):
            with contextlib.redirect_stdout(io.StringIO()):
                wb, n, _missed = structure_result([(p.name, None, str(p))], renderer=rend)
                _add_review_legend(wb, [])
            buf = io.BytesIO()
            from app.services import excel_ignore
            excel_ignore.save(wb, buf)           # measured as the user gets it: saved, read back
            wb = openpyxl.load_workbook(io.BytesIO(buf.getvalue()))
            books[kind] = wb
            row[kind] = {k: r["breaches"] for k, r in FI.measure(pages, wb, names=[p.name], kind=kind).items()}
        row["I17"] = FI.cross(books["organized"], books["as_printed"])["breaches"]
        out[rel] = row
    return out


@pytest.fixture(scope="module")
def measured():
    if not all((ROOT / r).exists() for r in SUBSET):
        pytest.skip("ratchet documents not on disk")
    return measure_subset()


def test_ratchet_no_invariant_worse(measured):
    want = json.loads(RATCHET.read_text(encoding="utf-8"))
    worse = []
    for doc, row in measured.items():
        rec = want[doc]
        for kind in ("organized", "as_printed"):
            for k, n in row[kind].items():
                if n > rec[kind].get(k, 0):
                    worse.append(f"{doc} {kind} {k}: {n} > {rec[kind].get(k, 0)}")
        if row["I17"] > rec["I17"]:
            worse.append(f"{doc} I17: {row['I17']} > {rec['I17']}")
    assert not worse, "\n".join(worse)


# ------------------------------------------------------------ detector tests
def _fi():
    _boot()
    import fidelity_invariants as FI
    return FI


def test_display_applies_the_number_format():
    FI = _fi()
    assert FI.display(1234.5, '"$"#,##0.00') == "$1,234.50"
    assert FI.display(-1234.5, '#,##0.00;(#,##0.00)') == "(1,234.50)"
    assert FI.display(0.125, "0.0%") == "12.5%"
    assert FI.display(7750, "General") == "7750"
    assert FI.display(dt.datetime(2024, 3, 5), "mm/dd/yyyy") == "03/05/2024"
    assert FI.display(dt.datetime(2024, 3, 5), "m/d/yy") == "3/5/24"
    assert FI.display(10.0, '[$$-409]#,##0.00') == "$10.00"


def test_types_detector():
    FI = _fi()
    for t in ("1,234.56", "$12.00", "(45.10)", "12.5%", "3/14/2024", "45.10-"):
        assert FI.is_quantity_or_date_text(t), t
    for t in ("6547", "000123456", "-", "Total", "Box 12a", "123-45-6789"):
        assert not FI.is_quantity_or_date_text(t), t


def test_i15_yearless_date_is_text_by_decision():
    """Owner decision (T21): a day and month with no year stays text as
    printed, so I15 does not count it; a full date or an amount as text
    still breaches."""
    from openpyxl import Workbook
    FI = _fi()
    ws = Workbook().active
    R = {"printed": set(), "page_tokens": set()}
    for t, want in (("04/06", []), ("3/16", []), ("3/14/2024", ["I15"]), ("$12.00", ["I15"])):
        ws["A1"] = t
        got = [k for k, _e in FI.cell_checks(ws, ws["A1"], R, set(), have_pages=False)]
        assert got == want, (t, got)


def _page(words):
    out = []
    for i, (t, x0, top) in enumerate(words):
        out.append({"id": f"w{i}", "text": t, "x0": x0, "x1": x0 + 6 * len(t), "top": top, "bottom": top + 10,
                    "size": 10, "bold": False, "origin": "text"})
    return [{"page": 1, "words": out, "removed": [], "quality": {"source": "text"}}]


def test_merged_number_and_lone_line_detectors():
    import openpyxl
    FI = _fi()
    pages = _page([("Balance", 50, 100), ("1,234.50", 300, 100), ("Fees", 50, 120), ("12.00", 312, 120)])
    wb = openpyxl.Workbook()
    ws = wb.active
    ws["A1"], ws["C1"] = "Balance", 1234.5
    ws["C1"].number_format = "#,##0.00"
    ws.merge_cells("C1:D1")
    ws["A3"], ws["C3"] = "Fees", 12.0
    ws["C3"].number_format = "0.00"
    res = FI.measure(pages, wb, kind="as_printed")
    assert res["I11"]["breaches"] == 1            # the merged number
    assert res["I5"]["breaches"] == 0
    assert res["I2"]["breaches"] == 0             # 1,234.50 and 12.00 are shown as printed
    assert res["I19"]["breaches"] == 0


def test_invented_word_and_junk_detectors():
    import openpyxl
    FI = _fi()
    pages = _page([("Deposit", 50, 100), ("131.00", 300, 100)])
    wb = openpyxl.Workbook()
    ws = wb.active
    ws["A1"] = "Deposit not checked"
    ws["A2"] = "≈≈ ≈"
    res = FI.measure(pages, wb, kind="organized")
    assert res["I3"]["breaches"] == 1             # "checked" is not printed ("not" is a system word)
    assert res["I7"]["breaches"] == 1
    assert res["I19"]["breaches"] == 1            # 131.00 printed, not in the file as a value


def test_flag_on_a_correct_total_detector():
    import openpyxl
    from openpyxl.comments import Comment
    FI = _fi()
    pages = _page([("1", 300, 100)])
    wb = openpyxl.Workbook()
    ws = wb.active
    for r, v in enumerate((298583, 38914, 4500, 341997), start=1):
        ws.cell(r, 2, v)
    ws["B4"].comment = Comment("check: column does not add up", "x")
    res = FI.measure(pages, wb, kind="organized")
    assert res["I8"]["breaches"] == 0             # RUN T20 P7: a note on an unfilled cell is not a mark
    from openpyxl.styles import PatternFill
    ws["B4"].fill = PatternFill(fill_type="solid", fgColor="FFFFC7CE")   # 255: red, "Low"
    res = FI.measure(pages, wb, kind="organized")
    assert res["I8"]["breaches"] == 1


def test_silent_picture_page_detector():
    import openpyxl
    FI = _fi()
    pages = _page([("Total", 50, 100), ("12.00", 300, 100)])
    pages.append({"page": 2, "words": [], "removed": [], "quality": {"source": "text", "image_share": 0.9}})
    wb = openpyxl.Workbook()
    ws = wb.active
    ws["A1"], ws["B1"] = "Total", 12.0
    ws["B1"].number_format = "0.00"
    wb.create_sheet("Legend")["A1"] = "Nothing needs review"
    res = FI.measure(pages, wb, kind="organized")
    assert res["I1"]["unread_pages"] == [2]
    assert res["I9"]["breaches"] == 1
    wb.create_sheet("Layout check")["A1"] = "Page 2 is a picture and was not read"
    assert FI.measure(pages, wb, kind="organized")["I1"]["breaches"] == 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--record" in sys.argv:
        m = measure_subset()
        RATCHET.write_text(json.dumps(m, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
        print("recorded", {d: {k: sum(v.values()) if isinstance(v, dict) else v for k, v in r.items()}
                           for d, r in m.items()})
    elif "--tighten" in sys.argv:
        # RUN T20: lower a recorded value only; a worse value is never written
        m = measure_subset()
        want = json.loads(RATCHET.read_text(encoding="utf-8"))
        changed = []
        for d, row in m.items():
            for kind in ("organized", "as_printed"):
                for k, n in row[kind].items():
                    old = want[d][kind].get(k, 0)
                    if n < old:
                        want[d][kind][k] = n
                        changed.append(f"{Path(d).name} {kind} {k}: {old} -> {n}")
            if row["I17"] < want[d]["I17"]:
                changed.append(f"{Path(d).name} I17: {want[d]['I17']} -> {row['I17']}")
                want[d]["I17"] = row["I17"]
        RATCHET.write_text(json.dumps(want, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
        print("tightened", len(changed))
        for x in changed:
            print("  ", x)
