"""RUN T19 phase 4.1: the page choice and the sheet switch TOGETHER.

A batch of three real PDFs, each with its own page choice, uploaded through the
real route and job thread (only the model is faked, as in
test_t19_pages_job.py), then downloaded in all three forms with the switch
off (`sheets=combined`) and on (`sheets=per_document`). Asserted:

* each block of the one sheet (found through the Layout check's "Where each
  document is" table) holds its own file's chosen pages and no figure printed
  only on a page that was not ticked, and nothing of the other files;
* the per-document sheets hold the same as the blocks;
* the Layout check says, for each file with pages left out, which pages, in
  the file's own numbering;
* the switch costs no extraction: the engine ran once per file.
"""
from __future__ import annotations

import io
import json

import pytest

from tests.harness import bootstrap as bs
import re

from tests.http.test_t19_pages_job import (  # noqa: F401  (worker is a fixture)
    HANDED, _figures, worker)


def _norm(t):
    """A printed figure as a sheet cell holds it: no separators, no '.00'."""
    t = t.replace(",", "")
    return re.sub(r"\.0+$", "", t)


def _shows(tokens, shown):
    cells = set(shown.split())
    cells |= {_norm(c) for c in cells}
    return any(t in shown or _norm(t) in cells for t in tokens)

bs.bootstrap()

SRC = bs.TESTS_DIR / "fixtures" / "acceptance" / "source_docs"
FILES = [
    (SRC / "bank_statement" / "mammoth_2pg.pdf", [2]),
    (SRC / "financial_statements" / "bancofcal_xyz.pdf", [1, 3]),
    (SRC / "financial_statements" / "tcnj_financials.pdf", [2, 3]),
]


def _texts(path):
    import pdfplumber
    with pdfplumber.open(str(path)) as pdf:
        return [pg.extract_text() or "" for pg in pdf.pages]


def _download(client, auth, job_id, layout, sheets):
    import openpyxl
    r = client.get(f"/api/jobs/{job_id}/export?layout={layout}&sheets={sheets}",
                   headers=auth["acme"])
    assert r.status_code == 200, r.text[:300]
    return openpyxl.load_workbook(io.BytesIO(r.content))


def _where(wb):
    """{file name: (sheet, first row, last row)} from the Layout check."""
    ws = wb["Layout check"]
    rows = [[c.value for c in row] for row in ws.iter_rows()]
    for i, row in enumerate(rows):
        if row and row[0] == "Where each document is":
            out = {}
            for r in rows[i + 2:]:
                if not r or r[0] is None or len(r) < 4 or not isinstance(r[2], int):
                    break
                out[r[0]] = (r[1], r[2], r[3])
            return out
    raise AssertionError("no 'Where each document is' table")


def _text(ws, first=None, last=None):
    return " ".join(str(c.value) for row in ws.iter_rows(min_row=first, max_row=last)
                    for c in row if c.value is not None)


def _notes(wb):
    return [str(c.value) for row in wb["Layout check"].iter_rows() for c in row if c.value]


@pytest.mark.skipif(not all(p.exists() for p, _ in FILES),
                    reason="the acceptance source documents are not on disk")
def test_three_files_own_page_choice_switch_off_and_on(client, auth, db, worker):
    from app.models.models import ExtractionJob
    files = [("files", (p.name, p.read_bytes(), "application/pdf")) for p, _ in FILES]
    choice = json.dumps([{"name": p.name, "pages": pages} for p, pages in FILES])
    r = client.post("/api/extract/upload", headers=auth["acme"], files=files,
                    data={"client_id": "acme_001", "selected_pages": choice})
    assert r.status_code == 202, r.text
    job_id = r.json()["job_id"]
    for t in worker:
        t.join(300)
        assert not t.is_alive(), "the job thread did not finish"
    assert HANDED == {p.name: pages for p, pages in FILES}
    runs = dict(HANDED)

    db.expire_all()
    job = db.get(ExtractionJob, job_id)
    assert job.status == "completed", (job.status, job.error_message)
    status = client.get(f"/api/jobs/{job_id}", headers=auth["acme"]).json()
    assert status["page_choice_text"] == (
        "mammoth_2pg.pdf: pages 2 of 2; bancofcal_xyz.pdf: pages 1, 3 of 3; "
        "tcnj_financials.pdf: pages 2, 3 of 3"), status["page_choice_text"]

    figs = {p.name: _figures(_texts(p)) for p, _ in FILES}

    def check_doc(layout, name, shown, others):
        pages = dict((p.name, pg) for p, pg in FILES)[name]
        total = len(_texts(next(p for p, _ in FILES if p.name == name)))
        for n in range(1, total + 1):
            only_here = figs[name].get(n, ())
            if not only_here:
                continue
            if n in pages:
                assert _shows(only_here, shown), f"{layout} {name}: page {n} missing"
            else:
                assert not _shows(only_here, shown), f"{layout} {name}: page {n} was not ticked but is shown"
        for other in others:
            path = next(p for p, _ in FILES if p.name == name)
            mine = {_norm(w.strip(".,()$")) for t in _texts(path) for w in t.split()}
            theirs = [f for pg, fs in figs[other].items()
                      if pg in dict((p.name, x) for p, x in FILES)[other]
                      for f in fs if _norm(f) not in mine and len(f) >= 8]
            leaked = [f for f in theirs if _shows([f], shown)]
            assert not leaked, f"{layout} {name}: holds {other}'s figures {leaked[:3]}"

    names = [p.name for p, _ in FILES]
    expected_notes = ["Page 1 of 2 was not selected and was not read.",
                      "Page 2 of 3 was not selected and was not read.",
                      "Page 1 of 3 was not selected and was not read."]
    for layout in ("as_printed", "regular"):
        off = _download(client, auth, job_id, layout, "combined")
        where = _where(off)
        assert list(where) == names, where
        sheet_names = {s for s, _, _ in where.values()}
        assert sheet_names == {"All documents"}, where
        ws = off["All documents"]
        spans = [where[n][1:] for n in names]
        for (a, b), (c, _) in zip(spans, spans[1:]):
            assert c == b + 2, f"{layout}: not one empty row between blocks {spans}"
        for n in names:
            _, first, last = where[n]
            check_doc(layout + " off", n, _text(ws, first, last), [o for o in names if o != n])
        notes = _notes(off)
        for line in expected_notes:
            assert line in notes, (layout, line, notes)

        on = _download(client, auth, job_id, layout, "per_document")
        assert "All documents" not in on.sheetnames, on.sheetnames
        where_on = _where(on)
        assert list(where_on) == names
        for n in names:
            sheet, first, last = where_on[n]
            assert sheet in on.sheetnames
            on_text = _text(on[sheet], first, last)
            check_doc(layout + " on", n, on_text, [o for o in names if o != n])
            # the block on the one sheet holds the same words as the own sheet
            _, f0, l0 = where[n]
            assert sorted(_text(ws, f0, l0).split()) == sorted(on_text.split()), n
        for line in expected_notes:
            assert line in _notes(on), (layout, line)

    # Download Excel: one block per file, each holding its own name only
    off = _download(client, auth, job_id, "template", "combined")
    where = _where(off)
    assert list(where) == names, where
    for n in names:
        sheet, first, last = where[n]
        shown = _text(off[sheet], first, last)
        assert n in shown and not any(o in shown for o in names if o != n), (n, shown)
    on = _download(client, auth, job_id, "template", "per_document")
    assert "All documents" not in on.sheetnames
    for n in names:
        sheet, first, last = _where(on)[n]
        assert n in _text(on[sheet], first, last)

    # no new extraction for any download or switch position
    assert HANDED == runs
