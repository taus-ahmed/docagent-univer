"""Blind set v2, reportlab pages: three layouts (v 3-5) per shape."""
from __future__ import annotations

import datetime as dt

from shapes_html import CO, ITEMS, PEOPLE, STREET, TOWN, TX


def M(d, v, sym=False):
    return (d.money(v, sym), round(v, 2))


def DT(d, day):
    return (d.date(day), day)


def mess(d, footer=None, stray=None, wm=None):
    if wm:
        d.c.saveState()
        d.c.setFillGray(.9)
        d.c.setFont("Helvetica-Bold", 64)
        d.c.translate(120, 300)
        d.c.rotate(32)
        d.c.drawString(0, 0, wm)
        d.c.restoreState()
        d.strings.append({"page": d.page, "text": wm, "bold": True, "size": 64, "box": [120, 400, 400, 460]})
    if footer:
        d.t(50, d.H - 22, footer, 6.5)
    if stray:
        d.t(d.W - 40, 24, stray, 6.5, align="r")


def s1(d, v):
    r = d.rng
    yr, name, idn = r.choice([2023, 2024, 2025]), r.choice(PEOPLE), f"{r.randrange(10,99)}-{r.randrange(10**6,10**7)}"
    caps = r.sample(["Lottery receipts", "Agency fees", "Harbour dues", "Duty withheld", "Training grant", "Excise paid", "Hire income", "Storage relief", "Export rebate", "Port levy"], 6)
    blank = set(r.sample(range(6), 1))
    amts = [None if i in blank else d.amt(100, 40000) for i in range(6)]
    d.absent += [{"label": caps[i], "printed": True} for i in blank]
    title = ["Harbour Duty Return", "Exporter Certificate", "Agent Income Slip"][v - 3]

    def one(y, first=True):
        d.t(50, y, title, 13, bold=True)
        d.t(460, y, "Period year", 8)
        d.t(530, y, str(yr), 11, bold=True)
        for i, (l, t, k) in enumerate((("Trader", name, "text"), ("Trader number", idn, "id"))):
            d.rect(50 + i * 260, y + 12, 310 + i * 260, y + 42)
            d.t(54 + i * 260, y + 21, l, 7)
            d.t(54 + i * 260, y + 36, t, 10)
            if first:
                d.reg(l, t, k)
        for i, (c, a) in enumerate(zip(caps, amts)):
            tx = d.money(a, False) if a else None
            if v == 3:                              # figure LEFT of its label
                yy = y + 66 + i * 22
                d.rect(50, yy - 13, 140, yy + 6)
                if tx:
                    d.t(134, yy, tx, 10, align="r")
                d.t(150, yy, f"{c}", 9)
            elif v == 4:                            # three across, number over a small caption
                x, yy = 50 + (i % 3) * 173, y + 58 + (i // 3) * 54
                d.rect(x, yy, x + 173, yy + 54)
                d.t(x + 5, yy + 10, f"Box {chr(65+i)}", 7, bold=True)
                d.t(x + 40, yy + 10, c, 7)
                if tx:
                    d.t(x + 5, yy + 40, tx, 12)
            else:                                   # two columns: label left, figure in a box at the right end
                x, yy = 50 + (i % 2) * 262, y + 60 + (i // 2) * 26
                d.t(x, yy, f"{i+1}.", 8)
                d.t(x + 16, yy, c, 8)
                d.rect(x + 160, yy - 13, x + 246, yy + 6)
                if tx:
                    d.t(x + 240, yy, tx, 9, align="r")
            if first and tx:
                d.reg(c, tx, "money", a)
        return y + 220
    y = one(50)
    d.reg("Period year", str(yr), "year", yr, "Year")
    if v == 5:                                      # the same slip again: a second copy on the page
        d.line(30, y, d.W - 30, y, .4)
        d.t(50, y + 14, "Copy for the trader", 7)
        one(y + 40, False)
    mess(d, "False statements are an offence.", "HD 4 rev 2")
    d.absent.append({"label": "Vessel name", "printed": False})


def s2(d, v):
    r = d.rng
    start, n = dt.date(2025, r.randrange(1, 11), 1), [14, 64, 20][v - 3]
    bal = opening = d.amt(900, 6000)
    tx = []
    for i in range(n):
        c, a = r.random() < .4, d.amt(5, 600)
        bal = round(bal + (a if c else -a), 2)
        tx.append((start + dt.timedelta(days=int(i * 28 / n)), f"{r.choice(TX)} {r.randrange(1000,9999)}", a, c, bal))
    d.t(50, 50, ["Seabright Mutual", "Granite & Vale Bank", "Penhallow Trust Bank"][v - 3], 14, bold=True)
    d.t(50, 64, r.choice(STREET), 8)
    d.kv(50, 160, 92, "Account name", r.choice(PEOPLE), "text", None, "Account holder")
    d.kv(50, 160, 106, "Account number", f"{r.randrange(10**8, 10**9)}", "id")
    d.kv(340, 560, 92, "Opening balance", *(d.money(opening, True), "money", opening), align="r")
    d.kv(340, 560, 106, "Closing balance", *(d.money(bal, True), "money", bal), align="r")
    if v == 3:                                      # value date column, amounts signed, no balance
        cols = [("Booked", 80, "date"), ("Value date", 80, "date"), ("Text", 250, "text"), ("Amount", 100, "money")]
        rows = [[DT(d, a), DT(d, a + dt.timedelta(days=1)), b, M(d, m if c else -m)] for a, b, m, c, _ in tx]
        st = "grid"
    elif v == 4:                                    # several pages, no rules, heading on every page
        cols = [("Date", 70, "date"), ("Transaction", 210, "text"), ("Out", 75, "money"), ("In", 75, "money"), ("Balance", 85, "money")]
        rows = [[DT(d, a), b, None if c else M(d, m), M(d, m) if c else None, M(d, bl)] for a, b, m, c, bl in tx]
        st = "none"
    else:
        cols = [("Date", 75, "date"), ("Ref", 60, "id"), ("Narrative", 190, "text"), ("Debit", 60, "money"), ("Credit", 60, "money"), ("Balance", 75, "money")]
        rows = [[DT(d, a), f"0{r.randrange(1000,9999)}", b, None if c else M(d, m), M(d, m) if c else None, M(d, bl)] for a, b, m, c, bl in tx]
        st = "zebra"
    mess(d, "Deposits are protected up to the statutory limit.", "IBX 20")
    d.table("Transactions", 45, 140, cols, rows, style=st, lead=[22, 18, 17][v - 3], size=8)
    d.absent.append({"label": "Overdraft rate", "printed": False})


def s3(d, v):
    r, co = d.rng, d.rng.choice(CO)
    d.t(60, 50, co, 14, bold=True)
    d.reg("Company name", co, "text", syn="Entity")
    if v == 3:                                      # quarters
        d.t(60, 68, "Quarterly results", 11)
        cols = [("Line", 130, "text")] + [(q, 72, "money") for q in ("Q1", "Q2", "Q3", "Q4", "Full year")]
        rows, acc = [], [0.0] * 4
        for n, s in (("Sales", 1), ("Returns", -1), ("Freight", -1), ("Staff", -1), ("Rent", -1)):
            q = [s * d.amt(9000, 20000) if s > 0 else s * d.amt(100, 1500) for _ in range(4)]
            acc = [round(a + b, 2) for a, b in zip(acc, q)]
            rows.append([n] + [M(d, x) for x in q] + [M(d, sum(q))])
        rows.append(["Operating profit"] + [M(d, x) for x in acc] + [M(d, sum(acc))])
        d.table("Quarterly", 50, 100, cols, rows, style="rules", size=8)
    elif v == 4:                                    # movements in equity
        d.t(60, 68, "Statement of changes in equity", 11)
        cols = [("Movement", 150, "text"), ("Share capital", 85, "money"), ("Reserves", 85, "money"), ("Retained", 85, "money"), ("Total", 85, "money")]
        a = [10000.0, d.amt(2000, 5000), d.amt(20000, 50000)]
        p, dv = d.amt(4000, 9000), -d.amt(500, 2000)
        e = [a[0], a[1], round(a[2] + p + dv, 2)]
        rows = [["At 1 January 2025"] + [M(d, x) for x in a] + [M(d, sum(a))], ["Profit for the year", None, None, M(d, p), M(d, p)],
                ["Dividends", None, None, M(d, dv), M(d, dv)], ["At 31 December 2025"] + [M(d, x) for x in e] + [M(d, sum(e))]]
        d.table("Equity", 50, 100, cols, rows, style="grid")
    else:                                           # dot leaders, one column
        d.t(60, 68, "Income and expenditure, year to 5 April 2025", 11)
        y, truth, tot = 100, [], {}
        for head, names, s in (("Income", ["Subscriptions", "Hall hire", "Donations", "Raffle"], 1), ("Expenditure", ["Heating", "Printing", "Insurance", "Repairs"], 1)):
            d.t(60, y, head, 10, bold=True)
            y += 17
            t = 0.0
            for n in names + [f"Total {head.lower()}"]:
                x = d.amt(100, 4000) if not n.startswith("Total") else t
                t = round(t + x, 2) if not n.startswith("Total") else t
                e = d.t(76, y, n, 9, bold=n.startswith("Total"))
                k = int((440 - e) / 4.5)
                d.c.setFont("Helvetica", 9)
                d.c.drawString(e + 4, d.H - y, ". " * (k // 1 - 2) if k < 60 else ". " * 58)
                d.c.setFillGray(1)
                d.c.rect(462, d.H - y - 3, 120, 13, stroke=0, fill=1)
                d.c.setFillGray(0)
                d.t(540, y, d.money(x, False), 9, align="r", bold=n.startswith("Total"))
                truth.append([{"text": n, "value": n, "kind": "text"}, {"text": d.money(x, False), "value": x, "kind": "money"}])
                y += 16
            tot[head] = t
            y += 8
        x = round(tot["Income"] - tot["Expenditure"], 2)
        d.t(60, y, "Surplus for the year" if x >= 0 else "Deficit for the year", 10, bold=True)
        d.t(540, y, d.money(x, False), 10, bold=True, align="r")
        truth.append([{"text": "Surplus for the year" if x >= 0 else "Deficit for the year", "value": "", "kind": "text"}, {"text": d.money(x, False), "value": x, "kind": "money"}])
        truth[-1][0]["value"] = truth[-1][0]["text"]
        d.tables.append({"name": "Accounts", "columns": ["Item", "2025"], "kinds": ["text", "money"], "rows": truth})
    mess(d, "Approved by the committee.", None, "SPECIMEN" if v == 99 else None)


def s4(d, v):
    r, co, who = d.rng, d.rng.choice(CO), d.rng.choice(PEOPLE)
    pd = d.day((2025, 1, 10))
    d.rect(40, 30, 572, 64, fill=.9)
    d.t(50, 52, co, 13, bold=True)
    d.t(560, 52, "PAY SLIP", 11, align="r", bold=True)
    ern = [("Salary", d.amt(1800, 5200)), ("Overtime", d.amt(50, 400)), ("On call", d.amt(20, 150))]
    ded = [("PAYE", d.amt(200, 800)), ("Pension fund", d.amt(50, 250)), ("Cycle scheme", d.amt(10, 60))]
    g, t, k = round(sum(x[1] for x in ern), 2), round(sum(x[1] for x in ded), 2), r.randrange(2, 10)
    labs = [("Employee", who, "text", None, "Employee name"), ("Works no", f"0{r.randrange(100,999)}", "id", None, "Employee ID"), ("Pay day", d.date(pd), "date", pd, "Pay date")]
    if v == 3:                                      # labels over values, then one table for all lines
        for i, (l, tx, kd, val, s) in enumerate(labs):
            d.t(50 + i * 180, 84, l, 7)
            d.t(50 + i * 180, 97, tx, 10)
            d.reg(l, tx, kd, val, s)
        y = d.table("Lines", 50, 126, [("Element", 180, "text"), ("Payment", 100, "money"), ("Deduction", 100, "money"), ("To date", 100, "money")],
                    [[n, M(d, a), None, M(d, a * k)] for n, a in ern] + [[n, None, M(d, a), M(d, a * k)] for n, a in ded], style="grid")
    elif v == 4:                                    # payments left, deductions right, year to date box under
        for i, (l, tx, kd, val, s) in enumerate(labs):
            d.kv(50, 140, 84 + i * 14, l, tx, kd, val, s)
        y1 = d.table("Payments", 45, 146, [("Payments", 110, "text"), ("Units", 45, "num"), ("Amount", 80, "money")], [[n, (f"{x:.2f}", x), M(d, a)] for (n, a), x in zip(ern, (1.0, 6.5, 2.0))], style="rules", size=8)
        y2 = d.table("Deductions", 315, 146, [("Deductions", 130, "text"), ("Amount", 80, "money")], [[n, M(d, a)] for n, a in ded], style="rules", size=8)
        y = max(y1, y2) + 20
        for i, (l, a) in enumerate((("Taxable to date", round(g * k, 2)), ("Tax to date", round(ded[0][1] * k, 2)))):
            d.rect(320 + i * 120, y, 440 + i * 120, y + 32)
            d.t(326 + i * 120, y + 10, l, 7)
            d.t(326 + i * 120, y + 25, d.money(a, False), 10)
            d.reg(l, d.money(a, False), "money", a)
    else:
        for i, (l, tx, kd, val, s) in enumerate(labs):
            d.kv(50 + i * 175, 110 + i * 175, 88, l, tx, kd, val, s, size=8)
        y = d.table("Payments", 50, 116, [("Pay element", 230, "text"), ("This month", 110, "money"), ("Year to date", 110, "money")], [[n, M(d, a), M(d, a * k)] for n, a in ern], style="zebra")
        y = d.table("Deductions", 50, y + 10, [("Pay element", 230, "text"), ("This month", 110, "money"), ("Year to date", 110, "money")], [[n, M(d, a), M(d, a * k)] for n, a in ded], style="zebra", draw_head=False)
    y += 14
    for i, (l, a, s) in enumerate((("Total pay", g, "Gross pay"), ("Total off", t, "Total deductions"), ("Take home", round(g - t, 2), "Net pay"))):
        d.kv(50, 250, y + i * 16, l, d.money(a, True), "money", a, s, align="r", colon=False, bold=i == 2)
    mess(d, "Keep this slip.", "run 41", "COPY" if v == 5 else None)
    d.absent.append({"label": "Student loan", "printed": False})


def s5(d, v):
    r = d.rng
    sup, cust = r.sample(CO, 2)
    no, day = f"{['U','CN','Q'][v-3]}{r.randrange(100000,999999)}", d.day((2025, 1, 10))
    d.t(300, 46, sup, 14, bold=True, align="c")
    d.t(300, 60, f"{r.choice(STREET)}, {r.choice(TOWN)}", 8, align="c")
    if v == 3:                                      # a utility bill: meter table and charges
        d.kv(50, 130, 90, "Bill number", no, "id", None, "Invoice number")
        d.kv(50, 130, 104, "Bill date", d.date(day), "date", day, "Invoice date")
        d.kv(330, 420, 90, "Customer", cust)
        p, c = r.randrange(1000, 4000), r.randrange(4100, 9000)
        y = d.table("Meter", 50, 136, [("Meter", 100, "id"), ("Previous", 90, "int"), ("Present", 90, "int"), ("Used", 90, "int")],
                    [[f"E{r.randrange(10000,99999)}", (f"{p:,}", p), (f"{c:,}", c), (f"{c-p:,}", c - p)]], style="grid")
        e, s = round((c - p) * .2841, 2), d.amt(10, 40)
        rows = [["Energy", (f"{c-p:,}", c - p), ("0.2841", .2841), M(d, e)], ["Standing charge", ("30", 30), (f"{s/30:.4f}", round(s / 30, 4)), M(d, s)]]
        y = d.table("Charges", 50, y + 16, [("Charge", 180, "text"), ("Units", 80, "int"), ("Rate", 80, "num"), ("Amount", 110, "money")], rows, style="rules") + 10
        tot = round(e + s, 2)
        d.kv(290, 500, y, "Total charges", d.money(tot, True), "money", tot, "Total due", align="r", colon=False)
    else:
        kind = "Credit note" if v == 4 else "Quotation"
        sg = -1 if v == 4 else 1
        d.t(50, 88, kind, 12, bold=True)
        d.kv(50, 130, 106, "Number", no, "id", None, "Document number")
        d.kv(50, 130, 120, "Date", d.date(day), "date", day)
        d.kv(330, 400, 106, "Client", cust, "text", None, "Customer")
        rows, sub = [], 0.0
        for it in r.sample(ITEMS, 5 if v == 4 else 9):
            q, p = r.randrange(1, 12), d.amt(10, 200)
            sub = round(sub + round(q * p, 2), 2)
            rows.append([(str(q), q), it, M(d, p), M(d, sg * round(q * p, 2))])
        y = d.table("Lines", 50, 152, [("Qty", 50, "int"), ("Description", 220, "text"), ("Each", 90, "money"), ("Total", 100, "money")], rows, style="zebra" if v == 4 else "none") + 12
        disc = round(sub * .1, 2)
        for i, (l, a, s) in enumerate([("Goods", sg * sub, "Subtotal")] + ([("Discount 10%", -disc, "Discount")] if v == 5 else []) + [("Total", sg * round(sub - (disc if v == 5 else 0), 2), "Total due")]):
            d.kv(330, 510, y + i * 16, l, d.money(a, True), "money", a, s, align="r", colon=False)
    d.reg("Supplier", sup, "text", syn="Vendor name")
    mess(d, "Errors and omissions excepted.", "ref 7/11")
    d.absent.append({"label": "Delivery date", "printed": False})


def s6(d, v):
    r, co = d.rng, d.rng.choice(CO)
    d.t(50, 46, ["Aged creditors", "Telephone list", "Nominal ledger"][v - 3], 12, bold=True)
    d.t(50, 60, co, 9)
    d.reg("Company", co)
    if v == 3:
        rows = []
        for i in range(80):
            b = [d.amt(1, 900) if r.random() < .6 else 0.0 for _ in range(4)]
            rows.append([f"C{i:03d}", f"{r.choice(CO)} {i}"] + [M(d, x) if x else ("-", 0.0) for x in b] + [M(d, sum(b))])
            rows[-1] = [c if c != ("-", 0.0) else None for c in rows[-1]]
        d.table("Creditors", 40, 90, [("Code", 45, "id"), ("Supplier", 160, "text"), ("Now", 60, "money"), ("30 days", 60, "money"), ("60 days", 60, "money"), ("90 days", 60, "money"), ("Owed", 70, "money")], rows, style="rules", lead=18, size=8)
    elif v == 4:                                    # names, no amounts, three pages
        rows = [[f"{r.choice(PEOPLE)} {i}", r.choice(["Stores", "Office", "Yard", "Fleet"]), f"{r.choice(STREET)}", f"ext {r.randrange(1000,9999)}"] for i in range(100)]
        d.table("People", 50, 90, [("Name", 160, "text"), ("Team", 90, "text"), ("Desk", 150, "text"), ("Extension", 100, "text")], rows, style="none", lead=20, continued=False)
    else:
        rows, b = [], 0.0
        for i in range(75):
            c, a = r.random() < .5, d.amt(5, 900)
            b = round(b + (-a if c else a), 2)
            rows.append([DT(d, dt.date(2025, 1 + i // 8, 1 + i % 28)), f"{4000+i%9*10}", f"{r.choice(TX)}", M(d, -a if c else a), M(d, b)])
        d.table("Ledger", 50, 90, [("Date", 85, "date"), ("Nominal", 60, "id"), ("Detail", 180, "text"), ("Value", 85, "money"), ("Running", 95, "money")], rows, style="grid", lead=19)


def s7(d, v):
    r, co, who = d.rng, d.rng.choice(CO), d.rng.choice(PEOPLE)
    a, b, day, st = d.amt(2000, 60000), d.amt(100, 1500), d.day((2025, 1, 10)), d.day((2026, 1, 1), 200)
    A, B, S = d.money(a), d.money(b), d.date(st)
    d.t(d.W / 2, 56, co, 13, bold=True, align="c")
    d.kv(60, 110, 96, "Date", d.date(day), "date", day)
    d.kv(60, 110, 112, "To", who, "text", None, "Recipient")
    body, labs = [(f"This agreement is made for the hire of one workshop. The hire charge is {A} for the term. A bond of {B} is held against damage. The term opens on {S}.", ("Hire charge", "Bond", "Term opens")),
                  (f"We have agreed the settlement of your claim at {A}, less the policy excess of {B}. Payment will reach you by {S}.", ("Settlement", "Policy excess", "Payment by")),
                  (f"Your bursary of {A} has been approved. A book allowance of {B} is added. Both are paid on {S}.", ("Bursary", "Book allowance", "Paid on"))][v - 3]
    y = d.para(60, 150, body, width=430)
    for l, t, k, val in ((labs[0], A, "money", a), (labs[1], B, "money", b), (labs[2], S, "date", st)):
        d.reg(l, t, k, val, prose=True)
    y = d.para(60, y + 8, "Either side may end this arrangement by giving notice in writing. Nothing here affects your rights under the law.", width=430)
    if v == 3:
        d.table("Payments", 60, y + 24, [("Instalment", 120, "text"), ("Due", 120, "date"), ("Sum", 100, "money")], [[f"No {i+1}", DT(d, st + dt.timedelta(days=30 * i)), M(d, round(a / 3, 2))] for i in range(3)], style="rules")
    d.t(60, 560, "Signed", 9)
    d.line(100, 560, 300, 560)
    d.absent.append({"label": "Witness", "printed": False})


def other(d, v):
    r = d.rng
    if v == 3:
        d.t(50, 50, "Loan Schedule", 14, bold=True)
        bal, rows = 12000.0, []
        for i in range(12):
            it = round(bal * .005, 2)
            pr = round(1032.8 - it, 2)
            bal = round(bal - pr, 2)
            rows.append([(str(i + 1), i + 1), M(d, 1032.8), M(d, it), M(d, pr), M(d, bal)])
        d.table("Schedule", 50, 90, [("Month", 60, "int"), ("Payment", 90, "money"), ("Interest", 90, "money"), ("Principal", 90, "money"), ("Left", 100, "money")], rows, style="zebra")
        d.kv(50, 130, 70, "Rate", "6.00%", "pct", .06)
    elif v == 4:
        d.t(50, 50, "Delivery Note", 14, bold=True)
        dd = d.day((2025, 1, 10))
        d.kv(50, 130, 74, "Note no", f"D{r.randrange(1000,9999)}", "id")
        d.kv(50, 130, 88, "Delivered", d.date(dd), "date", dd)
        d.table("Goods", 50, 116, [("Part", 80, "id"), ("Goods", 220, "text"), ("Ordered", 70, "int"), ("Sent", 70, "int")],
                [[f"P{i}{r.randrange(100,999)}", it, (str(q), q), (str(q - s), q - s)] for i, (it, q, s) in enumerate((x, r.randrange(5, 60), r.randrange(0, 4)) for x in ITEMS[:8])], style="grid")
    else:
        d.t(50, 50, "Laboratory Result", 14, bold=True)
        d.kv(50, 130, 74, "Sample", f"L-{r.randrange(1000,9999)}", "id")
        d.table("Results", 50, 110, [("Test", 150, "text"), ("Value", 80, "num"), ("Low", 70, "num"), ("High", 70, "num"), ("Unit", 80, "text")],
                [[n, (f"{x:.2f}", x), (f"{lo:.2f}", lo), (f"{hi:.2f}", hi), u] for n, x, lo, hi, u in (("Iron", r.randrange(100, 900) / 100, 1.0, 9.5, "mg"), ("Zinc", r.randrange(100, 900) / 100, .5, 8.0, "mg"), ("Lead", r.randrange(1, 90) / 100, .0, .5, "ug"), ("Chlorine", r.randrange(10, 400) / 100, .2, 5.0, "mg"))], style="rules")


SHAPES = {"S1": s1, "S2": s2, "S3": s3, "S4": s4, "S5": s5, "S6": s6, "S7": s7, "other": other}
