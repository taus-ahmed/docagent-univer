"""RUN T19 phase 1: a job with a page choice PER FILE, through the real
upload route and the real job thread, to the three downloads.

Only the model is faked (the engine's answer for each file records which
pages it was handed). What is asserted is what the user gets: the job says
"pages 2 of 2" for the file with a choice, the stored words of that file hold
page 2 only, Organized and As Printed show page 2 and say in one line that
page 1 was not selected, and the review's page dialog lists page 2 alone.
"""
from __future__ import annotations

import io
import json
import re
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

SRC = bs.TESTS_DIR / "fixtures" / "acceptance" / "source_docs"
STATEMENT = SRC / "bank_statement" / "mammoth_2pg.pdf"
OTHER = SRC / "invoice" / "flowparse_invoice_tax.pdf"

HANDED = {}


def _fake_extract(orchestrator, file_path, template_data, selected_pages=None,
                  batch_schemas=None):
    """The engine, reduced to its contract for this test: the page choice it
    was handed, and the result keys the real engine writes for it."""
    import extractor
    import pdfplumber
    p = Path(file_path)
    with pdfplumber.open(str(p)) as pdf:
        total = len(pdf.pages)
    HANDED[p.name] = selected_pages
    chosen = sorted(set(selected_pages)) if selected_pages is not None else list(range(1, total + 1))
    left = [n for n in range(1, total + 1) if n not in chosen]
    ed = {"document_type": "other", "extracted_fields": {"B1": p.name},
          "extracted_data": {"File": {"value": p.name, "confidence": "high", "ref": "B1"}},
          "slot_map": {"fields": [{"ref": "B1", "row_label": "File", "slot_id": "B1"}], "tables": []},
          "field_provenance": {"B1": {"page": chosen[0], "grounded": True, "source": p.name}},
          "validation": {"confidence_map": {"B1": "high"}, "flagged_fields": [],
                         "page_origins": {str(n): "native" for n in chosen},
                         "selected_pages": chosen if selected_pages is not None else None,
                         "pages_not_selected": left, "file_page_count": total},
          "validation_notes": ([extractor.pages_not_selected_text(left, total)] if left else []),
          "template_type": "slot", "extraction_method": "slot_directed"}
    if selected_pages is None:
        ed["validation"].pop("selected_pages")
        ed["validation"].pop("pages_not_selected")
        ed["validation"].pop("file_page_count")
    return [SimpleNamespace(filename=p.name, document_type="other", success=True,
                            extracted_data=ed, extraction_response=None,
                            validation=SimpleNamespace(needs_review=False, errors=[]),
                            processing_time_ms=1, error="")]


@pytest.fixture
def worker(monkeypatch, _db_url):
    import orchestrator
    from app.config import settings
    monkeypatch.setattr(settings, "DATABASE_URL", _db_url)
    monkeypatch.setattr(settings, "RATE_LIMIT_DELAY", 0.0)
    monkeypatch.setattr(orchestrator, "Orchestrator",
                        lambda client_schema_path: SimpleNamespace())
    monkeypatch.setattr("app.services.job_worker._extract_with_template", _fake_extract)
    threads = []
    real = threading.Thread

    class _Tracked(real):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            threads.append(self)
    monkeypatch.setattr("app.api.routes.extract.threading",
                        SimpleNamespace(Thread=_Tracked))
    HANDED.clear()
    return threads


def _words(texts):
    where = {}
    for i, t in enumerate(texts, 1):
        for w in set(re.findall(r"(?<![A-Za-z])[A-Za-z]{7,}(?![A-Za-z])", t)):
            where.setdefault(w, set()).add(i)
    out = {}
    for w, pages in where.items():
        if len(pages) == 1:
            out.setdefault(next(iter(pages)), set()).add(w)
    return out


def _figures(texts):
    where = {}
    for i, t in enumerate(texts, 1):
        for w in set(re.findall(r"(?<![A-Za-z0-9])(?=[A-Za-z0-9.,/-]*\d)[A-Za-z0-9][A-Za-z0-9.,/-]{5,}(?![A-Za-z0-9])", t)):
            where.setdefault(w.strip(".,"), set()).add(i)
    out = {}
    for w, pages in where.items():
        if len(pages) == 1 and w:
            out.setdefault(next(iter(pages)), set()).add(w)
    return out


def _shows(tokens, shown):
    flat = shown.replace(",", "")
    return any(t in shown or t.replace(",", "") in flat for t in tokens)


