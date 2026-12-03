"""RUN T14 (AUD part 2): five NEW documents made by a script - not from the
corpus, of types or styles the corpus does not have - to test that the
layout rules are general. All names, numbers and addresses are invented.

    backend\\.venv\\Scripts\\python.exe tools\\t14_new_docs.py OUT_DIR

1 invoice         - two address blocks side by side, item table, totals block
2 utility bill    - grey-barred summary box, meter table, charge list,
                    a dashed tear-off remittance stub
3 payslip         - earnings and deductions panels SIDE BY SIDE, each with
                    its own columns; employee grid; net pay box
4 bank statement  - LANDSCAPE, Courier, no rules at all, debit/credit/
                    balance columns, a balance printed with a trailing minus
5 purchase order  - every cell ruled (a full grid), signature lines
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_t12_as_printed import make_pdf  # noqa: E402

from pdfminer.fontmetrics import FONT_METRICS  # noqa: E402

_BASE = {"R": "Helvetica", "B": "Helvetica-Bold", "M": "Courier"}


def width(text, size, font="R"):
    """The printed width from the font's own metrics (the ones the reader
    uses), so right-aligned text really ends on one x - as a layout program
    puts it (RUN T14 V2: an estimate left right edges up to 4 pt apart)."""
    w = FONT_METRICS[_BASE[font]][1]
    return size * sum(w.get(ch, 556) for ch in text) / 1000.0


def rt(x, y, size, text, font="R"):
    """Right-aligned text ending at x."""
    return ("t", round(x - width(text, size, font), 2), y, size, text, font)


def invoice():
    it = [("t", 40, 740, 20, "Brightwater Studio", "B"),
          ("t", 40, 724, 9, "88 Quarry Lane, Fenmoor, OR 97001", "R"),
          rt(572, 740, 22, "INVOICE", "B"),
          rt(500, 716, 9, "Invoice No.", "B"), rt(572, 716, 9, "BW-3317"),
          rt(500, 704, 9, "Issue date", "B"), rt(572, 704, 9, "03/14/2026"),
          rt(500, 692, 9, "Due date", "B"), rt(572, 692, 9, "04/13/2026"),
          ("t", 40, 660, 9, "BILL TO", "B"), ("t", 300, 660, 9, "SHIP TO", "B"),
          ("t", 40, 646, 10, "Lindqvist Outdoor Co.", "R"), ("t", 300, 646, 10, "Lindqvist Warehouse 2", "R"),
          ("t", 40, 634, 10, "410 Harbor Road", "R"), ("t", 300, 634, 10, "12 Mill Street", "R"),
          ("t", 40, 622, 10, "Port Avery, WA 98012", "R"), ("t", 300, 622, 10, "Kessel, WA 98020", "R"),
          ("f", 40, 586, 532, 16, (0.15, 0.3, 0.45)),
          ("raw", "1 1 1 rg BT /FB 9 Tf 1 0 0 1 46 591 Tm (Description) Tj ET 0 0 0 rg"),
          ("raw", "1 1 1 rg BT /FB 9 Tf 1 0 0 1 340 591 Tm (Qty) Tj ET 0 0 0 rg"),
          ("raw", "1 1 1 rg BT /FB 9 Tf 1 0 0 1 420 591 Tm (Unit price) Tj ET 0 0 0 rg"),
          ("raw", "1 1 1 rg BT /FB 9 Tf 1 0 0 1 528 591 Tm (Amount) Tj ET 0 0 0 rg")]
    rows = [("Brand identity workshop (2 days)", "1", "2,400.00", "2,400.00"),
            ("Logo refinement rounds", "3", "350.00", "1,050.00"),
            ("Printed sample kit", "12", "18.50", "222.00"),
            ("Courier delivery", "1", "45.00", "45.00"),
            ("Discount - returning client", "1", "(200.00)", "(200.00)")]
    y = 570
    for d, q, u, a in rows:
        it += [("t", 46, y, 10, d, "R"), rt(358, y, 10, q), rt(466, y, 10, u), rt(566, y, 10, a),
               ("l", 40, y - 5, 572, y - 5, 0.3)]
        y -= 20
    it += [rt(466, y - 10, 10, "Subtotal", "B"), rt(566, y - 10, 10, "3,517.00"),
           rt(466, y - 26, 10, "Sales tax 8.5%", "B"), rt(566, y - 26, 10, "298.95"),
           ("l", 380, y - 34, 572, y - 34, 1.0),
           rt(466, y - 48, 12, "Total due", "B"), rt(566, y - 48, 12, "$3,815.95", "B"),
           ("t", 40, 120, 9, "Payment terms: net 30 days. Please quote the invoice number with your payment.", "R"),
           ("t", 40, 106, 9, "Bank transfer to account 4471 0098 2231, sort code 20-44-19.", "R")]
    return it, 612.0, 792.0


def utility():
    it = [("t", 40, 744, 18, "Northvale Power & Water", "B"),
          ("t", 40, 728, 9, "Customer service 1-800-555-0142", "R"),
          ("b", 340, 680, 232, 76),
          ("f", 340, 740, 232, 16, (0.85, 0.85, 0.85)),
          ("t", 346, 745, 9, "ACCOUNT SUMMARY", "B"),
          ("t", 346, 726, 9, "Account number", "R"), rt(566, 726, 9, "7730-1182-04"),
          ("t", 346, 712, 9, "Billing period", "R"), rt(566, 712, 9, "02/01/2026 - 02/28/2026"),
          ("t", 346, 698, 9, "Amount due", "B"), rt(566, 698, 9, "$142.37", "B"),
          ("t", 346, 685, 9, "Due by", "R"), rt(566, 685, 9, "03/20/2026"),
          ("t", 40, 700, 10, "Mara Okafor", "R"), ("t", 40, 688, 10, "27 Birch Terrace, Apt 3", "R"),
          ("t", 40, 676, 10, "Northvale, MN 55401", "R"),
          ("t", 40, 640, 11, "Meter readings", "B"),
          ("l", 40, 634, 572, 634, 0.8)]
    for x, h in ((40, "Meter"), (180, "Service"), (330, "Previous"), (420, "Current"), (500, "Usage")):
        it.append(("t", x, 622, 9, h, "B"))
    y = 606
    for m, s, p, c, u in (("E-55190", "Electricity", "41,208", "41,826", "618 kWh"),
                          ("W-20077", "Water", "1,932", "1,971", "39 m3")):
        it += [("t", 40, y, 9, m, "R"), ("t", 180, y, 9, s, "R"), rt(370, y, 9, p), rt(460, y, 9, c),
               rt(560, y, 9, u)]
        y -= 14
    it += [("t", 40, 560, 11, "Charges this period", "B"), ("l", 40, 554, 572, 554, 0.8)]
    y = 540
    for lab, amt in (("Electricity supply 618 kWh at 0.1420", "87.76"),
                     ("Water supply 39 m3 at 0.9100", "35.49"), ("Service charge", "12.00"),
                     ("State energy levy", "4.12"), ("Credit from last bill", "-5.00"),
                     ("Late payment fee", "8.00")):
        it += [("t", 40, y, 10, lab, "R"), rt(566, y, 10, amt)]
        y -= 15
    it += [("l", 420, y + 6, 572, y + 6, 0.8), ("t", 40, y - 8, 10, "Total amount due", "B"),
           rt(566, y - 8, 10, "142.37", "B"),
           ("raw", "[4 3] 0 d 0.6 w 30 180 m 582 180 l S [] 0 d"),
           ("t", 40, 186, 7, "Please detach and return this portion with your payment", "R"),
           ("t", 40, 160, 11, "REMITTANCE", "B"),
           ("t", 40, 144, 9, "Account number", "R"), ("t", 150, 144, 9, "7730-1182-04", "R"),
           ("t", 40, 130, 9, "Amount due", "R"), ("t", 150, 130, 9, "$142.37", "R"),
           ("t", 40, 116, 9, "Amount enclosed", "R"), ("l", 150, 114, 260, 114, 0.5),
           ("t", 340, 144, 9, "Northvale Power & Water", "R"), ("t", 340, 132, 9, "PO Box 9001", "R"),
           ("t", 340, 120, 9, "Northvale, MN 55480", "R")]
    return it, 612.0, 792.0


def payslip():
    it = [("t", 40, 750, 16, "Kestrel Logistics Ltd", "B"), rt(572, 750, 14, "PAYSLIP", "B"),
          ("b", 40, 680, 532, 56)]
    grid = (("Employee", "Tomas Reyes", "Employee ID", "E-04417"),
            ("Department", "Fleet Planning", "Pay period", "03/01/2026 - 03/15/2026"),
            ("Tax code", "1257L", "Pay date", "03/20/2026"))
    y = 722
    for a, b, c, d in grid:
        it += [("t", 46, y, 9, a, "B"), ("t", 130, y, 9, b, "R"),
               ("t", 310, y, 9, c, "B"), ("t", 390, y, 9, d, "R")]
        y -= 16
    it += [("l", 304, 680, 304, 736, 0.5)]
    # earnings panel (left) and deductions panel (right), side by side
    it += [("b", 40, 470, 262, 190), ("b", 310, 470, 262, 190),
           ("f", 40, 644, 262, 16, (0.2, 0.2, 0.2)), ("f", 310, 644, 262, 16, (0.2, 0.2, 0.2)),
           ("raw", "1 1 1 rg BT /FB 9 Tf 1 0 0 1 46 649 Tm (EARNINGS) Tj ET 0 0 0 rg"),
           ("raw", "1 1 1 rg BT /FB 9 Tf 1 0 0 1 316 649 Tm (DEDUCTIONS) Tj ET 0 0 0 rg")]
    for x, h in ((46, "Description"), (140, "Hours"), (180, "Rate"), (240, "Current"), (276, "YTD")):
        pass
    it += [("t", 46, 630, 8, "Description", "B"), rt(170, 630, 8, "Hours", "B"), rt(210, 630, 8, "Rate", "B"),
           rt(255, 630, 8, "Current", "B"), rt(298, 630, 8, "YTD", "B"),
           ("t", 316, 630, 8, "Description", "B"), rt(510, 630, 8, "Current", "B"), rt(568, 630, 8, "YTD", "B")]
    y = 614
    for d, h, r, c, ytd in (("Basic pay", "80.00", "21.50", "1,720.00", "8,600.00"),
                            ("Overtime", "6.50", "32.25", "209.63", "741.75"),
                            ("Night shift", "12.00", "3.00", "36.00", "180.00"),
                            ("Bonus", "", "", "150.00", "150.00")):
        it += [("t", 46, y, 8, d, "R"), rt(255, y, 8, c), rt(298, y, 8, ytd)]
        if h:
            it += [rt(170, y, 8, h), rt(210, y, 8, r)]
        y -= 14
    y2 = 614
    for d, c, ytd in (("Income tax", "312.40", "1,540.20"), ("National insurance", "151.82", "748.10"),
                      ("Pension 5%", "105.78", "522.60"), ("Union dues", "12.00", "60.00")):
        it += [("t", 316, y2, 8, d, "R"), rt(510, y2, 8, c), rt(568, y2, 8, ytd)]
        y2 -= 14
    it += [("l", 40, 500, 302, 500, 0.5), ("t", 46, 486, 9, "Gross pay", "B"), rt(255, 486, 9, "2,115.63", "B"),
           ("l", 310, 500, 572, 500, 0.5), ("t", 316, 486, 9, "Total deductions", "B"),
           rt(510, 486, 9, "582.00", "B"),
           ("b", 380, 420, 192, 34), ("t", 388, 440, 9, "NET PAY", "B"), rt(564, 432, 14, "1,533.63", "B"),
           ("t", 40, 440, 8, "Paid by bank transfer to account ending 0931", "R")]
    return it, 612.0, 792.0


def bank():
    w, h = 792.0, 612.0
    it = [("t", 40, 570, 12, "HARROW MUTUAL SAVINGS", "M"),
          ("t", 40, 556, 9, "STATEMENT OF ACCOUNT        PERIOD 01-JAN-2026 TO 31-JAN-2026", "M"),
          ("t", 40, 540, 9, "ACCOUNT 0044-918273       MR P. ADEYEMI       SHEET 1 OF 1", "M"),
          ("t", 40, 510, 9, "DATE", "M"), ("t", 120, 510, 9, "PARTICULARS", "M"),
          rt(560, 510, 9, "DEBIT", "M"), rt(650, 510, 9, "CREDIT", "M"), rt(750, 510, 9, "BALANCE", "M")]
    rows = (("01JAN26", "BALANCE BROUGHT FORWARD", "", "", "1,204.55"),
            ("03JAN26", "CARD 4412 GROCER MARKET", "86.20", "", "1,118.35"),
            ("07JAN26", "TRANSFER FROM SAVINGS", "", "500.00", "1,618.35"),
            ("12JAN26", "RENT STANDING ORDER", "1,450.00", "", "168.35"),
            ("19JAN26", "CARD 4412 RAIL TICKET", "212.80", "", "44.45-"),
            ("23JAN26", "OVERDRAFT FEE", "15.00", "", "59.45-"),
            ("28JAN26", "SALARY KESTREL LOGISTICS", "", "1,533.63", "1,474.18"),
            ("31JAN26", "BALANCE CARRIED FORWARD", "", "", "1,474.18"))
    y = 494
    for d, p, de, cr, bal in rows:
        it += [("t", 40, y, 9, d, "M"), ("t", 120, y, 9, p, "M"), rt(750, y, 9, bal, "M")]
        if de:
            it.append(rt(560, y, 9, de, "M"))
        if cr:
            it.append(rt(650, y, 9, cr, "M"))
        y -= 14
    it += [("t", 40, y - 20, 9, "TOTAL DEBITS     1,764.00     TOTAL CREDITS     2,033.63", "M"),
           ("t", 40, y - 34, 8, "A balance followed by - is overdrawn.", "M")]
    return it, w, h


def purchase_order():
    it = [("t", 40, 748, 18, "PURCHASE ORDER", "B"),
          ("b", 380, 716, 192, 44), ("l", 380, 738, 572, 738, 0.5), ("l", 470, 716, 470, 760, 0.5),
          ("t", 386, 746, 9, "PO number", "B"), ("t", 476, 746, 9, "PO-88104", "R"),
          ("t", 386, 724, 9, "Order date", "B"), ("t", 476, 724, 9, "02/09/2026", "R"),
          ("b", 40, 620, 262, 80), ("b", 310, 620, 262, 80),
          ("l", 40, 684, 302, 684, 0.5), ("l", 310, 684, 572, 684, 0.5),
          ("t", 46, 689, 9, "VENDOR", "B"), ("t", 316, 689, 9, "DELIVER TO", "B"),
          ("t", 46, 670, 9, "Corvid Fasteners Inc.", "R"), ("t", 316, 670, 9, "Kestrel Logistics Ltd", "R"),
          ("t", 46, 656, 9, "5 Anvil Park", "R"), ("t", 316, 656, 9, "Depot 4, Gate B", "R"),
          ("t", 46, 642, 9, "Ironbridge, OH 43001", "R"), ("t", 316, 642, 9, "Kessel, WA 98020", "R")]
    xs = [40, 80, 300, 360, 440, 572]
    heads = ["Line", "Item and description", "Qty", "Unit cost", "Line total"]
    rows = [("1", "M8 hex bolts, zinc (box of 200)", "15", "24.90", "373.50"),
            ("2", "M8 nylon lock nuts (box of 200)", "15", "11.40", "171.00"),
            ("3", "Washer assortment kit", "4", "38.75", "155.00"),
            ("4", "Thread locker, 50 ml", "10", "7.20", "72.00")]
    top, rh = 590, 20
    n = len(rows) + 1
    for k in range(n + 1):
        it.append(("l", xs[0], top - k * rh, xs[-1], top - k * rh, 0.6))
    for x in xs:
        it.append(("l", x, top, x, top - n * rh, 0.6))
    for i, hd in enumerate(heads):
        it.append(("t", xs[i] + 4, top - 14, 9, hd, "B"))
    for r, row in enumerate(rows, 1):
        y = top - r * rh - 14
        it += [("t", xs[0] + 4, y, 9, row[0], "R"), ("t", xs[1] + 4, y, 9, row[1], "R")]
        for i in (2, 3, 4):
            it.append(rt(xs[i + 1] - 4, y, 9, row[i]))
    yb = top - n * rh
    it += [("b", 360, yb - 60, 212, 60), ("l", 360, yb - 20, 572, yb - 20, 0.5),
           ("l", 360, yb - 40, 572, yb - 40, 0.5), ("l", 440, yb - 60, 440, yb, 0.5)]
    for k, (lab, val) in enumerate((("Subtotal", "771.50"), ("Freight", "40.00"), ("Order total", "811.50"))):
        y = yb - 14 - 20 * k
        it += [("t", 364, y, 9, lab, "B"), rt(568, y, 9, val, "B" if k == 2 else "R")]
    it += [("l", 40, 300, 220, 300, 0.5), ("t", 40, 288, 8, "Requested by", "R"),
           ("l", 300, 300, 480, 300, 0.5), ("t", 300, 288, 8, "Approved by", "R"),
           ("t", 40, 250, 8, "Quote the PO number on every invoice and delivery note.", "R")]
    return it, 612.0, 792.0


DOCS = {"new_invoice": invoice, "new_utility_bill": utility, "new_payslip": payslip,
        "new_bank_statement": bank, "new_purchase_order": purchase_order}


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, fn in DOCS.items():
        items, w, h = fn()
        make_pdf(out / f"{name}.pdf", items, w=w, h=h)
        print(out / f"{name}.pdf")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
