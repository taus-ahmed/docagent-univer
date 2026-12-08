"""Blind set v3 (RUN T18): three layouts per shape that v2 does not have. v 0 and
1 are HTML pages printed by Edge, v 2 is reportlab. Invented names only."""
from __future__ import annotations

import datetime as dt

CO = ["Pellworth Tannery", "Juniper & Holt Opticians", "Scarrow Vale Dairy", "Bramhope Kilns", "Nettlefold Cycles", "Oxlip Garden Centre",
      "Tarn House Dental", "Quillane Freight", "Vesper Street Records", "Elmsworth Joiners"]
PEOPLE = ["Odile Farrant", "Tomas Whitlock", "Priya Desmond", "Ewan Castellan", "Hana Lindqvist", "Jerome Abiodun", "Marta Sileby", "Colm Verrity"]
STREET = ["14 Tannery Row", "808 Larch Boulevard", "5A Millrace Court", "2207 Quarry Road", "71 Candle Lane"]
TOWN = ["Dunmore, OH 43017", "Lakefield, VT 05401", "Leeds LS2 7QX", "Ajman", "Galway H91 K2P"]
ITEMS = ["Saddle leather hide", "Reading lenses", "Whole milk 10L", "Stoneware tile", "Chain set", "Bare root rose", "Night guard", "Pallet haulage",
         "Pressing plant fee", "Oak tread", "Frame fitting", "Glaze sample", "Wheel truing", "Cold storage", "Compost 50L"]
TX = ["Ferry ticket", "Wage received", "Book club", "Gym dues", "Transfer out", "Transfer in", "Pharmacy Elm St", "Parking meter", "Tool hire",
      "Interest paid", "Water board", "Bakery Northgate", "Refund shoes"]


def add(xs):
    return round(sum(xs), 2)


# -- HTML --------------------------------------------------------------------
def h_s1(h, v):
    r = h.rng
    caps = r.sample(["Farm receipts", "Timber sales", "Feed purchased", "Drainage relief", "Land tax", "Rates refunded", "Seed grant", "Vet charges",
                     "Contract work", "Quota income", "Fencing cost", "Water levy"], 8)
    blank = set(r.sample(range(8), 2))
    am = [None if i in blank else h.amt(80, 70000) for i in range(8)]
    h.absent += [{"label": caps[i], "printed": True} for i in blank]
    who, idn, yr = r.choice(PEOPLE), f"{r.randrange(100,999)} {r.randrange(1000,9999)} {r.randrange(100,999)}", r.choice([2023, 2024, 2025])
    h.reg("Holding year", yr, "year", yr, "Year")
    h.w(f'<h1>{h.s(["Holding Return", "Grazing Statement"][v], True)}</h1>')
    if v == 0:                                  # one line per entry: number, words, dotted line, boxed figure; bars between parts
        h.w(h.kvs([("Holder", who, "text", None, "Name"), ("Holding ref", idn, "id"), ("Holding year", yr, "year", yr, None, ":", False)]))
        h.css = ".ln td{border-bottom:1px dotted #777;height:20px}.ln .f{border:1px solid #000;width:110px}.bar{background:#222;color:#fff;padding:2px 6px;margin-top:8px}"
        for part, rng in (("Part I", range(4)), ("Part II", range(4, 8))):
            h.w(f'<div class="bar">{h.s(part, True)}</div><table class="ln" style="width:100%">')
            for i in rng:
                h.w(f'<tr><td style="width:30px">{h.s(f"{10+i}")}</td><td>{h.s(caps[i])}</td><td style="width:34px">{h.s(f"{10+i}a")}</td><td class="f r">{h.s(h.m(am[i])[0]) if am[i] else ""}</td></tr>')
            h.w("</table>")
    else:                                       # captions in one row, figures in the row under it, four across
        h.css = ".q{width:100%;margin-top:8px}.q td,.q th{border:1px solid #333;width:25%}.q th{font-size:7pt;font-weight:normal;background:#eef}.q td{height:24px;font-size:11pt}"
        rows = [[("Holder", who), ("Holding ref", idn), ("Holding year", yr)]] + [[(caps[i], h.m(am[i])[0] if am[i] else "") for i in half] for half in (range(4), range(4, 8))]
        for k, row in enumerate(rows):
            h.w('<table class="q"><tr>' + "".join(f"<th>{h.s(a)}</th>" for a, _ in row) + "</tr><tr>" + "".join(f"<td>{h.s(b) if b != '' else ''}</td>" for _, b in row) + "</tr></table>")
        h.reg("Holder", who, "text", syn="Name")
        h.reg("Holding ref", idn, "id")
    for c, a in zip(caps, am):
        if a:
            h.reg(c, h.m(a)[0], "money", a)
    h.mess(footer="Send this return to the land office by post.", stray="LO-118")
    h.absent.append({"label": "Solicitor", "printed": False})


