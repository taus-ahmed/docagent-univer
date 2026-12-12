"""RUN T21 P7 (run 73): look for a synthetic shape where run 68's listing rule
(`template_structure.LISTING_RECORD`) changes the import. Prints, per shape,
the typed texts with the rule on and off and the regions found."""
from __future__ import annotations

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT / "tools"):
    sys.path.insert(0, str(p))

import openpyxl  # noqa: E402
from openpyxl.styles import Font  # noqa: E402

import app.services.paths  # noqa: E402,F401
from app.services import template_structure as ts  # noqa: E402
from app.services.template_import import import_file  # noqa: E402
from template_sheets import sheets_of  # noqa: E402


def wb_of(rows, bold_rows=(), merges=()):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Stub"
    for r, vals in enumerate(rows, start=1):
        for c, v in enumerate(vals, start=1):
            if v is not None:
                ws.cell(row=r, column=c, value=v)
                if r in bold_rows:
                    ws.cell(row=r, column=c).font = Font(bold=True)
    for m in merges:
        ws.merge_cells(m)
    return wb


def typed(wb):
    buf = io.BytesIO()
    wb.save(buf)
    got = import_file("stub.xlsx", buf.getvalue())
    out, regs = set(), []
    for _n, g in sheets_of(got["grid"]):
        out |= {" ".join(str(c.get("value") or "").split()) for c in g["cells"].values()}
        regs += [(x.get("r1"), x.get("c1"), x.get("r2"), x.get("c2")) for x in g.get("regions") or []]
    out.discard("")
    return out, regs


SHAPES = {
    "adjacent": ([["Employee", "Pay Date"], ["Pat Doe", "2017-01-31"], [],
                  ["Leave Type", "Balance"], ["Annual Leave", 127.24], ["Sick Minor", 91.58]], (1, 4), ()),
    "far_right_next_head": ([["Employee", "Pay Date"], ["Pat Doe", "2017-01-31"], [],
                             ["Leave Type", None, None, "Balance"], ["Annual Leave", None, None, 127.24],
                             ["Sick Minor", None, None, 91.58], ["Document Type", "Bank Name", None, "Amount"]],
                            (1, 4, 7), ()),
    "head_merged_wide": ([["Leave Type", None, None, "Balance"], ["Annual Leave", None, None, 127.24],
                          ["Sick Minor", None, None, 91.58]], (1,), ("A1:C1", "D1:F1")),
    "two_figs": ([["Item", "Qty", "Amount"], ["Apples", 2, 3.5], ["Pears", 4, 1.25]], (1,), ()),
    "under_title": ([["Leave"], ["Leave Type", "Balance"], ["Annual Leave", 127.24], ["Sick Minor", 91.58],
                     [], ["Note", "x"]], (1, 2), ()),
    "three_rec_then_label": ([["Leave Type", "Balance"], ["Annual Leave", 127.24], ["Sick Minor", 91.58],
                              ["Total:", 218.82]], (1,), ()),
    "head_with_colon": ([["Leave Type:", "Balance:"], ["Annual Leave", 127.24], ["Sick Minor", 91.58]], (1,), ()),
    "beside_form": ([["Name", "Pat Doe", None, "Leave Type", "Balance"],
                     ["ID", "123", None, "Annual Leave", 127.24],
                     ["Dept", "Ops", None, "Sick Minor", 91.58]], (), ()),
    "beside_form_bold": ([["Name", "Pat Doe", None, "Leave Type", "Balance"],
                          ["ID", "123", None, "Annual Leave", 127.24],
                          ["Dept", "Ops", None, "Sick Minor", 91.58]], (1,), ()),
}


def main():
    for name, (rows, bold, merges) in SHAPES.items():
        res = {}
        for on in (True, False):
            ts.LISTING_RECORD = on
            res[on] = typed(wb_of(rows, bold, merges))
        ts.LISTING_RECORD = True
        diff = res[True][0] ^ res[False][0]
        print(f"{name}: differ={bool(diff) or res[True][1] != res[False][1]} on-only={sorted(res[True][0]-res[False][0])} "
              f"off-only={sorted(res[False][0]-res[True][0])} regions_on={res[True][1]} regions_off={res[False][1]}")


if __name__ == "__main__":
    main()
