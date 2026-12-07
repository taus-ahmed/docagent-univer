"""Blind set (RUN T16): the document builders, six layouts per shape plus six
"other". Invented names only; nothing here copies a probe document."""
from __future__ import annotations

import datetime as dt

CO = ["Northgate Timber Supply", "Hollis & Byrne Advisory", "Quillon Marine Ltd", "Pinecrest Dental Group",
      "Vantoor Logistics", "Emberly Catering", "Saffron Lane Interiors", "Delmarsh Plumbing",
      "Orrin Data Systems", "Tallow Creek Farms", "Bexley Freight", "Juniper Row Studio"]
PEOPLE = ["Marta Lindqvist", "Owen Tarrant", "Priya Raman", "Caleb Mosswood", "Nadia Ferris",
          "Tobias Elkin", "Grace Adeyemi", "Henrik Voss"]
STREET = ["14 Larkspur Way", "882 Millrace Road", "5 Copperfield Court", "230 Wharf Street", "71 Tanner Lane"]
CITY = ["Brookhaven, OH 44118", "Fallbrook, CA 92028", "Leeds LS2 7EY", "Dubai", "Galway H91 X2P4"]
ITEMS = ["Oak panel 18mm", "Site survey", "Ceramic tile box", "Monthly retainer", "Pump gasket kit",
         "Cable tray 3m", "Design revision", "Delivery charge", "Safety harness", "Filter cartridge",
         "Consulting hours", "Label roll 100x50", "Steel bracket", "Cleaning service", "Training session"]
TXN = ["Card purchase Harbor Grocers", "Transfer to savings", "Payroll deposit", "Utility payment",
       "ATM withdrawal", "Online transfer", "Insurance premium", "Merchant settlement", "Rent payment",
       "Interest earned", "Service charge", "Cheque deposit", "Subscription renewal", "Fuel station"]


def mail(n):
    return "accounts@" + "".join(ch for ch in n.lower() if ch.isalpha())[:12] + ".example"


def M(d, v, sym=None):
    return (d.money(v, sym), round(v, 2))


def DT(d, day):
    return (d.date(day), day)


def N(txt, cast=int):
    return (txt, cast(txt))


# -- S1 boxed forms ----------------------------------------------------------
CAPS = ["Gross receipts", "Cost of goods", "Wages paid", "Tax withheld", "Other income", "Interest income",
        "Royalties", "Penalties", "Local tax", "Net amount", "Health coverage", "Pension contributions"]