def h_s2(h, v):
    r = h.rng
    d0, n, opening = dt.date(2025, r.randrange(1, 11), 2), [14, 26][v], h.amt(700, 6000)
    tx, bal = [], opening
    for i in range(n):
        c, a = r.random() < .4, h.amt(3, 800)
        bal = round(bal + (a if c else -a), 2)
        tx.append((d0 + dt.timedelta(days=int(i * 13 / n) * 2), f"{r.choice(TX)} {r.randrange(100,999)}", a, c, bal))
    who, ac = r.choice(PEOPLE), f"{r.randrange(10**9, 10**10)}"
    h.w(f'<h1>{h.s(["Pocketlane", "Harrowgate Cooperative Bank"][v], True)}</h1>')
    info = [("Account owner", who, "text", None, "Account holder"), ("Account", ac, "id", None, "Account number"), ("Starting balance", h.m(opening, True)[0], "money", opening, "Opening balance"),
            ("Ending balance", h.m(bal, True)[0], "money", bal, "Closing balance")]
    h.w(h.kvs(info))
    if v == 0:                                  # two printed lines for each movement: name + amount, day + balance
        h.css = ".two{width:100%}.two td{padding:1px 6px}.two .b{color:#666;font-size:8pt;border-bottom:1px solid #ddd}"
        h.w(f'<table class="two"><tr><td>{h.s("Description", True)}<br>{h.s("Date", True)}</td><td class="r">{h.s("Amount", True)}<br>{h.s("Balance", True)}</td></tr>')
        rows = []
        for d, t, a, c, b in tx:
            A, B = h.m(a if c else -a), h.m(b)
            h.w(f'<tr><td>{h.s(t)}</td><td class="r">{h.s(A[0])}</td></tr><tr><td class="b">{h.s(h.date(d))}</td><td class="b r">{h.s(B[0])}</td></tr>')
            rows.append([{"text": t, "value": t, "kind": "text"}, {"text": h.date(d), "value": d.isoformat(), "kind": "date"},
                         {"text": A[0], "value": A[1], "kind": "money"}, {"text": B[0], "value": B[1], "kind": "money"}])
        h.w("</table>")
        h.tables.append({"name": "Activity", "columns": ["Description", "Date", "Amount", "Balance"], "kinds": ["text", "date", "money", "money"], "rows": rows})
    else:                                       # a code column, and a second table with the fees
        h.w(h.table("Entries", [("Day", "date"), ("Code", "id"), ("Entry", "text"), ("Money out", "money"), ("Money in", "money"), ("Balance", "money")],
                    [[h.dt(d), r.choice(["BP", "DD", "TFR", "INT"]), t, None if c else h.m(a), h.m(a) if c else None, h.m(b)] for d, t, a, c, b in tx], "dark"))
        f = [h.amt(1, 9), h.amt(1, 9)]
        h.w(f'<h2>{h.s("Fees this period", True)}</h2>' + h.table("Fees", [("Fee", "text"), ("Charged", "money")], [["Paper statement", h.m(f[0])], ["Foreign use", h.m(f[1])]], "bare", foot=("Fees total", h.m(add(f))[0], add(f))))
    h.mess(footer="Questions? Write to the customer desk.", stray="ST/9")
    h.absent.append({"label": "Branch code", "printed": False})


