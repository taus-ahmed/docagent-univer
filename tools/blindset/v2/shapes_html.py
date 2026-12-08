"""Blind set v2, HTML pages: three layouts (v 0-2) per shape. Invented names only."""
from __future__ import annotations

import datetime as dt

CO = ["Wexcombe Glassworks", "Arlo & Finch Surveyors", "Marrowby Textiles", "Kestrel Point Cafe", "Lindgrove Motors", "Osprey Lane Clinic",
      "Thistledown Print", "Corvane Systems", "Haddon Quay Boats", "Yarrow Street Bakery"]
PEOPLE = ["Ines Calloway", "Rafe Thornbury", "Sunita Bhel", "Milo Ostrander", "Freya Nakagawa", "Dorian Petch", "Lucia Ambrose", "Kwame Ellerby"]
STREET = ["9 Foundry Yard", "417 Alder Terrace", "62B Saltmarsh Lane", "1180 Prospect Avenue", "33 Ropewalk"]
TOWN = ["Westerby, IL 60188", "Port Anselm, ME 04032", "Sheffield S3 8GG", "Sharjah", "Cork T12 X9Y"]
ITEMS = ["Float glass 6mm", "Boundary survey", "Linen bolt 40m", "Espresso beans 5kg", "Brake disc pair", "Hearing test", "Letterpress cards",
         "Licence renewal", "Antifouling paint", "Sourdough case", "Onsite support", "Edge polishing", "Courier fee", "Alignment check"]
TX = ["POS Millgate Stores", "Standing order rent", "Salary credit", "Broadband direct debit", "Cash machine", "Faster payment", "Council levy",
      "Card refund", "Standing charge", "Dividend received", "Fuel Northway"]


def s1(h, v):
    r = h.rng
    yr = r.choice([2023, 2024, 2025])
    caps = r.sample(["Rental receipts", "Royalty income", "Allowable repairs", "Levy withheld", "Pension paid", "Foreign levy", "Grant received",
                     "Capital allowance", "Board fees", "Surcharge", "Mortgage interest", "State levy"], 8)
    blank = set(r.sample(range(8), 2))
    amts = [None if i in blank else h.amt(90, 60000) for i in range(8)]
    h.absent += [{"label": caps[i], "printed": True} for i in blank]
    name, idn, st = r.choice(PEOPLE), f"{r.randrange(100,999)}-{r.randrange(10,99)}-{r.randrange(1000,9999)}", r.choice(STREET)
    h.w(f'<div class="row"><h1>{h.s(["Landlord Income Certificate", "Directors Levy Summary", "Trust Distribution Form"][v], True)}</h1>'
        f'<div class="box">{h.s("Year")}<br>{h.s(yr, True)}</div></div>')
    h.reg("Year", yr, "year", yr, "Tax year")
    if v == 0:                                  # boxes in a grid, figure bottom right, box numbers with letters
        h.css = ".g{display:grid;grid-template-columns:1fr 1fr 1fr;margin-top:10px}.b{border:1px solid #222;height:46px;padding:2px 5px;position:relative;font-size:7.5pt}.b span{position:absolute;right:8px;bottom:3px;font-size:11pt}"
        h.w('<div class="g">')
        for lab, val, k in (("a Filer name", name, "text"), ("b Filer reference", idn, "id"), ("c Address", st, "text")):
            h.w(f'<div class="b">{h.s(lab)}<span>{h.s(val)}</span></div>')
            h.reg(lab[2:], val, k)
        for i, (c, a) in enumerate(zip(caps, amts)):
            h.w(f'<div class="b">{h.s(f"{i+1}{chr(97+i%2)} {c}")}<span>{h.s(h.m(a)[0]) if a else ""}</span></div>')
            if a:
                h.reg(c, h.m(a)[0], "money", a)
        h.w('</div>')
    elif v == 1:                                # label | box number | figure at the right, two columns side by side
        h.css = ".c{width:48%}.c td{border:1px solid #444;height:22px}"
        h.w(f'<div>{h.kvs([("Filer name", name), ("Filer reference", idn, "id")])}</div><div class="row">')
        for half in (range(4), range(4, 8)):
            h.w('<table class="c">')
            for i in half:
                h.w(f'<tr><td style="width:60%">{h.s(caps[i])}</td><td>{h.s(str(i+1))}</td><td class="r">{h.s(h.m(amts[i])[0]) if amts[i] else ""}</td></tr>')
                if amts[i]:
                    h.reg(caps[i], h.m(amts[i])[0], "money", amts[i])
            h.w('</table>')
        h.w('</div>')
    else:                                       # the figure on a line, its caption BELOW the line
        h.css = ".u{display:inline-block;width:30%;margin:12px 2.5% 0 0}.u div{border-bottom:1px solid #000;height:18px;font-size:11pt}.u small{font-size:7.5pt}"
        for lab, val, k in (("Filer name", name, "text"), ("Filer reference", idn, "id"), ("Address", st, "text")):
            h.w(f'<div class="u"><div>{h.s(val)}</div><small>{h.s(lab)}</small></div>')
            h.reg(lab, val, k)
        for c, a in zip(caps, amts):
            h.w(f'<div class="u"><div>{h.s(h.m(a)[0]) if a else "&nbsp;"}</div><small>{h.s(c)}</small></div>')
            if a:
                h.reg(c, h.m(a)[0], "money", a)
    d = h.day()
    h.w("<br>" + h.kvs([("Date signed", h.date(d), "date", d, "Signature date")]))
    h.mess(footer="Keep this certificate with your papers. Form code LC-7.", stray="Batch 0093-K")
    h.absent.append({"label": "Agent telephone", "printed": False})


