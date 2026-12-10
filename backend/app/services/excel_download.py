"""RUN T19 phase 2: Download Excel, built at download time from the stored
results, for one document or many.

`build_results_workbook` is what `GET /api/jobs/{id}/export` (layout
`template`) streams. One document, or a REGISTER template, is written exactly
as before this run. Two or more documents are each written alone by the
ordinary writer (`excel_template` / `excel_slot` / `excel_legacy`) and then put
together by `excel_blocks`: one sheet of blocks (`sheets=combined`, the
default) or one sheet per document (`sheets=per_document`). Download Excel no
longer groups documents by inferred shape.

REGISTER. A template that is ONE table of rows and nothing else
(`template_shape.one_table`, RUN T17) is a register: by its own definition its
documents are the rows of its one table, written as one continuous table with
the source document beside each row. The toggle does not split it.
`is_register(grid)` is the one place that says so; `GET /api/jobs/{id}`
answers `register_template` from it.
"""
from __future__ import annotations

import app.services.paths  # noqa: F401  (engine on sys.path)


def is_register(grid) -> bool:
    """The template is a register: one table and nothing else to fill, on
    one sheet. Its documents are rows, never blocks."""
    try:
        from template_sheets import is_multi
        from template_shape import one_table
        return isinstance(grid, dict) and "cells" in grid and not is_multi(grid) and one_table(grid)
    except Exception:
        return False


def document_names(doc_results, demo=False) -> list:
    """What each document is called in a download: its file name, or
    "document i" for a demo (the stored name is a temp name)."""
    return [f"document {i}" if demo else
            (str(getattr(d, "original_filename", "") or getattr(d, "filename", "") or "") or f"document {i}")
            for i, d in enumerate(doc_results, 1)]


def _render(wb, ws, docs, sheet_data, template_regions, openpyxl_mod, provenance, audit, show_filename):
    """Today's writer, for `docs` into `ws` (more tabs for a several-sheet
    template). Returns the format notes for the Legend."""
    from app.services.excel_legacy import _write_flat_table
    from app.services.excel_slot import _write_inferred_sheets
    if sheet_data:
        from app.services.excel_template import write_template_workbook
        return write_template_workbook(wb, ws, docs, sheet_data, openpyxl_mod, template_regions,
                                       provenance=provenance, audit=audit, show_filename=show_filename)
    if _write_inferred_sheets(wb, ws, docs, openpyxl_mod, provenance=provenance, audit=audit,
                              show_filename=show_filename):
        return []
    # Nothing to build a sheet from (e.g. an image with no text layer).
    _write_flat_table(ws, docs, openpyxl_mod, show_filename=show_filename, audit=audit)
    return []


def build_results_workbook(doc_results, sheet_data, template_regions, openpyxl_mod, *,
                           provenance=True, audit=False, show_filename=True, demo=False,
                           sheets="combined"):
    """The Download Excel workbook: results sheet(s), Layout check (several
    documents), Categories, Anomalies, Charts, Legend, format notes."""
    from app.services import excel_blocks as EB
    from app.services.excel_cells import _add_review_legend
    from app.services.excel_template import add_format_notes
    wb = openpyxl_mod.Workbook()
    ws = wb.active
    ws.title = "Results"
    docs = list(doc_results)
    if len(docs) < 2 or (sheet_data and is_register(sheet_data)):
        notes = _render(wb, ws, docs, sheet_data, template_regions, openpyxl_mod,
                        provenance, audit, show_filename)
        _completeness_without_template(wb, docs, sheet_data, document_names(docs, demo))
        _add_review_legend(wb, docs, demo=demo)
        add_format_notes(wb, notes)
        return _widths_without_template(wb, sheet_data)

    names = document_names(docs, demo)
    tabs, titles, notes = [], [], []        # per document: its sheets, their titles at render time
    for i, d in enumerate(docs):
        before = set(wb.worksheets)
        target = ws if i == 0 else wb.create_sheet()
        notes.append(_render(wb, target, [d], sheet_data, template_regions, openpyxl_mod,
                             provenance, audit, show_filename))
        made = [s for s in wb.worksheets if s is target or s not in before]
        tabs.append(made)
        titles.append([s.title for s in made])
    n_tabs = max(len(t) for t in tabs)
    print(f"[EXPORT] {len(docs)} documents, {'one sheet of blocks' if sheets == 'combined' else 'one sheet each'}"
          f"{'' if n_tabs == 1 else f' ({n_tabs} template sheets)'}", flush=True)

    placements, check_notes, remap = [], [], {}     # remap: (doc, tab title) -> (new title, offset)
    if sheets == "per_document":
        for i, made in enumerate(tabs):
            base = [names[i]] if n_tabs == 1 else [f"{names[i].rsplit('.', 1)[0]} · {s.title}" for s in made]
            for s, b, old in zip(made, base, titles[i]):
                s.title = EB.sheet_name(wb, b, used=[x.title for t in tabs for x in t if x is not s], own=s.title)
                placements.append({"name": names[i], "sheet": s.title, "first": 1, "last": max(1, s.max_row or 1)})
                remap[(i, old)] = (s.title, 0)
    else:
        plans, groups = [], []
        for k in range(n_tabs):
            idx = [i for i in range(len(docs)) if k < len(tabs[i])]
            title = EB.COMBINED_TITLE if n_tabs == 1 else tabs[idx[0]][k].title
            groups.append((idx, title))
            plans.append(EB.plan([tabs[i][k] for i in idx], title))
        for k, (idx, title) in enumerate(groups):
            for j, i in enumerate(idx):
                remap[(i, titles[i][k])] = (plans[k][j]["sheet"], plans[k][j]["first"] - 1)
        for k, (idx, title) in enumerate(groups):
            shifts = [{t: remap[(i, t)][1] for t in titles[i]} for i in idx]
            renames = [{t: remap[(i, t)][0] for t in titles[i]} for i in idx]
            placed, told = EB.stack(wb, [tabs[i][k] for i in idx], [names[i] for i in idx],
                                    title=title, index=k, placed=plans[k], shifts=shifts, renames=renames)
            placements += placed
            check_notes += told
    placements.sort(key=lambda p: (wb.sheetnames.index(p["sheet"]), p["first"]))
    check = wb.create_sheet("Layout check")
    EB.where_table(check, placements, check_notes)
    _completeness_without_template(wb, docs, sheet_data, names)
    _add_review_legend(wb, docs, demo=demo)
    flat = []
    for i, told in enumerate(notes):
        for n in told:
            for old in titles[i]:
                new, off = remap.get((i, old), (old, 0))
                n = EB.remap_note(n, old, new, off)
            flat.append(n)
    add_format_notes(wb, flat)
    return _widths_without_template(wb, sheet_data)


def _completeness_without_template(wb, docs, sheet_data, names):
    """RUN T20 Phase 6 (named change 2): Download Excel WITHOUT a template
    names the pages it could not read and quotes every printed value it does
    not hold, on a Layout check (made for a one-document job too). The
    template download gets no sheet."""
    if sheet_data:
        return
    from app.services import excel_completeness as XC
    XC.note(wb, [(n, XC.pages_of(d)) for n, d in zip(names, docs)], kind="results")


def _widths_without_template(wb, sheet_data):
    """RUN T20 Phase 3 (named change 1): Download Excel WITHOUT a template -
    every used column of every sheet that has no width gets one (it had
    none: labels were cut). The template download is not touched."""
    if not sheet_data:
        from app.services import excel_fit
        for s in wb.worksheets:
            excel_fit.width_every_column(s)
    return wb