def h_s3(h, v):
    from shapes_html import _fs
    r, co = h.rng, h.rng.choice(CO)
    P = lambda x: (f"({abs(x):,.2f})" if x < 0 else f"{x:,.2f}", round(x, 2))
    h.w(f'<h1>{h.s(co, True)}</h1>')
    h.reg("Company name", co, "text", syn="Entity")
    if v == 0:                                  # actual, budget, difference
        h.p("Actual against budget, third quarter 2025", "", True)
        ln = lambda l, a, b, t=False: (l, [P(a), P(b), P(round(a - b, 2))], t)
        inc = [(n, h.amt(5000, 30000), h.amt(5000, 30000)) for n in ("Shop takings", "Trade orders", "Repairs")]
        out = [(n, h.amt(800, 6000), h.amt(800, 6000)) for n in ("Wages", "Rent and rates", "Vans", "Card fees")]
        ti, to = [add(x[k] for x in inc) for k in (1, 2)], [add(x[k] for x in out) for k in (1, 2)]
        h.w(_fs(h, "Budget", ["Actual", "Budget", "Difference"], ["Takings"] + [ln(*x) for x in inc] + [ln("Takings total", *ti, True), "Spending"] + [ln(*x) for x in out]
                + [ln("Spending total", *to, True), ln("Left over", round(ti[0] - to[0], 2), round(ti[1] - to[1], 2), True)]))
    else:                                       # cash flow, two years
        h.p("Statement of cash flows", "", True)
        h.p("for the years ended 31 August", "")
        sec, net = [], [0.0, 0.0]
        for head, names in (("Operating activities", ["Received from customers", "Paid to suppliers", "Paid to staff"]), ("Investing activities", ["Machinery bought", "Van sold"]),
                            ("Financing activities", ["Loan drawn", "Loan repaid"])):
            sec.append(head)
            t = [0.0, 0.0]
            for n in names:
                s = -1 if any(w in n for w in ("Paid", "bought", "repaid")) else 1
                x = [s * h.amt(400, 30000) for _ in range(2)]
                t = [round(a + b, 2) for a, b in zip(t, x)]
                sec.append((n, [P(y) for y in x], False))
            sec.append((f"Net cash, {head.lower()}", [P(y) for y in t], True))
            net = [round(a + b, 2) for a, b in zip(net, t)]
        h.w(_fs(h, "Cash flows", ["2025", "2024"], sec + [("Change in cash", [P(y) for y in net], True)]))
    h.mess(footer="For the directors only.")


def h_s4(h, v):
    r, co, who, d = h.rng, h.rng.choice(CO), h.rng.choice(PEOPLE), h.day()
    k = r.randrange(3, 11)
    info = [("Worker", who, "text", None, "Employee name"), ("Badge", f"{r.randrange(10000,99999)}", "id", None, "Employee ID"), ("Payment date", h.date(d), "date", d, "Pay date"),
            ("Grade", f"G{r.randrange(2,9)}", "id"), ("Pay group", r.choice(["Monthly", "Fortnightly"]), "text")]
    ern = [("Regular pay", h.amt(900, 4000)), ("Evening rate", h.amt(30, 250)), ("Standby", h.amt(20, 120))]
    tax = [("Federal levy", h.amt(90, 500)), ("State levy", h.amt(20, 150)), ("Social fund", h.amt(30, 200))]
    g, t = add(a for _n, a in ern), add(a for _n, a in tax)
    cols = lambda w: [(w, "text"), ("Current", "money"), ("To date", "money")]
    rows = lambda L: [[n, h.m(a), h.m(a * k)] for n, a in L]
    h.w(f'<div class="row"><h1>{h.s(co, True)}</h1><div>{h.s("Payment advice")}</div></div>')
    tot = [("Gross", h.m(g)[0], "money", g, "Gross pay")]
    if v == 0:                                  # a block of labels beside two tables stacked on each other
        h.w(f'<div class="row"><div class="box" style="flex:2">{h.kvs(info)}</div><div style="flex:3">' + h.table("Earnings", cols("Earnings"), rows(ern), "grid")
            + h.table("Taxes", cols("Taxes"), rows(tax), "grid") + "</div></div>")
        off = t
    else:                                       # taxes, before-tax and after-tax tables, each with its own total
        h.w(f'<div class="row">{h.kvs(info[:3])}{h.kvs(info[3:])}</div>')
        bt = [("Medical", h.amt(10, 100)), ("Dental", h.amt(4, 20))]
        at = [("Parking", h.amt(5, 40)), ("Charity", h.amt(1, 15))]
        F = lambda L, n: (f"{n} total", h.m(add(a for _n, a in L))[0], add(a for _n, a in L))
        two = lambda w: [(w, "text"), ("Amount", "money")]
        h.w(h.table("Earnings", cols("Earnings"), rows(ern), "bare"))
        h.w('<div class="row"><div style="flex:1">' + '</div><div style="flex:1">'.join(h.table(n, two(n), [[x, h.m(a)] for x, a in L], "grid", foot=F(L, n))
            for n, L in (("Taxes", tax), ("Before-tax", bt), ("After-tax", at))) + "</div></div>")
        off = add([t, F(bt, "")[2], F(at, "")[2]])
    h.w(h.kvs(tot + [("All deductions", h.m(off)[0], "money", off, "Total deductions"), ("Net to bank", h.m(g - off, True)[0], "money", round(g - off, 2), "Net pay")]))
    h.mess(footer="Tell payroll at once if your bank changes.")
    h.absent += [{"label": "Bonus", "printed": False}]


