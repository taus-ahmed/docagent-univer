"""RUN T17: six real public forms added to blind set v2, with answers read off
the page by hand. Run after generate.py, with either Python:

    backend\\.venv\\Scripts\\python.exe tools\\blindset\\v2\\real_forms.py

The PDFs are the owner's probe files (DOCAGENT_TESTDOCS), so earlier runs have
met them: a check on real print, not unseen documents. dev = 0, 2, 4."""
import json
import os
import shutil
import sys
from pathlib import Path

import pdfplumber

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import templates as TP  # noqa: E402

OUT = HERE.parents[2] / "local_docs" / "blindset_v2"


def money(t):
    return float(t.replace("$", "").replace(",", "").replace("£", "").replace("−", "-"))


def F(label, text, kind="money", value=None):
    return {"label": label, "text": text, "kind": kind, "syn": None, "prose": False, "page": 1,
            "value": value if value is not None else money(text) if kind == "money" else text}


def T(name, columns, kinds, rows):
    def cell(t, k):
        return {"text": t, "kind": k, "value": money(t) if k in ("money", "num") else int(t) if k == "int"
                else "-".join((t[6:], t[:2], t[3:5])) if k == "date" else t}
    return {"name": name, "columns": columns, "kinds": kinds, "rows": [[cell(t, k) for t, k in zip(r, kinds)] for r in rows]}


MONTHS = [("5a January", "1,000.00"), ("5b February", "750.00"), ("5c March", "900.00"), ("5d April", "775.00"), ("5e May", "700.00"), ("5f June", "350.00"),
          ("5g July", "500.00"), ("5h August", "450.00"), ("5i September", "750.00"), ("5j October", "700.00"), ("5k November", "900.00"), ("5l December", "750.00")]
DOCS = [
    ("irs6744_w2_mcguire", "USD", [
        F("1 Wages, tips, other compensation", "$28,000"), F("2 Federal income tax withheld", "$2,800"), F("3 Social security wages", "$28,000"),
        F("4 Social security tax withheld", "$1,736"), F("5 Medicare wages and tips", "$28,000"), F("6 Medicare tax withheld", "$406"),
        F("b Employer identification number (EIN)", "25-7XXXXXX", "id"), F("16 State wages, tips, etc.", "$28,000")], [],
     ["7 Social security tips", "10 Dependent care benefits", "17 State income tax"]),
    ("irs6744_1099NEC_1099K_garcia", "USD", [
        F("1 Nonemployee compensation", "1,000"), F("1a Gross amount of payment card/third party network transactions", "8,525.00"),
        F("3 Number of payment transactions", "325", "int", 325), F("PAYER'S TIN", "63-400XXXX", "id")] + [F(a, b) for a, b in MONTHS], [],
     ["3 Excess golden parachute payments", "8 State income tax withheld"]),
    ("irs6744_1099R_ssa1099", "USD", [
        F("1 Gross distribution", "21,000"), F("2a Taxable amount", "21,000"), F("4 Federal income tax withheld", "2,100"), F("PAYER'S TIN", "40-100XXXX", "id"),
        F("RECIPIENT'S TIN", "127-00-XXXX", "id"), F("RECIPIENT'S name", "Chris McGuire", "text"), F("PAYER'S name", "Livewell Inc.", "text")], [],
     ["5 Employee contrib./desig. Roth contrib. or insurance premiums", "14 State tax withheld"]),
    ("flowparse_invoice_tax", "GBP", [
        F("Invoice", "HD-2026-0142", "id"), F("Issued", "14 Oct 2026", "date", "2026-10-14"), F("Due", "13 Nov 2026", "date", "2026-11-13"),
        F("Subtotal", "£3,280.00"), F("VAT 20%", "£656.00"), F("Total due", "£3,936.00"), F("VAT No.", "GB374221983", "id")],
     [T("Lines", ["Description", "Qty", "Unit price", "Amount"], ["text", "num", "money", "money"], [
         ("Brand identity refresh — logo, palette, typography", "1", "1,840.00", "1,840.00"), ("Website landing page design (desktop + mobile)", "2", "320.00", "640.00"),
         ("Print collateral — A5 flyer, three variants", "3", "95.00", "285.00"), ("Stock photography licences", "5", "58.00", "290.00"),
         ("Project management (hours)", "2.5", "90.00", "225.00")])], ["Purchase order"]),
    ("flowparse_card_us", "USD", [
        F("Previous balance", "$1,284.37"), F("Purchases", "$2,146.88"), F("New balance", "$2,146.88"), F("Minimum payment due", "$64.00"), F("Credit limit", "$12,000.00"),
        F("Available credit", "$9,853.12"), F("Payment due", "11/08/2026", "date", "2026-11-08"), F("Interest charged", "$0.00")],
     [T("Transactions", ["Date", "Description", "Category", "Amount"], ["date", "text", "text", "money"], [
         ("09/16/2026", "PAYMENT RECEIVED — THANK YOU", "Payment", "−$1,284.37"), ("09/17/2026", "COPPER KETTLE BISTRO", "Dining", "$62.40"),
         ("09/19/2026", "GREENFIELD MARKET #112", "Groceries", "$118.75"), ("09/21/2026", "SKYLARK AIR TICKETS", "Travel", "$412.00"), ("09/23/2026", "FUEL STOP 58", "Fuel", "$54.12"),
         ("09/25/2026", "STREAMHUB MONTHLY", "Subscriptions", "$29.99"), ("09/28/2026", "OFFICE SUPPLY DEPOT", "Office", "$186.30"),
         ("10/01/2026", "GREENFIELD MARKET #112", "Groceries", "$97.46"), ("10/03/2026", "HARBORVIEW HOTEL", "Lodging", "$240.00"), ("10/06/2026", "COPPER KETTLE BISTRO", "Dining", "$76.80"),
         ("10/09/2026", "VOLTEDGE ELECTRONICS", "Electronics", "$523.40"), ("10/11/2026", "FUEL STOP 61", "Fuel", "$88.66"), ("10/13/2026", "SHIELDSTONE INSURANCE", "Insurance", "$257.00")])],
     ["Cash advances"]),
    ("flowparse_po", "GBP", [
        F("Purchase order", "PO-2026-1147", "id"), F("Ordered", "2026-10-05", "date", "2026-10-05"), F("Delivery by", "2026-10-19", "date", "2026-10-19"),
        F("Supplier", "Ormond Storage Systems Ltd", "text"), F("Terms", "30 days from invoice", "text"), F("Subtotal", "£4,356.80"), F("VAT 20%", "£871.36"),
        F("Order total", "£5,228.16")],
     [T("Order lines", ["Description", "Quantity", "Unit price", "Amount"], ["text", "int", "money", "money"], [
         ("Pallet racking upright 3000mm", "12", "86.50", "1,038.00"), ("Pallet racking beam 2700mm (pair)", "36", "42.00", "1,512.00"),
         ("Wire mesh decking panel", "48", "18.75", "900.00"), ("Column guard, galvanised", "12", "24.90", "298.80"), ("Installation labour (hours)", "16", "38.00", "608.00")])],
     ["Discount"]),
]