def s2(h, v):
    r = h.rng
    start, n = dt.date(2025, r.randrange(1, 11), 1), [16, 22, 28][v]
    who, acct, opening = r.choice(PEOPLE), f"{r.randrange(10**7, 10**8)}", h.amt(900, 7000)
    tx, bal = [], opening
    for i in range(n):
        c, a = r.random() < .35, h.amt(4, 700)
        bal = round(bal + (a if c else -a), 2)
        tx.append((start + dt.timedelta(days=int(i * 27 / n)), f"{r.choice(TX)} {r.randrange(1000,9999)}", a, c, bal))
    cin, cout = round(sum(t[2] for t in tx if t[3]), 2), round(sum(t[2] for t in tx if not t[3]), 2)
    end = start + dt.timedelta(days=27)
    h.w(f'<div class="row"><h1>{h.s(["Brackenford Building Society", "Union of Tidewater Savers", "Ledgerline Card"][v], True)}</h1><div>{h.s("Statement of account")}</div></div>')
    if v == 0:                                   # day printed once per group
        h.w('<div class="row">' + h.kvs([("Customer", who, "text", None, "Account holder"), ("Account no", acct, "id", None, "Account number"),
                                         ("From", h.date(start), "date", start, "Period start"), ("To", h.date(end), "date", end, "Period end")])
            + h.kvs([("Balance brought forward", h.m(opening)[0], "money", opening, "Opening balance"), ("Paid in", h.m(cin)[0], "money", cin, "Total credits"),
                     ("Paid out", h.m(cout)[0], "money", cout, "Total debits"), ("Balance carried forward", h.m(bal)[0], "money", bal, "Closing balance")]) + "</div>")
        h.w(h.table("Transactions", [("Date", "date"), ("Particulars", "text"), ("Paid out", "money"), ("Paid in", "money"), ("Balance", "money")],
                    [[h.dt(d), t, None if c else h.m(a), h.m(a) if c else None, h.m(b)] for d, t, a, c, b in tx], "bare"))
    elif v == 1:                                 # two tables, one for each direction
        h.w(h.kvs([("Member", who, "text", None, "Account holder"), ("Member number", acct, "id", None, "Account number")]))
        h.css = ".sum td{border:1px solid #999;padding:6px 14px}"
        h.w('<table class="sum"><tr>')
        for l, a, s in (("Start balance", opening, "Opening balance"), ("Deposits", cin, "Total credits"), ("Withdrawals", cout, "Total debits"), ("End balance", bal, "Closing balance")):
            h.w(f'<td>{h.s(l)}<br>{h.s(h.m(a, True)[0], True)}</td>')
            h.reg(l, h.m(a, True)[0], "money", a, s)
        h.w('</tr></table>')
        for name, want in (("Deposits and credits", True), ("Withdrawals and debits", False)):
            h.w(f'<h2>{h.s(name, True)}</h2>' + h.table(name, [("Posted", "date"), ("Description", "text"), ("Amount", "money")],
                [[h.dt(d), t, h.m(a)] for d, t, a, c, _b in tx if c == want], "zeb", foot=(f"Total {name.lower()}", h.m(cin if want else cout)[0], cin if want else cout)))
    else:                                        # a card: credits marked CR, a payment slip that repeats the account
        h.style = "cr"
        new = round(opening + cout - cin, 2)
        h.w(h.kvs([("Cardholder", who), ("Card account", acct, "id"), ("Previous balance", h.m(opening)[0], "money", opening),
                   ("Payments received", h.m(-cin)[0], "money", -cin), ("New charges", h.m(cout)[0], "money", cout), ("New balance", h.m(new)[0], "money", new, "Amount owed")]))
        h.w(h.table("Charges", [("Trans date", "date"), ("Post date", "date"), ("Merchant", "text"), ("Amount", "money")],
                    [[h.dt(d - dt.timedelta(days=1)), h.dt(d), t, h.m(-a if c else a)] for d, t, a, c, _b in tx], "grid"))
        mn = round(max(25, new * .03), 2)
        h.w('<div style="border-top:1px dashed #000;margin-top:14px;padding-top:6px">' + f'{h.s("Detach and return with your payment", True)}'
            + h.kvs([("Account", acct, "id", None, None, ":", False), ("Minimum payment", h.m(mn)[0], "money", mn, "Minimum due")]) + "</div>")
    h.mess(watermark="COPY" if v == 1 else None, footer="Registered office: 2 Guildhall Row. Lines open 8am to 8pm.", stray="SEQ 004417")
    h.absent.append({"label": "Sort code", "printed": False})