def h_s5(h, v):
    r = h.rng
    sup, cust = r.sample(CO, 2)
    no, d = f"{['B-','WB'][v]}{r.randrange(1000,99999)}", h.day()
    h.cur = ["GBP", "USD"][v]
    if v == 0:                                  # a tax rate and tax amount on every line, a tax summary under it
        rows, by = [], {}
        for it in r.sample(ITEMS, 7):
            q, p, rate = r.randrange(1, 15), h.amt(4, 150), r.choice([.05, .2])
            net = round(q * p, 2)
            by.setdefault(rate, []).append(net)
            rows.append([(str(q), q), it, h.m(p), (f"{rate*100:.0f}%", rate), h.m(net)])
        h.w(f'<div class="row"><div>{h.s("Bill from")}<br>{h.s(sup, True)}</div><div>{h.s("Bill for")}<br>{h.s(cust, True)}</div></div>'
            + h.kvs([("Bill no", no, "id", None, "Invoice number"), ("Issued", h.date(d), "date", d, "Invoice date")]))
        h.w(h.table("Lines", [("Qty", "int"), ("Goods", "text"), ("Unit price", "money"), ("Tax rate", "pct"), ("Net", "money")], rows, "zeb"))
        S = [(q, add(x), round(add(x) * q, 2)) for q, x in sorted(by.items())]
        h.w(h.table("Tax summary", [("Rate", "pct"), ("Taxable", "money"), ("Tax", "money")], [[(f"{q*100:.0f}%", q), h.m(a), h.m(b)] for q, a, b in S], "bare"))
        net, tx = add(s[1] for s in S), add(s[2] for s in S)
        h.w('<div style="margin-left:60%">' + h.kvs([("Net total", h.m(net, True)[0], "money", net, "Subtotal"), ("Tax total", h.m(tx, True)[0], "money", tx, "Tax amount"), ("Amount payable", h.m(net + tx, True)[0], "money", round(net + tx, 2), "Total due")]) + "</div>")
    else:                                       # a carrier's bill: four address boxes, weights, charges
        h.css = ".fb{width:100%}.fb td{border:1px solid #222;width:50%;height:38px}"
        wt = r.randrange(200, 9000)
        h.w(f'<h1>{h.s("Carriage Bill", True)}</h1><table class="fb"><tr><td>{h.s("From")}<br>{h.s(sup)}</td><td>{h.s("To")}<br>{h.s(cust)}</td></tr><tr><td>{h.s("Waybill")}<br>{h.s(no)}</td><td>{h.s("Collected")}<br>{h.s(h.date(d))}</td></tr></table>')
        h.reg("From", sup)
        h.reg("To", cust)
        h.reg("Waybill", no, "id", syn="Waybill number")
        h.reg("Collected", h.date(d), "date", d)
        rows = [[(str(q), q), it, (f"{w:,}", w), h.m(a)] for q, it, w, a in ((r.randrange(1, 20), it, r.randrange(50, 3000), h.amt(30, 500)) for it in r.sample(ITEMS, 4))]
        h.w(h.table("Freight", [("Pieces", "int"), ("Contents", "text"), ("Weight", "int"), ("Charge", "money")], rows, "grid"))
        s, fu = add(x[3][1] for x in rows), h.amt(10, 90)
        h.w(h.kvs([("Carriage", h.m(s)[0], "money", s, "Subtotal"), ("Fuel levy", h.m(fu)[0], "money", fu), ("Total to collect", h.m(s + fu, True)[0], "money", round(s + fu, 2), "Total due")]))
    h.mess(footer="Claims within seven days.", stray="cc-3")
    h.absent += [{"label": "Loyalty discount", "printed": False}]


