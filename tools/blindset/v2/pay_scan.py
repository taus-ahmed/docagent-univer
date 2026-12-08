"""RUN T18: two scans added to the v2 DEV set (after it was made; `pay_scan` only
adds, nothing made before is touched):

  VP0  a pay slip of five small tables side by side (before-tax and after-tax
       deductions, each with its total), small print, badly scanned, a WRONG
       hidden text layer under the picture
  VP1  a bank statement that prints a routing number, an IBAN and a card number

    local_docs\\t16\\venv-tools\\Scripts\\python.exe tools\\blindset\\v2\\pay_scan.py

Every name and number is invented (the check digits are right)."""
import json
import sys

import pdfplumber

import generate as G
from generate import OUT, H, TP, scan


def routing(body):
    n = [int(x) for x in body]
    return body + str(-(3 * (n[0] + n[3] + n[6]) + 7 * (n[1] + n[4] + n[7]) + n[2] + n[5]) % 10)


def iban(country, bban):
    n = int("".join(str(int(c, 36)) for c in bban + country + "00"))
    return f"{country}{98 - n % 97:02d}{bban}"


def luhn(body):
    t = sum((x - 9 if x > 9 else x) for i, c in enumerate(reversed(body)) for x in [int(c) * (2 - i % 2)])
    return body + str(-t % 10)


def payslip(h):
    h.css = "body{font-size:6.4pt} td,th{padding:0.5px 3px} .row>div{flex:1} .t{margin:2px 0} .bare th{border-bottom:.6px solid #000}"
    m = lambda v: h.m(v)
    cols = [("Description", "text"), ("Current", "money"), ("YTD", "money")]
    h.w(f'<h1>{h.s("Quillmoor Institute", True)}</h1>' + '<div class="row">'
        + h.kvs([("Employee name", "Tamsin Oakhurst"), ("Employee number", "40718226", "id"), ("Department", "Library Services")])
        + h.kvs([("Pay period begins", "04/16/2025", "date", "2025-04-16"), ("Pay period ends", "04/30/2025", "date", "2025-04-30"),
                 ("Check date", "04/30/2025", "date", "2025-04-30")])
        + h.kvs([("Check number", "0000000482913", "id"), ("Marital status", "Single"), ("Allowances", "3", "int", 3)]) + "</div>")
    T = {"EARNINGS": [("Regular Pay", 1418.50), ("Overtime", 96.40), ("Shift Premium", 22.75)],
         "TAXES": [("Fed Withholding", 118.23), ("Fed MED/EE", 22.29), ("State Withholding", 61.48)],
         "BEFORE-TAX DEDUCTIONS": [("Health Insurance", 128.00), ("Dental Insurance", 7.50), ("457 Plan", 100.00), ("Retirement", 113.48), ("Vision Plan", 4.15)],
         "AFTER-TAX DEDUCTIONS": [("After Tax Health", 86.00), ("After Tax Dental", 3.00), ("Optional Life", 4.82), ("Optional AD&D", 0.96), ("Long Term Disability", 5.66), ("Parking", 18.00)],
         "EMPLOYER PAID BENEFITS": [("Health", 412.36), ("Dental", 11.75), ("Retirement", 170.21)]}
    tot = {}
    for part in (["EARNINGS", "TAXES"], ["BEFORE-TAX DEDUCTIONS", "AFTER-TAX DEDUCTIONS", "EMPLOYER PAID BENEFITS"]):
        o = []
        for n in part:
            tot[n] = round(sum(a for _x, a in T[n]), 2)
            tab = h.table(n, cols, [[x, m(a), m(a * 2)] for x, a in T[n]], "bare")
            end = "" if n.startswith("EMPLOYER") else (
                f'<div class="row"><b>{h.s("TOTAL:", True)}</b><span>{h.s(m(tot[n])[0])}</span><span>{h.s(m(tot[n] * 2)[0])}</span></div>')
            o.append(f"<div><b>{h.s(n, True)}</b>{tab}{end}</div>")
        h.w('<div class="row">' + "".join(o) + "</div>")
    gross, ded = tot["EARNINGS"], round(tot["BEFORE-TAX DEDUCTIONS"] + tot["AFTER-TAX DEDUCTIONS"], 2)
    net = round(gross - ded - tot["TAXES"], 2)
    h.w(h.table("SUMMARY", [("", "text"), ("TOTAL GROSS", "money"), ("TOTAL TAXES", "money"), ("TOTAL DEDUCTIONS", "money"), ("NET PAY", "money")],
                [["Current", m(gross), m(tot["TAXES"]), m(ded), m(net)], ["YTD", m(gross * 2), m(tot["TAXES"] * 2), m(ded * 2), m(net * 2)]], "bare"))
    for t in ("Pay information: the pay period, the check date and number, and the department of the employee named above.",
              "Taxes: federal and state taxes withheld in this pay period and for the year, and the portion paid for Medicare.",
              "Before-tax deductions: amounts taken out of pay before taxes, such as payments for medical and dental plans.",
              "After-tax deductions: amounts taken out of pay after taxes, such as parking and the cost of optional life cover.",
              "Employer-paid benefits: the value of contributions made for certain benefits. This does not affect your pay."):
        h.p(t, "font-size:7.5pt;margin:2px 12px")
    h.absent += [{"label": "Commission", "printed": False}]