def _fs(h, name, cols, lines):
    """lines: str = a heading; (label, [values], total?)"""
    o = ['<table class="t fs"><thead><tr><th></th>' + "".join(f'<th class="r">{h.s(c, True)}</th>' for c in cols) + "</tr></thead>"]
    tr = []
    for ln in lines:
        if isinstance(ln, str):
            o.append(f'<tr><td class="sec" colspan="{len(cols)+1}">{h.s(ln, True)}</td></tr>')
            continue
        lab, vals, tot = ln
        o.append(f'<tr class="{"foot" if tot else ""}"><td style="padding-left:{4 if tot else 22}px">{h.s(lab, tot)}</td>')
        row = [{"text": lab, "value": lab, "kind": "text"}]
        for x in vals:
            if x is None:
                o.append("<td></td>")
                row.append(None)
                continue
            t, val = x if isinstance(x, tuple) else h.m(x)
            o.append(f'<td class="r">{h.s(t, tot)}</td>')
            row.append({"text": t, "value": val, "kind": "pct" if str(t).endswith("%") else "int" if isinstance(val, int) else "money"})
        o.append("</tr>")
        tr.append(row)
    h.tables.append({"name": name, "columns": ["Item"] + list(cols), "kinds": ["text"] + ["money"] * len(cols), "rows": tr})
    return "".join(o) + "</table>"


