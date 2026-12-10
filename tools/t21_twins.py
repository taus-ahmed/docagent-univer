r"""RUN T21: what differs between the two downloads of one document (I17), in a
BEFORE and an AFTER build: the words only one download shows, and which of
them are new in AFTER. With --pdf, also the page_fidelity pair_relation issues
of the As Printed sheet built by the code as it is now.

    python tools\t21_twins.py DOC_PREFIX BEFORE_ORG BEFORE_AP AFTER_DIR [--pdf file.pdf]
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("doc")
ap.add_argument("before_org")
ap.add_argument("before_ap")
ap.add_argument("after")
ap.add_argument("--pdf", default="")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import openpyxl  # noqa: E402
import fidelity_invariants as FI  # noqa: E402


def bag(folder, kind):
    p = next(Path(folder).glob(f"{a.doc}*.{kind}.xlsx"))
    wb, out = openpyxl.load_workbook(p), Counter()
    for ws in FI.doc_sheets(wb):
        for c in FI.used_cells(ws):
            v = c.value if isinstance(c.value, str) else FI.display(c.value, c.number_format)
            out.update(str(v).split())
    return out


def sides(org_dir, ap_dir):
    o, p = bag(org_dir, "regular"), bag(ap_dir, "as_printed")
    return o - p, p - o


b_org, b_ap = sides(a.before_org, a.before_ap)
n_org, n_ap = sides(a.after, a.after)
for name, old, new in (("only in Organized", b_org, n_org), ("only in As Printed", b_ap, n_ap)):
    print(f"{name}: {sum(old.values())} -> {sum(new.values())} words; new: {list((new - old).items())[:30]}")

if a.pdf:
    import as_printed as AP
    import page_fidelity as PF
    import perception as P
    from app.services.excel_as_printed import write_as_printed
    perc = P.read_document(Path(a.pdf))
    ld = AP.build(perc, "x")
    wb = openpyxl.Workbook()
    write_as_printed(wb.active, ld)
    r = PF.check(perc, ld, wb.active)
    print("pair_relation:", (r.get("examples") or {}).get("pair_relation"))
    print({k: v for k, v in r.items() if isinstance(v, int)})