def h_s6(h, v):
    r, co = h.rng, h.rng.choice(CO)
    h.w(f'<h1>{h.s(["Stock Valuation", "Job Time Record"][v], True)}</h1>{h.s(co)}')
    h.reg("Company", co)
    if v == 0:                                  # long, a heading line inside the table for each bay
        rows, tot = [], []
        for bay in ("Bay North", "Bay South", "Bay East", "Cellar"):
            rows.append(bay)
            for _ in range(22):
                q, p = r.randrange(1, 300), h.amt(1, 80)
                tot.append(round(q * p, 2))
                rows.append([f"{r.randrange(10**5, 10**6)}", r.choice(ITEMS), (f"{q}", q), h.m(p), h.m(round(q * p, 2))])
        h.w(h.table("Stock", [("Barcode", "id"), ("Product", "text"), ("Count", "int"), ("Cost each", "money"), ("Worth", "money")], rows, "bare", foot=("Stock total", h.m(add(tot))[0], add(tot))))
    else:
        rows = [[h.dt(dt.date(2025, 3, 3) + dt.timedelta(days=i // 4)), r.choice(PEOPLE), f"J-{r.randrange(100,999)}", r.choice(["Cutting", "Fitting", "Finishing", "Site visit to the customer"]), (f"{x:.2f}", x), h.m(x * 31.5)]
                for i, x in ((i, r.randrange(2, 30) / 4) for i in range(78))]
        h.w(h.table("Time", [("Worked on", "date"), ("Who", "text"), ("Job", "id"), ("Task", "text"), ("Hours", "num"), ("Billed", "money")], rows, "zeb"))
    h.mess(footer="Internal.", stray="SV-2")


def h_s7(h, v):
    r, co, who = h.rng, h.rng.choice(CO), h.rng.choice(PEOPLE)
    a, b, d, st = h.amt(900, 50000), h.amt(50, 900), h.day(), h.day((2026, 1, 1), 250)
    A, B, S = h.m(a, True)[0], h.m(b, True)[0], h.date(st)
    h.w(f'<div style="border-bottom:2px solid #333">{h.s(co, True)}</div><div class="row"><div>{h.s("For the attention of " + who)}</div><div>{h.s(h.date(d))}</div></div>')
    h.reg("Letter date", h.date(d), "date", d, "Date")
    body, labs = [(["Thank you for choosing us to rebuild the garden wall.", f"Our price for the work is {A}, and materials on site will be charged at a further {B}.", f"We hold a crew for you from {S}."], ("Work price", "Materials", "Crew from")),
                  (["Your policy comes up for renewal.", f"The premium for the next year is {A}. If you pay by instalments we add a charge of {B}.", f"Cover ends on {S} unless you reply."], ("Premium", "Instalment charge", "Cover ends"))][v]
    for x in body:
        h.w(f"<p>{h.s(x)}</p>")
    for l, t, k, val in ((labs[0], A, "money", a), (labs[1], B, "money", b), (labs[2], S, "date", st)):
        h.reg(l, t, k, val, prose=True)
    h.w(h.table("Options", [("Option", "text"), ("Cost", "money")], [[n, h.m(h.amt(20, 800))] for n in ("Basic", "Standard", "Full")], "bare"))
    h.w(f'<p>{h.s("Yours faithfully")}</p><p>{h.s(r.choice(PEOPLE))}</p>')
    h.absent += [{"label": "Second signatory", "printed": False}]


def h_other(h, v):
    r = h.rng
    if v == 0:
        h.w(f'<h1>{h.s("Examination Marks", True)}</h1>' + h.kvs([("School", r.choice(CO)), ("Term", "Spring", "text")]))
        subj = ["Maths", "Science", "History", "Art"]
        rows = []
        for p in PEOPLE:
            x = [r.randrange(30, 100) for _ in subj]
            rows.append([p] + [(str(y), y) for y in x] + [(f"{sum(x)/4:.1f}", sum(x) / 4)])
        h.w(h.table("Marks", [("Pupil", "text")] + [(s, "int") for s in subj] + [("Average", "num")], rows, "grid"))
    else:
        d = h.day()
        h.w(f'<h1>{h.s("Equipment Hire Sheet", True)}</h1><div class="row">' + h.kvs([("Hirer", r.choice(PEOPLE)), ("Sheet", f"HS{r.randrange(1000,9999)}", "id")]) + h.kvs([("Out", h.date(d), "date", d), ("Back", h.date(d + dt.timedelta(days=6)), "date", d + dt.timedelta(days=6))]) + "</div>")
        h.w(h.table("Kit", [("Kit", "text"), ("Serial", "id"), ("Days", "int"), ("Daily", "money"), ("Hire", "money")],
                    [[k, f"{r.randrange(100,999)}/{r.randrange(10,99)}", ("6", 6), h.m(p), h.m(p * 6)] for k, p in ((k, h.amt(5, 60)) for k in ("Mixer", "Breaker", "Ladder 6m", "Generator", "Lamp set"))], "dark"))


# -- reportlab ---------------------------------------------------------------
def M(d, v, sym=False):
    return (d.money(v, sym), round(v, 2))


def r_s1(d, v):                                  # words ranged right, the figure on a line; two shaded parts
    r = d.rng
    caps = r.sample(["Mooring income", "Boat hire", "Slipway fees", "Fuel sold", "Insurance paid", "Dredging cost", "Crew wages", "Grant aid"], 6)
    blank = r.randrange(6)
    who, idn = r.choice(PEOPLE), f"M{r.randrange(10**5,10**6)}"
    d.t(d.W - 50, 48, "Marina Operator Summary", 14, bold=True, align="r")
    d.t(50, 48, "Season", 8)
    yr = r.choice([2023, 2024, 2025])
    d.t(86, 48, str(yr), 11, bold=True)
    d.reg("Season", str(yr), "year", yr, "Year")
    for i, (l, t, k) in enumerate((("Operator", who, "text"), ("Licence", idn, "id"))):
        d.t(170, 80 + i * 20, l, 9, align="r")
        d.line(180, 83 + i * 20, 420, 83 + i * 20)
        d.t(184, 80 + i * 20, t, 10)
        d.reg(l, t, k)
    y = 130
    for part, rng in (("A  Receipts", range(3)), ("B  Costs", range(3, 6))):
        d.rect(50, y, d.W - 50, y + 16, fill=.8, stroke=False)
        d.t(56, y + 12, part, 10, bold=True)
        y += 36
        for i in rng:
            d.t(330, y, caps[i], 9, align="r")
            d.line(345, y + 3, 480, y + 3)
            if i == blank:
                d.absent.append({"label": caps[i], "printed": True})
            else:
                a = d.amt(100, 30000)
                d.t(476, y, d.money(a, False), 10, align="r")
                d.reg(caps[i], d.money(a, False), "money", a)
            d.t(490, y, f"({chr(97+i)})", 8)
            y += 24
        y += 10
    d.absent.append({"label": "Harbour master", "printed": False})


def r_s2(d, v):                                  # newest first, then a table of daily balances
    r, n = d.rng, 18
    bal = opening = d.amt(800, 5000)
    tx = []
    for i in range(n):
        a = d.amt(5, 500) * (1 if r.random() < .4 else -1)
        bal = round(bal + a, 2)
        tx.append((dt.date(2025, 4, 2) + dt.timedelta(days=i), f"{r.choice(TX)} {r.randrange(100,999)}", a, bal))
    d.t(d.W / 2, 46, "Copperfield Savings Union", 14, bold=True, align="c")
    d.kv(50, 150, 76, "Saver", r.choice(PEOPLE), "text", None, "Account holder")
    d.kv(50, 150, 90, "Book number", f"{r.randrange(10**7,10**8)}", "id", None, "Account number")
    d.kv(330, 540, 76, "Balance before", d.money(opening, True), "money", opening, "Opening balance", align="r")
    d.kv(330, 540, 90, "Balance now", d.money(bal, True), "money", bal, "Closing balance", align="r")
    y = d.table("Movements", 45, 124, [("Entry", 220, "text"), ("On", 90, "date"), ("Sum", 90, "money"), ("Balance", 100, "money")],
                [[t, (d.date(a), a), M(d, m), M(d, b)] for a, t, m, b in reversed(tx)], style="rules", lead=17, size=8.5)
    d.table("Lowest balances", 45, y + 24, [("Week", 60, "int"), ("Lowest", 100, "money")], [[(str(w + 1), w + 1), M(d, min(x[3] for x in tx[w * 7:w * 7 + 7]))] for w in range(2)], style="grid")
    d.absent.append({"label": "Interest rate", "printed": False})


def r_s3(d, v):                                  # a trial balance
    r, co = d.rng, d.rng.choice(CO)
    d.t(50, 46, co, 13, bold=True)
    d.t(50, 62, "Trial balance at 28 February 2025", 10)
    d.reg("Company name", co, "text", syn="Entity")
    names = ["Bank", "Debtors", "Equipment", "Purchases", "Wages", "Rent", "Creditors", "Loan", "Sales"]
    dr = [d.amt(500, 9000) for _ in range(6)]
    cr = [d.amt(500, 4000), d.amt(500, 4000)]
    cr.append(round(add(dr) - add(cr), 2))
    rows = [[f"{100+i*10}", n, M(d, dr[i]) if i < 6 else None, M(d, cr[i - 6]) if i >= 6 else None] for i, n in enumerate(names)]
    rows.append([None, "Totals", M(d, add(dr)), M(d, add(cr))])
    d.table("Trial balance", 50, 92, [("No", 60, "id"), ("Account", 200, "text"), ("Dr", 110, "money"), ("Cr", 110, "money")], rows, style="none", lead=18)


def r_s4(d, v):                                  # hours and rates, what the employer pays in a third table
    r, who, pd = d.rng, d.rng.choice(PEOPLE), d.day((2025, 1, 10))
    d.t(50, 46, d.rng.choice(CO), 13, bold=True)
    d.line(50, 54, d.W - 50, 54, 2)
    for i, (l, t, k, val, s) in enumerate((("Employee", who, "text", None, "Employee name"), ("Clock no", f"{r.randrange(1000,9999)}", "id", None, "Employee ID"), ("Week ending", d.date(pd), "date", pd, "Pay date"))):
        d.kv(330, 420, 76 + i * 14, l, t, k, val, s)
    hr = [("Day shift", r.randrange(60, 80) / 2, d.amt(12, 30)), ("Night shift", r.randrange(4, 20) / 2, d.amt(20, 40)), ("Holiday", 7.5, d.amt(12, 30))]
    y = d.table("Hours", 50, 136, [("Shift", 150, "text"), ("Hours", 70, "num"), ("Rate", 80, "money"), ("Pay", 100, "money")], [[n, (f"{x:.2f}", x), M(d, p), M(d, x * p)] for n, x, p in hr], style="grid")
    g = add(round(x * p, 2) for _n, x, p in hr)
    ded = [("Levy", d.amt(50, 200)), ("Sick club", d.amt(2, 20))]
    y = d.table("Taken off", 50, y + 14, [("Taken off", 150, "text"), ("This week", 100, "money")], [[n, M(d, a)] for n, a in ded], style="grid")
    y = d.table("Paid by us", 50, y + 14, [("Paid by us", 150, "text"), ("This week", 100, "money")], [["Pension", M(d, d.amt(10, 90))], ["Insurance", M(d, d.amt(10, 90))]], style="grid") + 12
    t = add(a for _n, a in ded)
    for i, (l, a, s) in enumerate((("Pay before", g, "Gross pay"), ("Less", t, "Total deductions"), ("Pay after", round(g - t, 2), "Net pay"))):
        d.kv(50, 300, y + i * 16, l, d.money(a, True), "money", a, s, align="r")
    d.absent.append({"label": "Expenses", "printed": False})


def r_s5(d, v):                                  # a part number under each description
    r = d.rng
    sup, cust = r.sample(CO, 2)
    day = d.day((2025, 1, 10))
    d.t(50, 46, "INVOICE", 18, bold=True)
    d.t(d.W - 50, 46, sup, 11, bold=True, align="r")
    d.t(d.W - 50, 60, f"{r.choice(STREET)}, {r.choice(TOWN)}", 8, align="r")
    d.reg("Supplier", sup, "text", syn="Vendor name")
    d.kv(50, 130, 84, "Invoice no", f"{r.randrange(10000,99999)}", "id", None, "Invoice number")
    d.kv(50, 130, 98, "Raised", d.date(day), "date", day, "Invoice date")
    d.kv(50, 130, 112, "Customer", cust)
    y, rows, sub = 146, [], 0.0
    cols = [("Description", 60, "l"), ("Qty", 340, "r"), ("Price", 430, "r"), ("Amount", 530, "r")]
    for h, x, a in cols:
        d.t(x, y, h, 9, bold=True, align=a)
    d.line(50, y + 4, 540, y + 4, 1)
    for it in r.sample(ITEMS, 6):
        y += 19
        q, p = r.randrange(1, 9), d.amt(5, 300)
        a = round(q * p, 2)
        sub = round(sub + a, 2)
        d.t(60, y, it, 9)
        for (h, x, al), tx in zip(cols[1:], (str(q), d.money(p, False), d.money(a, False))):
            d.t(x, y, tx, 9, align="r")
        y += 10
        d.t(60, y, f"Part {r.randrange(1000,9999)}", 7)
        rows.append([{"text": it, "value": it, "kind": "text"}, {"text": str(q), "value": q, "kind": "int"}, {"text": d.money(p, False), "value": p, "kind": "money"}, {"text": d.money(a, False), "value": a, "kind": "money"}])
    d.tables.append({"name": "Lines", "columns": [c[0] for c in cols], "kinds": ["text", "int", "money", "money"], "rows": rows})
    y += 26
    car = d.amt(5, 40)
    for l, a, s in (("Goods total", sub, "Subtotal"), ("Delivery", car, "Shipping"), ("Invoice total", round(sub + car, 2), "Total due")):
        d.kv(370, 530, y, l, d.money(a, True), "money", a, s, align="r", colon=False)
        y += 16
    d.absent.append({"label": "Order reference", "printed": False})


def r_s6(d, v):
    r, co = d.rng, d.rng.choice(CO)
    d.t(50, 46, "Customer account listing", 12, bold=True)
    d.t(50, 60, co, 9)
    d.reg("Company", co)
    rows, b = [], d.amt(100, 900)
    for i in range(92):
        a = d.amt(5, 900) * (1 if r.random() < .55 else -1)
        b = round(b + a, 2)
        day = dt.date(2025, 2, 1) + dt.timedelta(days=i)
        rows.append([(d.date(day), day), r.choice(["Invoice", "Receipt", "Credit", "Journal"]), f"{70000+i}", r.choice(CO), M(d, a) if a > 0 else None, M(d, -a) if a < 0 else None, M(d, b)])
    d.table("Listing", 36, 90, [("Date", 78, "date"), ("Type", 55, "text"), ("Doc", 50, "id"), ("Customer", 140, "text"), ("Billed", 70, "money"), ("Paid", 70, "money"), ("Owing", 75, "money")], rows, style="zebra", lead=18, size=8, continued=False)


def r_s7(d, v):
    r, co, who = d.rng, d.rng.choice(CO), d.rng.choice(PEOPLE)
    a, b, day, st = d.amt(2000, 60000), d.amt(100, 1500), d.day((2025, 1, 10)), d.day((2026, 1, 1), 200)
    A, B, S = d.money(a), d.money(b), d.date(st)
    d.t(50, 50, "MEMORANDUM", 14, bold=True)
    for i, (l, t, k, val, s) in enumerate((("From", co, "text", None, None), ("To", who, "text", None, "Recipient"), ("Date", d.date(day), "date", day, None))):
        d.kv(50, 110, 80 + i * 15, l, t, k, val, s)
    y = d.para(50, 150, f"The board met on the matter of the new workshop. It agreed to spend up to {A} on the building, and set aside {B} for legal costs. Work may not begin before {S}.", width=480)
    for l, t, k, val in (("Building spend", A, "money", a), ("Legal costs", B, "money", b), ("Not before", S, "date", st)):
        d.reg(l, t, k, val, prose=True)
    d.para(50, y + 10, "Please keep this note with the minutes. Any change must come back to the board.", width=480)
    d.absent.append({"label": "Seconder", "printed": False})


def r_other(d, v):
    r = d.rng
    d.t(50, 46, "Mileage Log", 14, bold=True)
    d.kv(50, 130, 70, "Driver", r.choice(PEOPLE))
    d.kv(50, 130, 84, "Vehicle", f"{r.choice('ABCDE')}{r.randrange(100,999)} XKT", "id")
    odo, rows = r.randrange(20000, 60000), []
    for i in range(13):
        m = r.randrange(6, 140)
        day = dt.date(2025, 5, 1) + dt.timedelta(days=2 * i)
        rows.append([(d.date(day), day), r.choice(["Depot to site", "Customer call", "Collect parts"]), (f"{odo:,}", odo), (f"{odo+m:,}", odo + m), (str(m), m), M(d, m * .45)])
        odo += m
    d.table("Trips", 45, 112, [("Day", 85, "date"), ("Trip", 130, "text"), ("Start", 70, "int"), ("Finish", 70, "int"), ("Miles", 50, "int"), ("Claim", 80, "money")], rows, style="grid", lead=17, size=8.5)


HTML = {"S1": h_s1, "S2": h_s2, "S3": h_s3, "S4": h_s4, "S5": h_s5, "S6": h_s6, "S7": h_s7, "other": h_other}
RL = {"S1": r_s1, "S2": r_s2, "S3": r_s3, "S4": r_s4, "S5": r_s5, "S6": r_s6, "S7": r_s7, "other": r_other}