def s3(h, v):
    r, co = h.rng, h.rng.choice(CO)
    h.w(f'<div style="text-align:center"><h1>{h.s(co, True)}</h1>')
    two = lambda lo, hi, k=2: [round(float(r.randrange(lo, hi)), 2) for _ in range(k)]
    add = lambda *xs: [round(sum(x), 2) for x in zip(*xs)]
    neg = lambda x: [-y for y in x]
    h.style = "int"
    h.fmt_neg = "paren"
    M = lambda xs: [(f"({abs(x):,.0f})" if x < 0 else f"{x:,.0f}", x) for x in xs]
    if v == 0:                                    # balance sheet with a Notes column
        h.p("Statement of financial position", "font-size:12pt", True)
        h.p("at 31 March 2025, in thousands", "")
        h.w("</div>")
        a, b, c, d, e, f = (two(200, 9000) for _ in range(6))
        nca, ca = add(a, b), add(c, d)
        ta = add(nca, ca)
        eq = add(ta, neg(e), neg(f))
        L = ["Non-current assets", ("Property", [("4", 4)] + M(a), False), ("Goodwill", [("5", 5)] + M(b), False), ("Total non-current assets", [None] + M(nca), True),
             "Current assets", ("Stock", [None] + M(c), False), ("Debtors", [("7", 7)] + M(d), False), ("Total current assets", [None] + M(ca), True), ("Total assets", [None] + M(ta), True),
             "Liabilities", ("Bank loans", [("9", 9)] + M(neg(e)), False), ("Creditors", [None] + M(neg(f)), False), ("Net assets", [None] + M(eq), True)]
        h.w(_fs(h, "Position", ["Note", "2025", "2024"], L))
    elif v == 1:                                  # percent of revenue beside each figure
        h.p("Profit and loss account", "font-size:12pt", True)
        h.p("Year ended 30 September 2025", "")
        h.w("</div>")
        rev, cos = two(80000, 99000, 1), two(30000, 50000, 1)
        ex = [two(2000, 7000, 1) for _ in range(5)]
        pc = lambda x: (f"{x[0]/rev[0]*100:.1f}%", round(x[0] / rev[0], 4))
        gp, te = add(rev, neg(cos)), add(*ex)
        ln = lambda l, x, t=False: (l, M(x) + [pc(x)], t)
        h.w(_fs(h, "Profit and loss", ["2025", "% of sales"], [ln("Sales", rev), ln("Cost of sales", neg(cos)), ln("Gross profit", gp, True), "Overheads"]
            + [ln(n, x) for n, x in zip(["Staff costs", "Premises", "Motor", "Professional fees", "Depreciation"], ex)]
            + [ln("Total overheads", te, True), ln("Profit before tax", add(gp, neg(te)), True)]))
    else:                                         # departments across
        h.p("Departmental results, six months to June 2025", "font-size:12pt", True)
        h.w("</div>")
        deps = ["Workshop", "Retail", "Online", "Total"]
        def ln(l, lo, hi, s=1):
            x = [s * float(r.randrange(lo, hi)) for _ in range(3)]
            return x + [sum(x)]
        a, b, c, d = ln("", 9000, 40000), ln("", 2000, 8000, -1), ln("", 500, 1500, -1), ln("", 100, 900, -1)
        h.w(_fs(h, "Departments", deps, [("Turnover", M(a), False), ("Materials", M(b), False), ("Wages", M(c), False), ("Sundries", M(d), False), ("Contribution", M(add(a, b, c, d)), True)]))
        h.p("The accompanying notes form part of these results.", "font-size:8pt")
    h.reg("Company name", co, "text", syn="Entity")
    h.mess(watermark="DRAFT" if v == 2 else None, footer="Unaudited. Prepared by management.")


def s4(h, v):
    r, co, who = h.rng, h.rng.choice(CO), h.rng.choice(PEOPLE)
    d = h.day()
    if v == 2:
        h.cur = "AED"
    ern = [("Basic", h.amt(1500, 5200)), ("Shift premium", h.amt(40, 300)), ("Travel", h.amt(20, 200))]
    ded = [("Income levy", h.amt(150, 700)), ("National insurance", h.amt(60, 250)), ("Union dues", h.amt(8, 40)), ("Season ticket loan", h.amt(20, 90))]
    g, t = round(sum(x[1] for x in ern), 2), round(sum(x[1] for x in ded), 2)
    y = r.randrange(3, 11)
    h.w(f'<div class="row"><h1>{h.s(co, True)}</h1><div>{h.s(["Pay advice", "Earnings record", "Salary certificate"][v])}</div></div>')
    info = [("Name", who, "text", None, "Employee name"), ("Payroll no", f"00{r.randrange(100,999)}", "id", None, "Employee ID"),
            ("Paid on", h.date(d), "date", d, "Pay date"), ("Tax code", f"{r.randrange(900,1300)}L", "id")]
    tot = [("Gross", h.m(g)[0], "money", g, "Gross pay"), ("Deductions total", h.m(t)[0], "money", t, "Total deductions"), ("Net payable", h.m(g - t, True)[0], "money", round(g - t, 2), "Net pay")]
    if v == 0:                                    # three panels side by side
        h.css = ".row>div{flex:1}"
        h.w(f'<div class="row"><div class="box">{h.kvs(info)}</div><div>'
            + h.table("Payments", [("Payment", "text"), ("Amount", "money")], [[n, h.m(a)] for n, a in ern], "grid") + '</div><div>'
            + h.table("Stoppages", [("Stoppage", "text"), ("Amount", "money")], [[n, h.m(a)] for n, a in ded], "grid") + "</div></div>" + h.kvs(tot))
    elif v == 1:                                  # one wide table with sections, YTD, hours
        h.w(h.kvs(info))
        rt = round(r.uniform(14, 40), 2)
        rows = [[ern[0][0], (f"{150.0:.1f}", 150.0), (f"{rt:.2f}", rt), h.m(ern[0][1]), h.m(ern[0][1] * y)]] + [[n, None, None, h.m(a), h.m(a * y)] for n, a in ern[1:]]
        h.w(f'<h2>{h.s("Earnings", True)}</h2>' + h.table("Earnings", [("Description", "text"), ("Hours", "num"), ("Rate", "num"), ("This period", "money"), ("Year to date", "money")], rows, "bare"))
        h.w(f'<h2>{h.s("Deductions", True)}</h2>' + h.table("Deductions", [("Description", "text"), ("This period", "money"), ("Year to date", "money")], [[n, h.m(a), h.m(a * y)] for n, a in ded], "bare"))
        h.w(h.kvs(tot))
    else:
        h.w(f'<div class="row">{h.kvs(info[:2])}{h.kvs(info[2:])}</div>')
        h.w('<div class="row"><div style="flex:1">' + h.table("Earnings", [("Earnings", "text"), ("AED", "money")], [[n, h.m(a)] for n, a in ern], "dark")
            + '</div><div style="flex:1">' + h.table("Deductions", [("Deductions", "text"), ("AED", "money")], [[n, h.m(a)] for n, a in ded], "dark") + "</div></div>" + h.kvs(tot))
    h.mess(watermark="CONFIDENTIAL" if v == 1 else None, footer="Queries to the payroll office within 14 days.")
    h.absent += [{"label": "Commission", "printed": False}, {"label": "Pension scheme", "printed": False}]