def statement(h):
    r = h.rng
    h.w(f'<h1>{h.s("Fernbrook Community Bank", True)}</h1>' + '<div class="row">' + h.kvs([
        ("Account holder", "Larkspur Tool Hire"), ("Account number", "5520917734", "id"), ("Routing number", routing("07192488"), "id")])
        + h.kvs([("IBAN", iban("AE", "0330000012345678901"), "id"), ("Card number", luhn("453201887764120"), "id"),
                 ("Statement date", "05/31/2025", "date", "2025-05-31")]) + "</div>")
    bal, rows = 4820.16, []
    h.w(h.kvs([("Opening balance", h.m(bal, True)[0], "money", bal)]))
    for k in range(14):
        a = round(r.uniform(18, 900), 2)
        out = r.random() < .6
        bal = round(bal + (-a if out else a), 2)
        rows.append([h.dt(G.shapes_html.dt.date(2025, 5, 2 + 2 * k)) if hasattr(G.shapes_html, "dt") else (f"05/{2 + 2 * k:02d}/2025", f"2025-05-{2 + 2 * k:02d}"),
                     f"{r.choice(['Transfer', 'Card', 'Direct debit', 'Invoice'])} {r.randrange(1000, 9999)}",
                     h.m(a) if out else None, None if out else h.m(a), h.m(bal)])
    h.w(h.table("Transactions", [("Date", "date"), ("Description", "text"), ("Withdrawals", "money"), ("Deposits", "money"), ("Balance", "money")], rows, "bare"))
    h.w(h.kvs([("Closing balance", h.m(bal, True)[0], "money", bal)]))


def main():
    man = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    for k, (draw, kind, deg) in enumerate([(payslip, "kv_table", ("badlayer", 120, 0.3, 40, "twice noise wrong")),
                                           (statement, "kv_table", ("phone", 100, -1.4, 40, "persp shadow twice noise"))]):
        i, src = f"VP{k}", OUT / f"VP{k}.native.pdf"
        h = H(OUT / f"{i}.pdf", i, "S4" if not k else "S2", 48100 + k)
        draw(h)
        t = h.done()
        with pdfplumber.open(OUT / f"{i}.pdf") as pdf:
            t["figures"] = [{"page": n, "box": [w["x0"], w["top"], w["x1"], w["bottom"]]} for n, pg in enumerate(pdf.pages, 1)
                            for w in pg.extract_words() if any(c.isdigit() for c in w["text"]) and "." in w["text"]]
        t["template"] = TP.build(t, kind)
        (OUT / f"{i}.pdf").replace(src)
        scan(src, OUT / f"{i}.pdf", deg, 900 + k, t)
        t.update(split="dev", variant=f"scan {deg[0]}", shape="S8")
        (OUT / f"{i}.json").write_text(json.dumps(t, indent=1, ensure_ascii=False), encoding="utf-8")
        man = [m for m in man if m["id"] != i] + [{"id": i, "shape": "S8", "v": 6 + 2 * k, "split": "dev", "variant": t["variant"],
                                                   "pages": t["pages"], "template": kind, "renderer": t["renderer"]}]
        print(i, t["pages"], "page(s)")
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
