"""RUN T20 Phase 6 (rules 3 and 4): nothing printed is left out silently.

At the end of every layout download (Organized, As Printed) and of Download
Excel WITHOUT a template, the words and amounts of the pages the job read
are compared with what the workbook holds - the same rule the fidelity
checker measures (`fidelity_invariants.completeness`, I1 and I19), so the
download and the checker can never disagree about what is missing.

  - a page whose text is mostly not in the file is named as NOT READ;
  - every printed amount that is in no cell is QUOTED, per page.

Both go on the Layout check (made when the workbook has none, also for a
one-document job) and are counted on the Legend's first line, which then never
says "Nothing needs review". No model call and no new reading: the page words
are the ones stored when the job ran (the ticked pages only, OCR'd there).
Never raises and never changes a value. The template download is not touched.
"""
from __future__ import annotations

import app.services.paths  # noqa: F401  (engine on sys.path)

#: printed tokens per Layout check line (a line stays readable; each token
#: is quoted whole, so the file names every one of them)
PER_LINE = 40
TITLE = "Printed on the page, not in this file"


def pages_of(doc) -> list:
    """The page words stored for a DocumentResult (selected pages, OCR'd at
    job time), or [] when none are stored (an older record)."""
    try:
        from app.services import perception_store as PS
        perc = PS.stored(doc)
        return list((perc or {}).get("pages") or [])
    except Exception:
        return []


def findings(docs, wb) -> list:
    """docs: [(name, pages)]. [(name, unread [(page, detail)], missing
    [(page, token)])], every document measured BEFORE anything is written
    (one document's note must not name another's page)."""
    import fidelity_invariants as FI
    out = []
    for name, pages in docs:
        if not pages:
            continue
        try:
            c = FI.completeness(pages, wb)
        except Exception as e:                   # a note, never the download
            print(f"[COMPLETENESS] {type(e).__name__}: not measured", flush=True)
            continue
        if c["unread"] or c["missing"]:
            out.append((name, c["unread"], c["missing"]))
    return out


def lines(found) -> list:
    """(document, what, detail) rows for the Layout check, plain words."""
    rows = []
    for name, unread, missing in found:
        for pg, _detail in unread:
            rows.append((name, f"page {pg} not read",
                         f"Page {pg} could not be read into this file: most of its printed "
                         f"text is in no cell. Check the page against the original."))
        by_page = {}
        for pg, tok in missing:
            by_page.setdefault(pg, []).append(tok)
        for pg, toks in by_page.items():
            n = len(toks)
            head = (f"{n} value{'' if n == 1 else 's'} printed on page {pg} "
                    f"{'is' if n == 1 else 'are'} not in this file: ")
            for i in range(0, n, PER_LINE):
                part = "; ".join(toks[i:i + PER_LINE])
                rows.append((name, f"not in this file (page {pg})",
                             (head if i == 0 else "(continued) ") + part))
    return rows


def note(wb, docs) -> dict:
    """Measure and write. Returns {"pages": unread pages, "values": printed
    values not in the file}; also kept on `wb._completeness` for the Legend."""
    told = {"pages": 0, "values": 0}
    try:
        found = findings(docs, wb)
        rows = lines(found)
        told = {"pages": sum(len(u) for _n, u, _m in found),
                "values": sum(len(m) for _n, _u, m in found)}
        if rows:
            _write(wb, rows)
    except Exception as e:                        # a note, never the download
        print(f"[COMPLETENESS] {type(e).__name__}: no note written", flush=True)
    wb._completeness = told
    return told


def _write(wb, rows):
    from openpyxl.styles import Font
    if "Layout check" in wb.sheetnames:
        ws = wb["Layout check"]
        r = ws.max_row + 2
    else:
        ws = wb.create_sheet("Layout check")
        r = 1
    ws.cell(row=r, column=1, value=TITLE).font = Font(bold=True)
    r += 1
    for k, h in enumerate(("Document", "What", "Detail"), 1):
        ws.cell(row=r, column=k, value=h).font = Font(bold=True)
    from openpyxl.styles import Alignment
    from openpyxl.utils import get_column_letter
    from app.services import excel_fit
    first = r + 1
    for name, what, detail in rows:
        r += 1
        ws.cell(row=r, column=1, value=str(name))
        ws.cell(row=r, column=2, value=what)
        c = ws.cell(row=r, column=3, value=detail)
        c.data_type = "s"
        for k in (1, 3):                          # long names and details wrap
            ws.cell(row=r, column=k).alignment = Alignment(vertical="top", wrap_text=True)
    # each column at least as wide as what was written here (never narrower
    # than it was: the sheet may already hold other tables)
    for k, cap in ((1, 45.0), (2, 30.0), (3, 100.0)):
        need = max([excel_fit.text_need(str(ws.cell(row=x, column=k).value), 11, x == first - 1)
                    for x in range(first - 1, r + 1) if ws.cell(row=x, column=k).value is not None]
                   + [8.0])
        col = ws.column_dimensions[get_column_letter(k)]
        col.width = round(max(float(col.width or 0), min(cap, need)), 2)
    excel_fit.width_every_column(ws)
    excel_fit.fit_heights(ws)


def legend_words(wb) -> str:
    """The Legend's words for what `note` found, or "" (nothing missing)."""
    t = getattr(wb, "_completeness", None) or {}
    parts = []
    if t.get("pages"):
        n = t["pages"]
        parts.append(f"{n} page{'' if n == 1 else 's'} could not be read")
    if t.get("values"):
        n = t["values"]
        parts.append(f"{n} printed value{'' if n == 1 else 's'} not in this file")
    return (" · ".join(parts) + " (see Layout check)") if parts else ""
