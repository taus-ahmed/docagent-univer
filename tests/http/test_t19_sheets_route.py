"""RUN T19 phase 2: the `sheets` switch on the download route.

`GET /api/jobs/{id}/export?sheets=combined` (the default) puts every document
of a job on one sheet as its own block; `sheets=per_document` gives one sheet
per document named from its file; anything else is a 400, on every layout. A
job with one document is written as before whatever the switch says. An OLD
job (stored before any template type was recorded) downloads with the new
rules from its stored results - nothing is re-extracted. The job detail says
whether the job's template is a register.
"""
from __future__ import annotations

import io
import json

import pytest
from openpyxl import load_workbook

from tests.harness import bootstrap as bs

bs.bootstrap()


def _job(db, users, docs):
    from app.models.models import DocumentResult, ExtractionJob
    j = ExtractionJob(user_id=users["acme"].id, client_id="acme_001", status="completed",
                      total_docs=len(docs), successful=len(docs), input_source="upload")
    db.add(j)
    db.commit()
    db.refresh(j)
    for fn, fields in docs:
        db.add(DocumentResult(job_id=j.id, filename=fn, original_filename=fn, document_type="other",
                              overall_confidence="high", needs_review=False,
                              extraction_json=json.dumps({"extracted_data": {
                                  k: {"value": v, "confidence": "high"} for k, v in fields.items()}})))
    db.commit()
    return j


@pytest.fixture(scope="module")
def two(db, users):
    """An old job of two documents: no template type, scalar fields only."""
    return _job(db, users, [("inv1.pdf", {"Invoice Number": "INV-1", "Total": "100"}),
                            ("inv2.pdf", {"Invoice Number": "INV-2", "Total": "200", "Vendor": "Beta"})])


@pytest.fixture(scope="module")
def one(db, users):
    return _job(db, users, [("only.pdf", {"Invoice Number": "INV-7", "Total": "700"})])


def _download(client, auth, job_id, **params):
    q = "&".join(f"{k}={v}" for k, v in params.items())
    r = client.get(f"/api/jobs/{job_id}/export?{q}", headers=auth["acme"])
    return r


def _texts(ws):
    return [str(c.value) for row in ws.iter_rows() for c in row if c.value not in (None, "")]


class TestTheSwitch:
    def test_the_default_is_one_sheet_of_blocks(self, client, auth, two):
        r = _download(client, auth, two.id)
        assert r.status_code == 200, r.text
        wb = load_workbook(io.BytesIO(r.content))
        assert wb.sheetnames[:2] == ["All documents", "Layout check"]
        ws = wb["All documents"]
        where = [[c.value for c in row] for row in wb["Layout check"].iter_rows()]
        rows = [w for w in where if w and w[0] in ("inv1.pdf", "inv2.pdf")]
        assert [(w[0], w[1], w[2]) for w in rows] == [("inv1.pdf", "All documents", 1),
                                                     ("inv2.pdf", "All documents", rows[0][3] + 2)]
        assert "INV-1" in _texts(ws) and "INV-2" in _texts(ws)
        # block 2 has its own heading row: a third column (Vendor) block 1 does not
        a, b = rows
        heads_a = [ws.cell(a[2], c).value for c in range(1, ws.max_column + 1)]
        heads_b = [ws.cell(b[2], c).value for c in range(1, ws.max_column + 1)]
        assert "Vendor" in heads_b and "Vendor" not in heads_a

    def test_per_document_is_one_sheet_each_named_from_the_file(self, client, auth, two):
        r = _download(client, auth, two.id, sheets="per_document")
        assert r.status_code == 200, r.text
        wb = load_workbook(io.BytesIO(r.content))
        assert wb.sheetnames[:3] == ["inv1", "inv2", "Layout check"]
        assert "INV-1" in _texts(wb["inv1"]) and "INV-1" not in _texts(wb["inv2"])

    @pytest.mark.parametrize("layout", ["template", "regular", "as_printed"])
    def test_anything_else_is_refused_on_every_layout(self, client, auth, two, layout):
        r = _download(client, auth, two.id, layout=layout, sheets="both")
        assert r.status_code == 400 and "sheets" in r.text

    def test_one_document_is_written_as_before(self, client, auth, one):
        books = {}
        for sheets in ("combined", "per_document"):
            r = _download(client, auth, one.id, sheets=sheets)
            assert r.status_code == 200, r.text
            books[sheets] = load_workbook(io.BytesIO(r.content))
        for wb in books.values():
            assert wb.sheetnames[0] == "Results" and "Layout check" not in wb.sheetnames
        assert _texts(books["combined"]["Results"]) == _texts(books["per_document"]["Results"])

    def test_the_job_detail_says_whether_the_template_is_a_register(self, client, auth, two):
        r = client.get(f"/api/jobs/{two.id}", headers=auth["acme"])
        assert r.status_code == 200
        assert r.json()["register_template"] is False