def s5(h, v):
    r = h.rng
    sup, cust = r.sample(CO, 2)
    no, d = f"{['A','ORD/','T'][v]}{r.randrange(10000,99999)}", h.day()
    h.cur = ["EUR", "AED", "USD"][v]
    if v == 0:
        h.style = "eu"
    n = [5, 8, 6][v]
    rows, sub = [], 0.0
    for it in r.sample(ITEMS, n):
        q, p = r.randrange(1, 30), h.amt(3, 240)
        sub = round(sub + round(q * p, 2), 2)
        rows.append((it, q, p, round(q * p, 2)))
    if v == 0:                                    # EU number format, two-column letterhead, tax summary
        tax = round(sub * .21, 2)
        h.w(f'<div class="row"><div><h1>{h.s(sup, True)}</h1>{h.s(r.choice(STREET))}<br>{h.s(r.choice(TOWN))}</div><div class="box">'
            + h.kvs([("Invoice", no, "id", None, "Invoice number"), ("Dated", h.date(d), "date", d, "Invoice date"), ("Due", h.date(d + dt.timedelta(days=21)), "date", d + dt.timedelta(days=21), "Due date")]) + "</div></div>")
        h.w(f'<p>{h.s("Invoice to")}<br>{h.s(cust, True)}</p>')
        h.w(h.table("Lines", [("Description", "text"), ("Qty", "int"), ("Price", "money"), ("Line total", "money")], [[i, (str(q), q), h.m(p), h.m(a)] for i, q, p, a in rows], "dark"))
        h.w('<div style="margin-left:55%">' + h.kvs([("Net", h.m(sub, True)[0], "money", sub, "Subtotal"), ("VAT 21%", h.m(tax, True)[0], "money", tax, "Tax amount"), ("To pay", h.m(sub + tax, True)[0], "money", round(sub + tax, 2), "Total due")]) + "</div>")
    elif v == 1:                                  # purchase order, two-line descriptions, total that does not add up
        tot = round(sub + 90, 2)
        h.w(f'<div style="text-align:center"><h1>{h.s("PURCHASE ORDER", True)}</h1></div><div class="row"><div class="box">{h.s("Supplier", True)}<br>{h.s(cust)}<br>{h.s(r.choice(STREET))}</div>'
            f'<div class="box">{h.s("Deliver to", True)}<br>{h.s(sup)}<br>{h.s(r.choice(STREET))}</div></div>')
        h.reg("Deliver to", sup)
        h.w(h.kvs([("Order ref", no, "id", None, "Order number"), ("Order date", h.date(d), "date", d, "Date")]))
        h.w(h.table("Lines", [("No", "int"), ("Code", "id"), ("Goods", "text"), ("Units", "int"), ("Each", "money"), ("Value", "money")],
                    [[(str(k + 1), k + 1), f"0{r.randrange(100,999)}-{k}", f"{i} as quoted, packed for export", (str(q), q), h.m(p), h.m(a)] for k, (i, q, p, a) in enumerate(rows)], "grid"))
        h.w(h.kvs([("Order value", h.m(tot, True)[0], "money", tot, "Total")]))
    else:                                         # a shop receipt: narrow, courier type
        h.css = "body{width:74mm;font:9pt 'Courier New'}.t{font-size:9pt}"
        tax = round(sub * .0725, 2)
        h.p(sup, "text-align:center", True)
        h.p(r.choice(STREET), "text-align:center")
        h.w(h.kvs([("Ticket", no, "id", None, "Receipt number"), ("Date", h.date(d), "date", d)]))
        h.w(h.table("Lines", [("Item", "text"), ("Qty", "int"), ("Price", "money")], [[i, (str(q), q), h.m(a)] for i, q, _p, a in rows], "x"))
        h.w(h.kvs([("SUBTOTAL", h.m(sub)[0], "money", sub), ("SALES TAX", h.m(tax)[0], "money", tax), ("TOTAL", h.m(sub + tax, True)[0], "money", round(sub + tax, 2))]))
        h.p("Thank you for your visit", "text-align:center")
    if v != 2:
        h.reg("Supplier" if v == 0 else "Vendor", sup if v == 0 else cust)
        h.mess(watermark="PAID COPY" if v == 1 else None, footer="Goods remain ours until paid in full.", stray="p/n 88-1")
    h.absent += [{"label": "Discount", "printed": False}]


