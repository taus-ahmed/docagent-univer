"""RUN T17, phase 4: six files an accountant might send as a template - a
summary sheet over two tables, formulas over a table, DD/MM/YYYY, AED and USD
formats, merged title rows, an Excel Table. Each is imported, filled from a
drawn PDF and opened again."""
import datetime as dt

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.table import Table, TableStyleInfo

from tests.test_t16_template_import import BOLD, GREY, _bytes, _cells, _new, _read, _write
from app.services.template_import import import_file

WHITE, NAVY = Font(bold=True, color="FFFFFFFF"), PatternFill("solid", fgColor="FF1F3864")


def _heads(ws, row):
    for c in ws[row]:
        if c.value is not None:
            c.font, c.fill = BOLD, GREY


def _grid(wb, name="file.xlsx"):
    return import_file(name, _bytes(wb))["grid"]


def test_a_summary_sheet_over_two_table_sheets(tmp_path):
    wb, s = _new([["Practice name", None], ["Total sales", "=SUM(Sales!C2:C3)"], ["Total costs", "=SUM(Costs!B2:B3)"],
                  ["Profit", "=B2-B3"]], title="Summary")
    for r in range(1, 5):
        s.cell(r, 1).font = BOLD
    for name, head, rows in (("Sales", ["Date", "Customer", "Net"], [["01/02/2025", "Example", 1], ["02/02/2025", "Example", 2]]),
                             ("Costs", ["Supplier", "Paid"], [["Example", 3], ["Example", 4]])):
        w = wb.create_sheet(name)
        for r in [head, *rows]:
            w.append(r)
        _heads(w, 1)
    g = _grid(wb)
    doc = _read(tmp_path, g, {"Practice name": "Rowan and Co"}, {
        ("Date", "Customer", "Net"): [("14/03/2026", "Alder", "100.00"), ("15/03/2026", "Birch", "50.50"), ("28/03/2026", "Cedar", "9.25")],
        ("Supplier", "Paid"): [("Dune Power", "20.00")]})
    out, _n = _write([doc], g)
    assert out.sheetnames == ["Summary", "Sales", "Costs"] and out["Summary"]["B1"].value == "Rowan and Co"
    assert [out["Summary"].cell(r, 2).value for r in (2, 3, 4)] == ["=SUM('Sales'!C2:C4)", "=SUM('Costs'!B2:B2)", "=B2-B3"]
    assert [r[1:3] for r in _cells(out["Sales"])[1:]] == [["Alder", 100], ["Birch", 50.5], ["Cedar", 9.25]]
    assert [r[:2] for r in _cells(out["Costs"])[1:2]] == [["Dune Power", 20]]


def test_formulas_beside_and_under_a_table(tmp_path):
    wb, ws = _new([["Client ledger"], [], ["Invoice", "Net", "VAT 5%", "Gross"], ["E1", 100, "=ROUND(B4*0.05,2)", "=B4+C4"],
                   ["E2", 200, "=ROUND(B5*0.05,2)", "=B5+C5"], ["Totals", "=SUM(B4:B5)", "=SUM(C4:C5)", "=SUM(D4:D5)"],
                   ["Average", "=AVERAGE(B4:B5)"]], [3, 6])
    ws.merge_cells("A1:D1")
    g = _grid(wb)
    rows = [("INV-1", "10.00"), ("INV-2", "20.00"), ("INV-3", "30.00")]
    ws = _write([_read(tmp_path, g, {}, {("Invoice", "Net"): rows})], g)[0]["Data"]
    assert [ws.cell(r, 3).value for r in (4, 5, 6)] == [f"=ROUND(B{r}*0.05,2)" for r in (4, 5, 6)]
    assert [ws.cell(r, 4).value for r in (4, 5, 6)] == [f"=B{r}+C{r}" for r in (4, 5, 6)]
    assert [ws.cell(7, c).value for c in range(1, 5)] == ["Totals", "=SUM(B4:B6)", "=SUM(C4:C6)", "=SUM(D4:D6)"]
    assert ws["B8"].value == "=AVERAGE(B4:B6)" and "A1:D1" in [str(m) for m in ws.merged_cells.ranges]