def s1(d, v):
    r = d.rng
    yr = r.choice([2022, 2023, 2024])
    d.t(50, 50, ["Annual Earnings Return", "Contractor Payment Statement", "Quarterly Levy Return",
                 "Employer Benefit Declaration", "Property Income Return", "Withholding Certificate"][v], 14, bold=True)
    if v % 2:
        d.kv(430, 500, 50, "Tax year", str(yr), "year", yr, syn="Year", colon=False)
    else:
        d.rect(440, 34, 560, 62)
        d.t(446, 43, "Tax year", 7)
        d.t(446, 57, str(yr), 11, bold=True)
        d.reg("Tax year", str(yr), "year", yr, syn="Year")
    payer = r.choice(CO)
    tin = f"{r.randrange(10,99)}-{r.randrange(1000000,9999999)}"
    rin = f"{r.randrange(100,999)}-{r.randrange(10,99)}-{r.randrange(1000,9999)}"
    y = 90
    for lab, val, kind, syn in (("Payer name", payer, "text", "Name of payer"), ("Payer ID number", tin, "id", "Payer TIN"),
                                ("Recipient name", r.choice(PEOPLE), "text", "Name of recipient"),
                                ("Recipient ID number", rin, "id", "Recipient TIN"),
                                ("Account number", f"00{r.randrange(10000,99999)}", "id", None)):
        d.rect(50, y, 300, y + 30)
        d.t(54, y + 9, lab, 7)
        d.t(54, y + 24, val, 10)
        d.reg(lab, val, kind, syn=syn)
        y += 30
    caps, blank = r.sample(CAPS, 10), set(r.sample(range(10), 3))
    ncol = [2, 3, 2, 1, 3, 2][v]
    x0, y0, bw, bh = (310, 90, 250, 30) if ncol == 1 else (50, 260, 510 / ncol, 36)
    for i, cap in enumerate(caps):
        x, yy = x0 + (i % ncol) * bw, y0 + (i // ncol) * bh
        d.rect(x, yy, x + bw, yy + bh)
        extra = " of $600 or more" if (v in (1, 4) and i == 2) else ""
        d.t(x + 4, yy + 9, f"{i+1}  {cap}{extra}", 7)
        if i in blank:
            d.absent.append({"label": cap, "printed": True})
            continue
        a = d.amt(100, 90000)
        txt = d.money(a, sym=v in (2, 5))
        if v % 2:
            d.t(x + bw - 8, yy + bh - 9, txt, 10, align="r")
        else:
            d.t(x + 14, yy + bh - 9, txt, 10)
        d.reg(cap, txt, "money", a)
    y = y0 + -(-10 // ncol) * bh + 30
    if v in (0, 3, 4):
        d.t(50, y, "Filing status", 8, bold=True)
        pick = r.randrange(3)
        for i, o in enumerate(["Individual", "Partnership", "Corporation"]):
            d.rect(130 + i * 120, y - 8, 139 + i * 120, y + 1)
            if i == pick:
                d.t(131 + i * 120, y, "X", 9, bold=True)
            d.t(144 + i * 120, y, o, 8)
    dd = d.day()
    d.kv(50, 130, y + 30, "Date issued", d.date(dd), "date", dd, syn="Issue date")
    d.para(50, y + 60, "This is a copy of the information furnished to the revenue office. Keep it with your "
           "records for at least seven years and attach a copy to your return if you file on paper.", 7.5)
    d.absent += [{"label": "Fax number", "printed": False}, {"label": "Amended return date", "printed": False}]


# -- S2 statements -----------------------------------------------------------
def s2(d, v):
    r = d.rng
    if v % 2:
        d.logo(64, 48)
    d.t(90, 52, r.choice(["Harrow Valley Bank", "Coastline Credit Union", "First Meridian", "Alder Trust"]), 15, bold=True)
    d.t(560, 46, "Account Statement" if v != 2 else "Credit Card Statement", 11, align="r", bold=True)
    start = dt.date(2024, r.randrange(1, 11), 1)
    end = start + dt.timedelta(days=29)
    acct = f"{r.randrange(1000,9999)} {r.randrange(1000,9999)} {r.randrange(1000,9999)}"
    n = [12, 18, 26, 40, 14, 34][v]
    opening = d.amt(2000, 9000)
    rows, bal, cr, db = [], opening, 0, 0
    for i in range(n):
        day = start + dt.timedelta(days=int(i * 29 / n))
        a, credit = d.amt(8, 900), r.random() < .35
        bal = round(bal + (a if credit else -a), 2)
        cr, db = round(cr + (a if credit else 0), 2), round(db + (0 if credit else a), 2)
        rows.append((day, f"{r.choice(TXN)} {r.randrange(100,999)}", a, credit, bal))
    y, who = 92, r.choice(PEOPLE)
    left = [("Account holder", who, "text", who, "Customer name"), ("Account number", acct, "id", acct, "Account no."),
            ("Statement period start", d.date(start), "date", start, "Period from"),
            ("Statement period end", d.date(end), "date", end, "Period to")]
    right = [("Opening balance", *M(d, opening), "Balance brought forward"), ("Total credits", *M(d, cr), "Money in"),
             ("Total debits", *M(d, db), "Money out"), ("Closing balance", *M(d, bal), "Ending balance")]
    for i, (l, t, k, val, s) in enumerate(left):
        d.kv(50, 170, y + i * 14, l, t, k, val, s)
    if v in (0, 3):           # side by side
        for i, (l, t, val, s) in enumerate(right):
            d.kv(350, 560, y + i * 14, l, t, "money", val, s, align="r")
        y += 80
    elif v in (1, 5):         # a strip of labels over values
        y += 74
        for i, (l, t, val, s) in enumerate(right):
            d.rect(50 + i * 128, y, 178 + i * 128, y + 34, fill=.93)
            d.t(56 + i * 128, y + 11, l, 8)
            d.t(56 + i * 128, y + 27, t, 11, bold=True)
            d.reg(l, t, "money", val, s)
        y += 60
    else:
        y += 66
        d.t(50, y, "Account summary", 10, bold=True)
        for i, (l, t, val, s) in enumerate(right):
            d.kv(50, 330, y + 16 + i * 14, l, t, "money", val, s, colon=False, align="r")
        y += 92
    d.t(50, y, "Transactions", 10, bold=True)
    y += 20
    s = False
    if v in (0, 5):
        cols = [("Date", 80, "date"), ("Description", 200, "text"), ("Debit", 75, "money"), ("Credit", 75, "money"), ("Balance", 80, "money")]
        tr = [[DT(d, a), b, None if c else M(d, m, s), M(d, m, s) if c else None, M(d, bl, s)] for a, b, m, c, bl in rows]
    elif v in (1, 3):
        cols = [("Date", 90, "date"), ("Details", 250, "text"), ("Amount", 85, "money"), ("Running balance", 85, "money")]
        tr = [[DT(d, a), b, M(d, m if c else -m, s), M(d, bl, s)] for a, b, m, c, bl in rows]
    elif v == 2:
        cols = [("Posted", 80, "date"), ("Transaction", 80, "date"), ("Reference", 80, "id"), ("Merchant", 190, "text"), ("Amount", 80, "money")]
        tr = [[DT(d, a), DT(d, a - dt.timedelta(days=1)), f"{r.randrange(10**7,10**8)}", b, M(d, -m if c else m, True)] for a, b, m, c, bl in rows]
    else:
        cols = [("Date", 90, "date"), ("Ref", 60, "id"), ("Description", 260, "text"), ("Amount", 100, "money")]
        tr = [[DT(d, a), f"0{r.randrange(100,999)}", b, M(d, m if c else -m, s)] for a, b, m, c, bl in rows]
    d.table("Transactions", 50, y, cols, tr, style=["grid", "rules", "zebra", "rules", "none", "zebra"][v])
    d.t(d.W / 2, d.H - 28, f"Page {d.page}", 7, align="c")
    d.absent += [{"label": "Overdraft limit", "printed": False}, {"label": "Branch fax", "printed": False}]


# -- S3 financial statements -------------------------------------------------
def _fs(d, name, x, y, lines, years, w, size=9):
    """lines: (label, level, [values] or None, h|l|s|t)"""
    xs = [x + sum(w[:i + 2]) for i in range(len(years))]
    for e, yr in zip(xs, years):
        d.t(e, y, yr, size, bold=True, align="r")
    d.line(x, y + 4, xs[-1], y + 4)
    y += 18
    truth = []
    for lab, lev, vals, k in lines:
        d.t(x + lev * 12, y, lab, size, bold=k in "hst")
        if vals:
            row = [{"text": lab, "value": lab, "kind": "text"}]
            for e, val in zip(xs, vals):
                txt = d.money(val, k == "t")
                d.t(e, y, txt, size, align="r", bold=k in "st")
                row.append({"text": txt, "value": round(val, 2), "kind": "money"})
                if k in "st":
                    d.line(e - 62, y - 10, e, y - 10)
                if k == "t":
                    d.line(e - 62, y + 4, e, y + 4)
                    d.line(e - 62, y + 6, e, y + 6)
            truth.append(row)
        y += 15
    d.tables.append({"name": name, "columns": ["Item"] + list(years), "kinds": ["text"] + ["money"] * len(years), "rows": truth})
    return y + 8


def s3(d, v):
    r, co = d.rng, d.rng.choice(CO)
    d.t(d.W / 2, 50, co, 14, bold=True, align="c")
    y1, y0 = "2024", "2023"

    def two(lo, hi, sign=1):
        return [sign * d.amt(lo, hi), sign * d.amt(lo, hi)]

    def add(*vs):
        return [round(sum(x), 2) for x in zip(*vs)]

    def neg(vs):
        return [-x for x in vs]
    mid = d.W / 2
    if v == 0:
        d.t(mid, 68, "Income Statement", 12, align="c", bold=True)
        d.t(mid, 84, "For the year ended December 31, 2024", 9, align="c")
        a, b, c = two(400000, 900000), two(20000, 60000), two(200000, 390000)
        rev = add(a, b)
        gp = add(rev, neg(c))
        e = [two(9000, 60000) for _ in range(5)]
        te = add(*e)
        names = ["Salaries and wages", "Rent", "Utilities", "Depreciation", "Insurance"]
        _fs(d, "Income Statement", 80, 120, [("Revenue", 0, None, "h"), ("Product sales", 1, a, "l"), ("Service income", 1, b, "l"),
            ("Total revenue", 0, rev, "s"), ("Cost of sales", 0, neg(c), "l"), ("Gross profit", 0, gp, "s"),
            ("Operating expenses", 0, None, "h")] + [(n, 1, x, "l") for n, x in zip(names, e)]
            + [("Total operating expenses", 0, te, "s"), ("Net income", 0, add(gp, neg(te)), "t")], [y1, y0], (230, 90, 90))
    elif v == 1:
        d.t(mid, 68, "Balance Sheet", 12, align="c", bold=True)
        d.t(mid, 84, "As at 31 December 2024", 9, align="c")
        ca = [[d.amt(5000, 60000)] for _ in range(3)]
        fa = [[d.amt(30000, 90000)], [-d.amt(3000, 9000)]]
        tca, tfa = add(*ca), add(*fa)
        ta = add(tca, tfa)
        cl = [[d.amt(3000, 12000)] for _ in range(2)]
        tl, cap = add(*cl), [50000.0]
        ret = add(ta, neg(tl), neg(cap))
        _fs(d, "Assets", 45, 120, [("Current assets", 0, None, "h"), ("Cash", 1, ca[0], "l"), ("Receivables", 1, ca[1], "l"),
            ("Inventory", 1, ca[2], "l"), ("Total current assets", 0, tca, "s"), ("Fixed assets", 0, None, "h"), ("Equipment", 1, fa[0], "l"),
            ("Accumulated depreciation", 1, fa[1], "l"), ("Net fixed assets", 0, tfa, "s"), ("Total assets", 0, ta, "t")], [y1], (150, 90))
        _fs(d, "Liabilities and equity", 320, 120, [("Current liabilities", 0, None, "h"), ("Trade payables", 1, cl[0], "l"),
            ("Accrued expenses", 1, cl[1], "l"), ("Total liabilities", 0, tl, "s"), ("Equity", 0, None, "h"), ("Share capital", 1, cap, "l"),
            ("Retained earnings", 1, ret, "l"), ("Total equity", 0, add(cap, ret), "s"), ("Total liabilities and equity", 0, ta, "t")], [y1], (150, 90))
    elif v == 2:
        d.t(mid, 68, "Statement of Cash Flows", 12, align="c", bold=True)
        ni, dep, wc = two(40000, 90000), two(4000, 9000), two(2000, 9000, -1)
        cx, ds, ln, dv = two(10000, 30000, -1), two(1000, 4000), two(5000, 9000), two(3000, 8000, -1)
        op, inv, fin = add(ni, dep, wc), add(cx, ds), add(ln, dv)
        _fs(d, "Cash Flows", 70, 110, [("Operating activities", 0, None, "h"), ("Net income", 1, ni, "l"), ("Depreciation", 1, dep, "l"),
            ("Change in working capital", 1, wc, "l"), ("Net cash from operations", 0, op, "s"), ("Investing activities", 0, None, "h"),
            ("Purchase of equipment", 1, cx, "l"), ("Sale of assets", 1, ds, "l"), ("Net cash used in investing", 0, inv, "s"),
            ("Financing activities", 0, None, "h"), ("Loan proceeds", 1, ln, "l"), ("Dividends paid", 1, dv, "l"),
            ("Net cash from financing", 0, fin, "s"), ("Net change in cash", 0, add(op, inv, fin), "t")], [y1, y0], (230, 90, 90))
    elif v == 3:
        d.t(60, 68, "Budget vs Actual - Quarter 3", 12, bold=True)
        rows = []
        for n in ["Revenue", "Materials", "Labour", "Marketing", "Travel", "Software", "Training"]:
            b, a = d.amt(5000, 80000), d.amt(5000, 80000)
            p = round((a - b) / b * 100, 1)
            rows.append([n, M(d, b, False), M(d, a, False), M(d, round(a - b, 2), False), (f"{p}%", round(p / 100, 5))])
        d.table("Budget vs Actual", 60, 110, [("Category", 150, "text"), ("Budget", 85, "money"), ("Actual", 85, "money"), ("Variance", 85, "money"), ("Var %", 70, "pct")], rows, style="rules")
    elif v == 4:
        d.t(mid, 68, "Trial Balance", 12, align="c", bold=True)
        d.t(mid, 84, "30 June 2024", 9, align="c")
        rows, td = [], 0
        accts = ["Cash at bank", "Accounts receivable", "Inventory", "Equipment", "Accounts payable", "Loan payable", "Capital", "Purchases", "Rent expense", "Wages expense"]
        for i, n in enumerate(accts):
            a, deb = d.amt(2000, 30000), i not in (4, 5, 6)
            td = round(td + (a if deb else -a), 2)
            rows.append([str(1000 + i * 100), n, M(d, a, False) if deb else None, None if deb else M(d, a, False)])
        rows.append(["3000", "Sales", None if td > 0 else M(d, -td, False), M(d, td, False) if td > 0 else None])
        d.table("Trial Balance", 70, 120, [("Code", 60, "id"), ("Account", 190, "text"), ("Debit", 90, "money"), ("Credit", 90, "money")], rows, style="grid")
    else:
        d.t(60, 68, "Segment results (in thousands)", 12, bold=True)
        years, L = ["2024", "2023", "2022"], []
        for seg in ["Retail", "Wholesale", "Online"]:
            a = [float(r.randrange(800, 9000)) for _ in years]
            c = [-float(r.randrange(300, 1200)) for _ in years]
            L += [(seg, 0, None, "h"), (f"{seg} sales", 1, a, "l"), (f"{seg} costs", 1, c, "l"), (f"{seg} profit", 0, add(a, c), "s")]
        _fs(d, "Segment results", 60, 110, L, years, (190, 90, 90, 90))
        d.t(60, 420, "Notes: figures are unaudited. Costs are shown as negatives.", 7.5)
    d.reg("Company name", co, "text", syn="Entity")


# -- S4 pay documents --------------------------------------------------------
def s4(d, v):
    r = d.rng
    co, who = r.choice(CO), r.choice(PEOPLE)
    d.t(50, 48, co, 13, bold=True)
    d.t(560, 48, ["Pay Statement", "Payslip", "Salary Slip", "Earnings Statement", "Payslip", "Salary Slip"][v], 11, align="r")
    pd = d.day()
    info = [("Employee name", who, "text", who, "Name"), ("Employee ID", f"0{r.randrange(1000,9999)}", "id", None, "Staff no."),
            ("Pay date", d.date(pd), "date", pd, "Payment date"), ("Department", r.choice(["Finance", "Operations", "Sales"]), "text", None, "Dept")]
    for i, (l, t, k, val, s) in enumerate(info):
        d.kv(50 + (i % 2) * 270, 150 + (i % 2) * 270, 78 + (i // 2) * 15, l, t, k, val, s)
    ern = [("Basic pay" if v else "Regular", d.amt(2000, 6000)), ("Overtime" if v in (0, 3) else "Housing allowance", d.amt(100, 900)), ("Bonus" if v % 2 else "Transport allowance", d.amt(50, 400))]
    ded = [("Income tax", d.amt(200, 900)), ("Social security", d.amt(90, 300)), ("Health plan", d.amt(40, 200)), ("Pension", d.amt(50, 250))][: 3 + v % 2]
    ytd = r.randrange(2, 9)
    gross, td = round(sum(a for _n, a in ern), 2), round(sum(a for _n, a in ded), 2)
    net = round(gross - td, 2)
    E = [[n, M(d, a, False), M(d, round(a * ytd, 2), False)] for n, a in ern]
    D = [[n, M(d, a, False), M(d, round(a * ytd, 2), False)] for n, a in ded]
    if v in (0, 3):           # side by side, with hours
        rt = round(r.uniform(15, 60), 4)
        E = [[n, (f"{rt:.4f}", rt) if i == 0 else None, (f"{80-i*70}.00", float(80 - i * 70)) if i < 2 else None, m, yv] for i, (n, m, yv) in enumerate(E)]
        d.t(50, 132, "Earnings", 10, bold=True)
        y1 = d.table("Earnings", 50, 150, [("Type", 80, "text"), ("Rate", 45, "num"), ("Hours", 40, "num"), ("Current", 58, "money"), ("YTD", 62, "money")], E, size=8, style="rules")
        d.t(350, 132, "Deductions", 10, bold=True)
        y2 = d.table("Deductions", 350, 150, [("Deduction", 90, "text"), ("Current", 58, "money"), ("YTD", 62, "money")], D, size=8, style="rules")
        y = max(y1, y2) + 14
    elif v in (1, 4):         # stacked
        y = d.table("Earnings", 50, 140, [("Payments", 200, "text"), ("This period", 100, "money"), ("Year to date", 100, "money")], E, style="grid")
        y = d.table("Deductions", 50, y + 24, [("Deductions", 200, "text"), ("This period", 100, "money"), ("Year to date", 100, "money")], D, style="grid") + 14
    else:                     # boxed, amounts only
        y1 = d.table("Earnings", 50, 140, [("Earnings", 150, "text"), ("Amount", 90, "money")], [x[:2] for x in E], style="grid")
        y2 = d.table("Deductions", 310, 140, [("Deductions", 150, "text"), ("Amount", 90, "money")], [x[:2] for x in D], style="grid")
        y = max(y1, y2) + 14
    tot = [("Gross pay", gross, "Total earnings"), ("Total deductions", td, "Deductions total"), ("Net pay", net, "Take-home pay")]
    for i, (l, a, s) in enumerate(tot):
        if v == 3:
            d.rect(50 + i * 170, y, 220 + i * 170, y + 36)
            d.t(56 + i * 170, y + 12, l, 8)
            d.t(56 + i * 170, y + 28, d.money(a), 12, bold=True)
            d.reg(l, d.money(a), "money", a, s)
        else:
            d.kv(50, 300, y + i * 16, l, d.money(a), "money", a, s, align="r", bold=i == 2)
    if v in (1, 5):
        d.kv(50, 180, y + 70, "Bank account", f"****{r.randrange(1000,9999)}", "id", None)
    d.absent += [{"label": "Commission rate", "printed": False}, {"label": "Garnishment", "printed": False}]


# -- S5 commercial documents -------------------------------------------------
def s5(d, v):
    r = d.rng
    sup, cust = r.sample(CO, 2)
    kind = ["Invoice", "Purchase Order", "Tax Invoice", "Receipt", "Credit Note", "Invoice"][v]
    if v % 2 == 0:
        d.logo(68, 50)
    d.t(95, 50, sup, 13, bold=True)
    d.t(95, 64, r.choice(STREET), 8)
    d.t(95, 76, r.choice(CITY), 8)
    se, ce = mail(sup), mail(cust)
    if v != 3:
        d.t(95, 88, se, 8)
        d.reg("Supplier email", se, "text", syn="Vendor email")
    d.reg("Supplier", sup, "text", syn="Vendor name")
    d.t(560, 52, kind.upper(), 16, bold=True, align="r")
    no, day = f"{['INV','PO','TI','R','CN','F'][v]}-{r.randrange(10000,99999)}", d.day()
    due = day + dt.timedelta(days=30)
    d.kv(400, 490, 78, f"{kind} no", no, "id", None, "Document number")
    d.kv(400, 490, 92, "Date", d.date(day), "date", day, f"{kind} date")
    if v in (0, 2, 5):
        d.kv(400, 490, 106, "Due date", d.date(due), "date", due, "Payment due by")
    y = 130
    if v != 3:
        d.t(50, y, "Bill to" if v != 1 else "Ship to", 8, bold=True)
        d.t(50, y + 13, cust, 9)
        d.t(50, y + 25, r.choice(STREET), 8)
        if v in (0, 1):
            d.t(50, y + 37, ce, 8)
            d.reg("Customer email", ce, "text", syn="Buyer email")
        else:
            d.absent.append({"label": "Customer email", "printed": False})
        d.reg("Customer", cust, "text", syn="Bill-to name")
    if v in (2, 5):
        d.kv(330, 420, y + 13, "Supplier VAT no", f"GB{r.randrange(10**8,10**9)}", "id", None)
        d.absent.append({"label": "Customer VAT no", "printed": False})
    n = [4, 7, 5, 6, 3, 11][v]
    rate = [.0825, .07, .20, .05, .05, .19][v]
    sg = -1 if v == 4 else 1
    rows, sub = [], 0
    for i, it in enumerate(r.sample(ITEMS, n)):
        q, p = r.randrange(1, 40), d.amt(2, 300)
        a = round(q * p, 2)
        sub = round(sub + a, 2)
        if v in (0, 4):
            rows.append([it, N(str(q)), M(d, p, False), M(d, sg * a, False)])
        elif v == 1:
            rows.append([N(str(i + 1)), f"0{r.randrange(1000,9999)}", it, N(str(q)), M(d, p), M(d, a)])
        elif v == 2:
            rows.append([it, N(str(q)), M(d, p, False), ("20%", .2), M(d, a, False)])
        elif v == 3:
            rows.append([it, N(str(q)), M(d, a, False)])
        else:
            rows.append([DT(d, day - dt.timedelta(days=i)), it, N(str(q)), M(d, p, False), M(d, a, False)])
    std = [("Description", 240, "text"), ("Qty", 60, "int"), ("Unit price", 100, "money"), ("Amount", 110, "money")]
    cols = {0: std, 4: std,
            1: [("Line", 40, "int"), ("Item code", 70, "id"), ("Description", 170, "text"), ("Quantity", 60, "int"), ("Price", 80, "money"), ("Total", 90, "money")],
            2: [("Item", 200, "text"), ("Qty", 50, "int"), ("Rate", 80, "money"), ("VAT", 60, "pct"), ("Net", 100, "money")],
            3: [("Item", 150, "text"), ("Qty", 40, "int"), ("Price", 80, "money")],
            5: [("Date", 85, "date"), ("Service", 200, "text"), ("Hours", 50, "int"), ("Rate", 80, "money"), ("Amount", 95, "money")]}[v]
    y = d.table("Items", 50, 200, cols, rows, style=["grid", "zebra", "rules", "none", "grid", "rules"][v]) + 12
    tax = round(sub * rate, 2)
    tot = round(sub + tax, 2)
    tx = 50 + sum(w for _h, w, _k in cols)
    d.kv(tx - 190, tx, y, "Subtotal", d.money(sg * sub), "money", sg * sub, "Net total", align="r", colon=False)
    d.kv(tx - 190, tx, y + 15, f"Tax ({rate*100:g}%)", d.money(sg * tax), "money", sg * tax, "Tax amount", align="r", colon=False)
    d.kv(tx - 190, tx, y + 32, ["Amount due", "Order total", "Total due", "Total", "Total credit", "Amount due"][v],
         d.money(sg * tot), "money", sg * tot, "Total payable", align="r", bold=True, colon=False)
    d.t(50, y + 80, "Payment terms: net 30 days. Please quote the document number with every payment.", 8)
    d.absent += [{"label": "Discount", "printed": False}, {"label": "Shipping charge", "printed": False}]


# -- S6 long reports ---------------------------------------------------------
def s6(d, v):
    r, co = d.rng, d.rng.choice(CO)
    titles = ["General Ledger", "Vendor Master List", "Accounts Receivable Ageing", "Inventory Valuation", "Journal Entries", "Payroll Register"]
    d.t(50, 46, co, 12, bold=True)
    d.t(50, 62, titles[v], 10)
    rd = d.day()
    d.kv(400, 470, 46, "Report date", d.date(rd), "date", rd, "As of")
    n, rows = 92, []
    if v == 0:
        bal = d.amt(1000, 4000)
        for i in range(n):
            a, cr = d.amt(10, 800), r.random() < .5
            bal = round(bal + (-a if cr else a), 2)
            rows.append([DT(d, dt.date(2024, 1 + i // 10, 1 + i % 28)), f"JE{1000+i}", r.choice(TXN), None if cr else M(d, a, False), M(d, a, False) if cr else None, M(d, bal, False)])
        cols = [("Date", 80, "date"), ("Entry", 55, "id"), ("Narration", 165, "text"), ("Debit", 65, "money"), ("Credit", 65, "money"), ("Balance", 80, "money")]
    elif v == 1:
        rows = [[f"0{4000+i*7}", f"{r.choice(CO)} {i}", r.choice(STREET), r.choice(["Active", "Hold"]), f"{r.randrange(200,999)}-555-{r.randrange(1000,9999)}"] for i in range(n)]
        cols = [("Vendor ID", 60, "id"), ("Vendor name", 180, "text"), ("Address", 130, "text"), ("Status", 60, "text"), ("Phone", 85, "id")]
    elif v == 2:
        for i in range(n):
            b = [d.amt(1, 900) if r.random() < .5 else 0.0 for _ in range(4)]
            rows.append([f"{r.choice(CO)} {i}"] + [M(d, x, False) for x in b] + [M(d, round(sum(b), 2), False)])
        cols = [("Customer", 170, "text"), ("Current", 65, "money"), ("1-30 days", 65, "money"), ("31-60 days", 65, "money"), ("Over 60", 65, "money"), ("Total", 75, "money")]
    elif v == 3:
        for i in range(n):
            q, c = r.randrange(0, 400), d.amt(1, 80)
            rows.append([f"SKU-{2000+i}", f"{r.choice(ITEMS)} {i}", N(str(q)), M(d, c, False), M(d, round(q * c, 2), False)])
        cols = [("SKU", 70, "id"), ("Item", 190, "text"), ("On hand", 70, "int"), ("Unit cost", 80, "money"), ("Value", 100, "money")]
    elif v == 4:
        for i in range(n // 2):
            a, day = d.amt(50, 5000), dt.date(2024, 1 + i // 5, 1 + i % 28)
            rows.append([DT(d, day), f"{500+i}", r.choice(["Rent expense", "Supplies", "Travel"]), M(d, a, False), None])
            rows.append([DT(d, day), f"{500+i}", "Cash at bank", None, M(d, a, False)])
        cols = [("Date", 90, "date"), ("Journal no", 70, "id"), ("Account", 180, "text"), ("Debit", 80, "money"), ("Credit", 80, "money")]
    else:
        for i in range(n):
            g = d.amt(1500, 6000)
            t = round(g * .18, 2)
            rows.append([f"E{100+i}", r.choice(PEOPLE), N(f"{r.randrange(60,90)}.0", float), M(d, g, False), M(d, t, False), M(d, round(g - t, 2), False)])
        cols = [("Emp no", 60, "id"), ("Name", 150, "text"), ("Hours", 60, "num"), ("Gross", 80, "money"), ("Tax", 80, "money"), ("Net", 80, "money")]
    d.table(titles[v], 50, 96, cols, rows, style=["rules", "grid", "zebra", "none", "grid", "rules"][v], lead=25, continued=v % 2 == 0)
    d.t(d.W / 2, d.H - 28, f"Page {d.page}", 7, align="c")
    d.reg("Company", co, "text")


# -- S7 letters and contracts ------------------------------------------------
def s7(d, v):
    r = d.rng
    co, who = r.choice(CO), r.choice(PEOPLE)
    d.t(60, 60, co, 12, bold=True)
    d.t(60, 74, r.choice(STREET), 9)
    day, st = d.day(), d.day((2025, 1, 1), 200)
    d.t(60, 110, d.date(day), 9.5)
    d.reg("Letter date", d.date(day), "date", day, syn="Date")
    d.t(60, 136, who, 9.5)
    d.reg("Addressee", who, "text", syn="Recipient")
    a, b, pct = d.amt(5000, 90000), d.amt(500, 4000), r.choice([4.5, 6.25, 3.75])
    A, B, S = d.money(a), d.money(b), d.date(st)
    d.kv(60, 120, 160, "Reference", f"REF-{r.randrange(1000,9999)}", "id", None)
    body = [
        f"We are pleased to confirm a loan of {A} at an annual rate of {pct}% commencing on {S}. A monthly repayment of {B} is payable on the first business day of each month.",
        f"This engagement letter sets out our fees. The fixed fee for the audit is {A}. Out of pocket expenses are capped at {B}. Work begins on {S}.",
        f"Under the lease dated above the annual rent is {A} and the security deposit is {B}. The lease begins on {S} and rent increases by {pct}% each year.",
        f"Our records show a balance of {A} owed to you. Interest of {B} was added this year at {pct}%. Please reply before {S}.",
        f"The grant committee has awarded your organisation {A}. A first payment of {B} will be made on {S}. Unspent funds above {pct}% must be returned.",
        f"Your policy premium for the coming year is {A} with an excess of {B}. Cover starts on {S}. A no-claims discount of {pct}% has been applied."][v]
    labs = [("Loan amount", "Monthly repayment", "Start date"), ("Audit fee", "Expense cap", "Start date"), ("Annual rent", "Security deposit", "Lease start"),
            ("Balance owed", "Interest added", "Reply by"), ("Grant award", "First payment", "First payment date"), ("Annual premium", "Excess", "Cover start")][v]
    y = d.para(60, 190, body)
    d.reg(labs[0], A, "money", a, prose=True)
    d.reg(labs[1], B, "money", b, prose=True)
    d.reg(labs[2], S, "date", st, prose=True)
    y = d.para(60, y + 8, "Please read the attached terms with care and contact our office if any part of this letter is unclear. We value your continued business and look forward to working with you.")
    if v in (0, 1, 2, 4):
        rows = [[f"Stage {i + 1}", DT(d, st + dt.timedelta(days=30 * i)), M(d, round(a / 4, 2))] for i in range(4)]
        y = d.table("Schedule", 60, y + 30, [("Stage", 120, "text"), ("Date", 120, "date"), ("Amount", 100, "money")], rows, style="grid" if v % 2 else "rules")
    d.t(60, y + 40, "Yours sincerely,", 9.5)
    d.t(60, y + 80, r.choice([p for p in PEOPLE if p != who]), 9.5)
    d.absent += [{"label": "Guarantor", "printed": False}, {"label": "Termination fee", "printed": False}]


# -- other -------------------------------------------------------------------
def other(d, v):
    r = d.rng
    if v == 0:
        d.t(50, 50, "Mileage Log", 14, bold=True)
        d.kv(50, 110, 74, "Driver", r.choice(PEOPLE))
        rows = [[DT(d, dt.date(2024, 5, 2 + i)), r.choice(STREET), r.choice(STREET), N(f"{r.randrange(5,120)}.{r.randrange(10)}", float)] for i in range(9)]
        d.table("Trips", 50, 110, [("Date", 90, "date"), ("From", 150, "text"), ("To", 150, "text"), ("Miles", 60, "num")], rows)
    elif v == 1:
        d.t(d.W / 2, 60, "Capitalization Table", 14, bold=True, align="c")
        sh = [r.randrange(1000, 90000) for _ in range(5)]
        rows = [[p, r.choice(["Common", "Preferred"]), (f"{s:,}", s), (f"{s/sum(sh)*100:.2f}%", round(s / sum(sh), 4))] for p, s in zip(PEOPLE, sh)]
        d.table("Holders", 60, 110, [("Holder", 160, "text"), ("Class", 100, "text"), ("Shares", 90, "int"), ("Ownership", 90, "pct")], rows, style="rules")
        d.kv(60, 200, 260, "Total shares", f"{sum(sh):,}", "int", sum(sh))
    elif v == 2:
        d.t(50, 50, "Stock Count Sheet", 14, bold=True)
        d.kv(50, 130, 74, "Counted by", r.choice(PEOPLE))
        rows = [[f"B{r.randrange(10,99)}", it, N(str(r.randrange(0, 300))), N(str(r.randrange(0, 300)))] for it in ITEMS[:10]]
        d.table("Counts", 50, 110, [("Bin", 60, "id"), ("Item", 180, "text"), ("System", 70, "int"), ("Counted", 70, "int")], rows, style="zebra")
    elif v == 3:
        d.t(50, 50, "Utility Meter Reading", 14, bold=True)
        p, c, rt = r.randrange(1000, 5000), r.randrange(5000, 9000), f"0.{r.randrange(1000,9999)}"
        for i, (l, t, k, val) in enumerate([("Meter serial", f"M0{r.randrange(10000,99999)}", "id", None), ("Previous reading", f"{p:,}", "int", p),
                                            ("Current reading", f"{c:,}", "int", c), ("Units used", f"{c-p:,}", "int", c - p), ("Rate per unit", rt, "num", float(rt))]):
            d.kv(60, 220, 90 + i * 24, l, t, k, val)
    elif v == 4:
        d.t(50, 50, "Rent Roll", 14, bold=True)
        rows = [[f"Unit {i+1}0{i+2}", r.choice(PEOPLE) if i != 3 else "Vacant", M(d, d.amt(700, 2400)) if i != 3 else None, DT(d, d.day((2025, 1, 1))) if i != 3 else None] for i in range(7)]
        d.table("Units", 50, 90, [("Unit", 90, "text"), ("Tenant", 160, "text"), ("Monthly rent", 100, "money"), ("Lease ends", 100, "date")], rows)
    else:
        d.t(50, 50, "Daily Sales Report", 14, bold=True)
        dd = d.day()
        d.kv(50, 110, 74, "Date", d.date(dd), "date", dd)
        for i, (l, a) in enumerate([("Cash sales", d.amt(200, 900)), ("Card sales", d.amt(400, 3000)), ("Refunds", -d.amt(5, 60)), ("Tips", d.amt(10, 90))]):
            d.kv(50, 260, 110 + i * 18, l, d.money(a), "money", a, align="r", colon=False)
        rows = [[f"{8+i:02d}:00", N(str(r.randrange(1, 40))), M(d, d.amt(20, 300))] for i in range(6)]
        d.table("Hourly", 320, 110, [("Hour", 70, "text"), ("Tickets", 60, "int"), ("Sales", 90, "money")], rows, style="rules")


SHAPES = {"S1": s1, "S2": s2, "S3": s3, "S4": s4, "S5": s5, "S6": s6, "S7": s7, "other": other}