def s6(h, v):
    r, co = h.rng, h.rng.choice(CO)
    h.w(f'<h1>{h.s(["Member Directory", "Payroll Costs by Team", "Asset Register"][v], True)}</h1>{h.s(co)}')
    h.reg("Company", co)
    if v == 0:                                    # names and addresses, no amounts
        rows = [[f"M{300+i}", f"{r.choice(PEOPLE)}", f"{r.randrange(1,99)} {r.choice(STREET).split(' ',1)[1]}", r.choice(TOWN), f"0{r.randrange(100,999)} {r.randrange(1000,9999)}"] for i in range(95)]
        h.w(h.table("Members", [("Member", "id"), ("Name", "text"), ("Street", "text"), ("Town", "text"), ("Telephone", "id")], rows, "zeb"))
    elif v == 1:                                  # grouped, a subtotal after each group
        rows, allr, tot = [], [], 0.0
        for g in ["Joinery", "Upholstery", "Dispatch", "Accounts"]:
            rows.append(g)
            sub = 0.0
            for _ in range(18):
                a, b = h.amt(700, 3000), h.amt(50, 400)
                sub = round(sub + a + b, 2)
                rows.append([f"{r.choice(PEOPLE)} {r.randrange(10,99)}", h.m(a), h.m(b), h.m(a + b)])
            rows.append([f"{g} subtotal", None, None, h.m(sub)])
            tot = round(tot + sub, 2)
        h.w(h.table("Costs", [("Employee", "text"), ("Pay", "money"), ("On-costs", "money"), ("Total", "money")], rows, "bare", foot=("Grand total", h.m(tot)[0], tot)))
    else:                                         # ten columns, landscape
        rows = []
        for i in range(60):
            c, dp = h.amt(500, 40000), h.amt(20, 400)
            rows.append([f"FA-{100+i}", r.choice(ITEMS), r.choice(["Yard", "Shop", "Office"]), h.dt(h.day((2019, 1, 1), 1500)), h.m(c), (f"{r.choice([10,20,25])}%", None), h.m(dp), h.m(round(c - dp, 2)), r.choice(PEOPLE).split()[0], r.choice(["A", "B", "C"])])
            rows[-1][5] = (rows[-1][5][0], int(rows[-1][5][0][:-1]) / 100)
        h.w(h.table("Assets", [("Tag", "id"), ("Asset", "text"), ("Site", "text"), ("Bought", "date"), ("Cost", "money"), ("Rate", "pct"), ("Charge", "money"), ("Book value", "money"), ("Keeper", "text"), ("Grade", "text")], rows, "grid"))
    h.mess(footer="Printed from the company system. Not for publication.", stray="RPT-22")