def _sheet_text(wb, stem):
    """The text of the one document's own sheet (named from its file)."""
    sheets = [ws for ws in wb.worksheets if ws.title.startswith(stem[:20])]
    assert sheets, (stem, wb.sheetnames)
    return " ".join(str(c.value) for ws in sheets
                    for row in ws.iter_rows() for c in row if c.value is not None)


def _download(client, auth, job_id, layout):
    """One sheet per document (phase 2's switch), so a document's sheet can
    be read by its file name."""
    import openpyxl
    r = client.get(f"/api/jobs/{job_id}/export?layout={layout}&sheets=per_document", headers=auth["acme"])
    assert r.status_code == 200, r.text[:300]
    return openpyxl.load_workbook(io.BytesIO(r.content))


@pytest.mark.skipif(not (STATEMENT.exists() and OTHER.exists()),
                    reason="the acceptance source documents are not on disk")
def test_a_job_with_a_page_choice_per_file(client, auth, db, worker):
    import pdfplumber
    from app.models.models import ExtractionJob
    files = [("files", (STATEMENT.name, STATEMENT.read_bytes(), "application/pdf")),
             ("files", (OTHER.name, OTHER.read_bytes(), "application/pdf"))]
    choice = json.dumps([{"name": STATEMENT.name, "pages": [2]}, None])
    r = client.post("/api/extract/upload", headers=auth["acme"], files=files,
                    data={"client_id": "acme_001", "selected_pages": choice})
    assert r.status_code == 202, r.text
    job_id = r.json()["job_id"]
    for t in worker:
        t.join(300)
        assert not t.is_alive(), "the job thread did not finish"

    # the engine was handed each file's own choice
    assert HANDED == {STATEMENT.name: [2], OTHER.name: None}

    # the job remembers it and says it in words
    db.expire_all()
    job = db.get(ExtractionJob, job_id)
    assert job.status == "completed", (job.status, job.error_message)
    assert job.marks()["page_choice"] == [{"name": STATEMENT.name, "pages": [2], "of": 2}]
    status = client.get(f"/api/jobs/{job_id}", headers=auth["acme"]).json()
    assert status["page_choice_text"] == "pages 2 of 2"
    assert status["page_choice"] == [{"name": STATEMENT.name, "pages": [2], "of": 2}]

    # the stored words of the statement hold page 2 only
    results = client.get(f"/api/jobs/{job_id}/results", headers=auth["acme"]).json()
    by_name = {d["original_filename"]: d for d in results}
    assert set(by_name) == {STATEMENT.name, OTHER.name}
    from app.models.models import DocumentResult
    from app.services import perception_store as PS
    stored = db.get(DocumentResult, by_name[STATEMENT.name]["id"])
    perc = PS.stored(stored)
    assert perc is not None and [p["page"] for p in perc["pages"]] == [2]
    other = PS.stored(db.get(DocumentResult, by_name[OTHER.name]["id"]))
    with pdfplumber.open(str(OTHER)) as pdf:
        assert [p["page"] for p in other["pages"]] == list(range(1, len(pdf.pages) + 1))

    # the three downloads: page 2 shown, page 1 absent, the Layout check says so
    with pdfplumber.open(str(STATEMENT)) as pdf:
        texts = [pg.extract_text() or "" for pg in pdf.pages]
    words, figures = _words(texts), _figures(texts)
    for layout in ("as_printed", "regular"):
        wb = _download(client, auth, job_id, layout)
        shown = _sheet_text(wb, STATEMENT.stem)
        leaked = [w for w in words.get(1, ()) if w in shown]
        assert not leaked, f"{layout}: page 1 is in the download: {leaked[:5]}"
        assert not _shows(figures.get(1, ()), shown), f"{layout}: a page 1 figure is in the download"
        assert _shows(figures.get(2, ()), shown), f"{layout}: page 2 missing"
        lines = [str(c.value) for row in wb["Layout check"].iter_rows() for c in row if c.value]
        assert "Page 1 of 2 was not selected and was not read." in lines, lines
    wb = _download(client, auth, job_id, "template")
    assert wb.sheetnames

    # the review's page dialog lists the page the job read
    meta = client.get(f"/api/jobs/{job_id}/docs/{by_name[STATEMENT.name]['id']}/pages/2",
                      headers=auth["acme"])
    assert meta.status_code == 200, meta.text[:300]
    assert meta.json()["selected_pages"] == [2]
    assert meta.json()["page_count"] == 2
    meta2 = client.get(f"/api/jobs/{job_id}/docs/{by_name[OTHER.name]['id']}/pages/1",
                       headers=auth["acme"])
    assert meta2.status_code == 200 and meta2.json()["selected_pages"] is None