SEEN = {"irs6744_w2_mcguire": ["Statutory employee Retirement plan Third-party sick pay"],
        "irs6744_1099R_ssa1099": ["3 Capital gain (included in box 2a)", "4 Federal income tax withheld", "7d Earnings on excess contribs.", "contrib.",
                                  "$15,000.00", "$17,500"],
        "flowparse_card_us": ["Travel"], "flowparse_invoice_tax": ["TOTAL DUE", "Account 83319204"]}


def main():
    man = [m for m in json.loads((OUT / "manifest.json").read_text(encoding="utf-8")) if not m["id"].startswith("VR")]
    at = {p.stem: p for p in Path(os.environ["DOCAGENT_TESTDOCS"]).rglob("*.pdf")}
    for n, (stem, cur, fields, tables, absent) in enumerate(DOCS):
        doc = f"VR{n}"
        shutil.copy(at[stem], OUT / f"{doc}.pdf")
        with pdfplumber.open(OUT / f"{doc}.pdf") as pdf:
            strings = [{"page": k, "text": t, "bold": False, "size": 9, "box": [0, 0, 0, 0]} for k, pg in enumerate(pdf.pages, 1)
                       for t in [ln for ln in (pg.extract_text() or "").splitlines()] + [w["text"] for w in pg.extract_words()]]
            pages = len(pdf.pages)
        # what the page shows where the text layer is drawn sideways, letter by
        # letter or one text over another (read by eye)
        strings += [{"page": 1, "text": s, "bold": False, "size": 9, "box": [0, 0, 0, 0]} for s in SEEN.get(stem, ())]
        split = "dev" if n % 2 == 0 else "sealed"
        t = {"id": doc, "shape": "real", "pages": pages, "currency": cur, "date_format": "%m/%d/%Y", "fields": fields, "tables": tables,
             "absent": [{"label": a, "printed": False} for a in absent], "strings": strings, "renderer": "real", "figures": [], "split": split, "variant": "native"}
        t["template"] = TP.build(t, "kv_table")
        (OUT / f"{doc}.json").write_text(json.dumps(t, indent=1, ensure_ascii=False), encoding="utf-8")
        man.append({"id": doc, "shape": "real", "v": n, "split": split, "variant": "native", "pages": pages, "template": "kv_table", "renderer": "real"})
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    print(len(man), "documents")


if __name__ == "__main__":
    main()