def s7(h, v):
    r, co, who = h.rng, h.rng.choice(CO), h.rng.choice(PEOPLE)
    a, b, d, st = h.amt(3000, 70000), h.amt(100, 2000), h.day(), h.day((2026, 1, 1), 200)
    A, B, S = h.m(a, True)[0], h.m(b, True)[0], h.date(st)
    h.w(f'<div style="text-align:right">{h.s(co, True)}<br>{h.s(r.choice(STREET))}</div><p>{h.s(h.date(d))}</p>')
    h.reg("Letter date", h.date(d), "date", d, "Date")
    h.w(f'<p>{h.s("Dear " + who)}</p>')
    body, labs = [(f"We write to confirm your appointment as store manager. Your yearly salary will be {A}, with a joining award of {B} payable once. You will start on {S}.", ("Yearly salary", "Joining award", "Start date")),
                  (f"Following the survey, the cost of the roof repair is estimated at {A}. A deposit of {B} is needed to reserve the crew, who can begin on {S}.", ("Repair cost", "Deposit", "Start date")),
                  (f"You have an unpaid balance of {A} on your account. A late charge of {B} will be added unless the balance is cleared before {S}.", ("Unpaid balance", "Late charge", "Pay by"))][v]
    h.w(f'<p style="line-height:1.6">{h.s(body)}</p>')
    h.reg(labs[0], A, "money", a, prose=True)
    h.reg(labs[1], B, "money", b, prose=True)
    h.reg(labs[2], S, "date", st, prose=True)
    if v != 1:
        rows = [[f"Part {i+1}", h.dt(st + dt.timedelta(days=28 * i)), h.m(round(a / 5, 2))] for i in range(5)]
        h.w(h.table("Schedule", [("Part", "text"), ("When", "date"), ("Sum", "money")], rows, "grid"))
    h.w(f'<p>{h.s("Please sign one copy and send it back to us.")}</p><p>{h.s("With kind regards")}</p><p>{h.s(r.choice(PEOPLE))}</p>')
    h.mess(footer=f"{co}, registered in the county of Alder.")
    h.absent += [{"label": "Guarantor", "printed": False}]


def other(h, v):
    r = h.rng
    if v == 0:
        h.w(f'<h1>{h.s("Shift Rota", True)}</h1>')
        days = ["Mon", "Tue", "Wed", "Thu", "Fri"]
        h.w(h.table("Rota", [("Person", "text")] + [(d, "num") for d in days] + [("Hours", "num")],
                    [[p] + [(f"{x:.1f}", x) for x in xs] + [(f"{sum(xs):.1f}", sum(xs))] for p, xs in ((p, [r.randrange(4, 18) / 2 for _ in days]) for p in PEOPLE[:6])], "grid"))
    elif v == 1:
        h.w(f'<h1>{h.s("Price List", True)}</h1>')
        h.w('<div class="row">')
        for half, nm in ((ITEMS[:6], "Standard"), (ITEMS[6:12], "Premium")):
            h.w(f'<div style="flex:1"><h2>{h.s(nm, True)}</h2>' + h.table(nm, [("Product", "text"), ("Price", "money")], [[i, h.m(h.amt(3, 300), True)] for i in half], "bare") + "</div>")
        h.w("</div>")
    else:
        h.w(f'<h1>{h.s("Vehicle Inspection", True)}</h1>')
        d = h.day()
        h.w(h.kvs([("Registration", f"KX{r.randrange(10,99)} LMO", "id"), ("Odometer", f"{r.randrange(20000,90000):,}", "int"), ("Inspected", h.date(d), "date", d), ("Inspector", r.choice(PEOPLE))]))
        h.fields[1]["value"] = int(h.fields[1]["text"].replace(",", ""))
        h.w(h.table("Checks", [("Check", "text"), ("Reading", "num"), ("Limit", "num"), ("Result", "text")],
                    [[n, (f"{x:.1f}", x), (f"{l:.1f}", l), "Pass" if x >= l else "Fail"] for n, x, l in ((n, r.randrange(10, 90) / 10, 1.6) for n in ["Front left tyre", "Front right tyre", "Rear left tyre", "Rear right tyre", "Brake pad"])], "zeb"))


SHAPES = {"S1": s1, "S2": s2, "S3": s3, "S4": s4, "S5": s5, "S6": s6, "S7": s7, "other": other}
