"""RUN T9: render the probe documents to LOOK at them - the source page and
both layouts (As Printed, Regular) as PNG.

    backend\\.venv\\Scripts\\python.exe tools\\t9_render.py OUT_DIR [--doc NAME] [--pages 1,5]

Per probe: OUT_DIR/<name>/src-<p>.png (pdftoppm of the PDF page),
<name>_as_printed.xlsx / _regular.xlsx (tools/as_printed_export.py, no model),
converted by LibreOffice (headless) to PDF and then to ap-<n>.png / rg-<n>.png.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"
SOFFICE = r"C:\Program Files\LibreOffice\program\soffice.exe"
PROBES = {"flowparse_bank_us": "bank_statement", "flowparse_neobank": "bank_statement",
          "carson_bank_6pg": "bank_statement", "irs6744_1099NEC_1099K_garcia": "1099",
          "irs_1098_joe_angela": "1099", "pitt_sample_w2": "w2",
          "bancofcal_xyz": "financial_statements", "mobile_vendor_list_8pg": "invoice",
          "unm_paystub": "payslip", "utah_paystub_2": "payslip", "mammoth_2pg": "bank_statement",
          "saltlake_paycheck": "payslip"}


def run(cmd):
    return subprocess.run(cmd, capture_output=True, timeout=300)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--doc", default="")
    ap.add_argument("--pages", default="1")
    ap.add_argument("--sheet-pages", type=int, default=2)
    ap.add_argument("--pdf-dir", default="", help="render every PDF in this folder instead of the probes")
    a = ap.parse_args()
    out = Path(a.out)
    if a.pdf_dir:
        todo = [(p.stem, p) for p in sorted(Path(a.pdf_dir).glob("*.pdf"))]
    else:
        todo = [(n, DOCS / f / f"{n}.pdf") for n, f in PROBES.items()]
    for name, pdf in todo:
        if a.doc and a.doc not in name:
            continue
        d = out / name
        d.mkdir(parents=True, exist_ok=True)
        for p in [int(x) for x in a.pages.split(",")]:
            run(["pdftoppm", "-png", "-r", "60", "-f", str(p), "-l", str(p), str(pdf),
                 str(d / f"src-{p}")])
        r = run([sys.executable, str(ROOT / "tools" / "as_printed_export.py"), str(d), str(pdf)])
        print(r.stdout.decode("utf-8", "replace").strip())
        for kind, tag in (("as_printed", "ap"), ("regular", "rg")):
            x = d / f"{name}_{kind}.xlsx"
            if not x.exists():
                print(name, kind, "NOT WRITTEN", r.stderr.decode("utf-8", "replace")[-400:])
                continue
            run([SOFFICE, "--headless", "--convert-to", "pdf", "--outdir", str(d), str(x)])
            xp = d / f"{name}_{kind}.pdf"
            if xp.exists():
                run(["pdftoppm", "-png", "-r", "60", "-f", "1", "-l", str(a.sheet_pages),
                     str(xp), str(d / tag)])
            else:
                print(name, kind, "LibreOffice produced no PDF")
    _ = shutil


if __name__ == "__main__":
    main()