def test_dates_written_day_first(tmp_path):
    wb, ws = _new([["Paid on", "Payee", "Amount"], [dt.date(2025, 2, 13), "Example", 1.5]], [1])
    ws["A2"].number_format = "dd/mm/yyyy"
    g = _grid(wb)
    rows = [("14/03/2026", "Alder", "1.00"), ("03/04/2026", "Birch", "2.00"), ("28/04/2026", "Cedar", "3.00")]
    ws = _write([_read(tmp_path, g, {}, {("Paid on", "Payee", "Amount"): rows})], g)[0]["Data"]
    # 14/03 and 28/04 fix the order: 03/04 is 3 April
    assert [ws.cell(r, 1).value for r in (2, 3, 4)] == [dt.datetime(2026, 3, 14), dt.datetime(2026, 4, 3), dt.datetime(2026, 4, 28)]
    assert {ws.cell(r, 1).number_format for r in (2, 3, 4)} == {"dd/mm/yyyy"}


def test_dirham_and_dollar_columns(tmp_path):
    wb, ws = _new([["Supplier", "Amount AED", "Amount USD"], ["Example", 1, 2]], [1])
    ws["B2"].number_format, ws["C2"].number_format = '"AED" #,##0.00', '[$$-409]#,##0.00'
    g = _grid(wb)
    rows = [("Palm Traders", "AED 3,672.50", "$1,000.00"), ("Creek Stores", "AED 18.36", "$5.00")]
    out, _n = _write([_read(tmp_path, g, {}, {("Supplier", "Amount AED", "Amount USD"): rows})], g)
    ws = out["Data"]
    assert [[ws.cell(r, c).value for c in (2, 3)] for r in (2, 3)] == [[3672.5, 1000], [18.36, 5]]
    assert all("AED" in ws.cell(r, 2).number_format and "$" not in ws.cell(r, 2).number_format.replace("[$", "[") for r in (2, 3))
    assert all("$" in ws.cell(r, 3).number_format and "AED" not in ws.cell(r, 3).number_format for r in (2, 3))


def test_merged_title_rows_and_fields_over_a_table(tmp_path):
    wb, ws = _new([["ROWAN AND CO, CHARTERED ACCOUNTANTS"], ["Payment schedule"], [], ["Client name", None], ["Period", None], [],
                   ["No", "Vendor", "Due", "Amount"], [1, "Example", "x", 1]], [7])
    for r in (1, 2):
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
        ws.cell(r, 1).alignment, ws.cell(r, 1).font, ws.cell(r, 1).fill = Alignment(horizontal="center"), WHITE, NAVY
    ws["A4"].font = ws["A5"].font = BOLD
    g = _grid(wb)
    doc = _read(tmp_path, g, {"Client name": "Harbour Foods", "Period": "March 2026"},
                {("No", "Vendor", "Due", "Amount"): [("1", "Alder", "2026-04-01", "12.00"), ("2", "Birch", "2026-04-02", "13.00")]})
    ws = _write([doc], g)[0]["Data"]
    assert ws["A1"].value.startswith("ROWAN") and ws["A1"].fill.fgColor.rgb == "FF1F3864" and ws["A1"].font.b
    assert {"A1:D1", "A2:D2"} <= {str(m) for m in ws.merged_cells.ranges}
    assert ws["B4"].value == "Harbour Foods" and "March 2026" in str(ws["B5"].value) or ws["B5"].value == dt.datetime(2026, 3, 1)
    assert [[ws.cell(r, c).value for c in (2, 4)] for r in (8, 9)] == [["Alder", 12], ["Birch", 13]]


def test_an_excel_table_with_a_calculated_column(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Journal"
    for r in (["Account", "Debit", "Credit", "Net"], ["Example", 1, 2, "=B2-C2"], ["Example", 3, 4, "=B3-C3"]):
        ws.append(r)
    t = Table(displayName="Journal1", ref="A1:D3")
    t.tableStyleInfo = TableStyleInfo(name="TableStyleLight9", showRowStripes=True)
    ws.add_table(t)
    g = _grid(wb)
    rows = [("Rent", "500.00", "0.00"), ("Bank", "0.00", "500.00"), ("Fees", "7.50", "0.00")]
    ws = _write([_read(tmp_path, g, {}, {("Account", "Debit", "Credit"): rows})], g)[0]["Journal"]
    assert [ws.cell(r, 1).value for r in (2, 3, 4)] == ["Rent", "Bank", "Fees"]
    assert [ws.cell(r, 4).value for r in (2, 3, 4)] == ["=B2-C2", "=B3-C3", "=B4-C4"]
