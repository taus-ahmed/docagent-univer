"""Page selections fail at the upload boundary, before any side effect."""

import io
import json

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()


def _pdf(pages=2):
    from pypdf import PdfWriter

    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=72, height=72)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _two_page_pdf():
    return _pdf(2)


def _post(client, auth, selected_pages, files=None):
    return client.post(
        "/api/extract/upload",
        headers=auth["acme"],
        data={"client_id": "acme_001", "selected_pages": selected_pages},
        files=files or [("files", ("two-pages.pdf", _two_page_pdf(),
                                    "application/pdf"))],
    )


def _capture_worker(monkeypatch):
    """The kwargs the upload route hands the worker thread (nothing runs)."""
    captured = {}

    def capture_save(_storage, _content, filename, _job_id, **_kwargs):
        return f"test/{filename}", f"test/{filename}"

    class CapturedThread:
        def __init__(self, *, kwargs, **_rest):
            captured.update(kwargs)

        def start(self):
            captured["started"] = True

    monkeypatch.setattr(
        "app.core.storage.StorageService.save_upload", capture_save)
    monkeypatch.setattr(
        "app.api.routes.extract.threading.Thread", CapturedThread)
    return captured


def _forbid_side_effects(monkeypatch):
    def forbidden_save(*_args, **_kwargs):
        pytest.fail("invalid selected_pages reached storage")

    class ForbiddenThread:
        def __init__(self, *_args, **_kwargs):
            pytest.fail("invalid selected_pages constructed a worker")

    monkeypatch.setattr(
        "app.core.storage.StorageService.save_upload", forbidden_save)
    monkeypatch.setattr(
        "app.api.routes.extract.threading.Thread", ForbiddenThread)


@pytest.mark.parametrize(
    ("selected_pages", "message"),
    [
        (json.dumps(["1"]), "integer"),
        (json.dumps([1.0]), "integer"),
        (json.dumps([True]), "integer"),
        (json.dumps([0]), "positive"),
        (json.dumps([-1]), "positive"),
        (json.dumps([]), "empty"),
        (json.dumps({"page": 1}), "array"),
        ("not-json", "json"),
        (json.dumps([999]), "2 page"),
    ],
)
def test_invalid_selected_pages_are_rejected_before_side_effects(
        client, auth, db, monkeypatch, selected_pages, message):
    from app.models.models import ExtractionJob

    before = db.query(ExtractionJob).count()
    _forbid_side_effects(monkeypatch)

    response = _post(client, auth, selected_pages)

    assert response.status_code == 400, response.text
    assert message in response.json()["detail"].casefold()
    db.expire_all()
    assert db.query(ExtractionJob).count() == before


def test_duplicate_pages_are_normalized_before_worker(
        client, auth, monkeypatch):
    """RUN T19: the worker is handed one list PER FILE; a flat list is the
    same list for every file. Three pages, so [2, 1] is a real subset."""
    captured = _capture_worker(monkeypatch)

    response = _post(client, auth, json.dumps([2, 1, 2, 1]),
                     files=[("files", ("three-pages.pdf", _pdf(3), "application/pdf"))])

    assert response.status_code == 202, response.text
    assert captured["selected_pages"] == [[2, 1]]
    assert captured["started"] is True


# ── RUN T19: the choice is per file, and remembered ──────────────────────────

def _two_files():
    return [("files", ("six.pdf", _pdf(6), "application/pdf")),
            ("files", ("three.pdf", _pdf(3), "application/pdf"))]


def test_every_page_ticked_is_no_selection(client, auth, monkeypatch):
    """A list naming every page of the file is the default: the worker gets
    None, exactly as when nothing was sent (RULE A: the output cannot
    differ from an upload with no page choice)."""
    captured = _capture_worker(monkeypatch)
    response = _post(client, auth, json.dumps([1, 2]))
    assert response.status_code == 202, response.text
    assert captured["selected_pages"] is None


def test_per_file_choice_reaches_the_worker_and_the_job(client, auth, db, monkeypatch):
    from app.models.models import ExtractionJob
    captured = _capture_worker(monkeypatch)
    body = json.dumps([{"name": "six.pdf", "pages": [1, 2, 5]}, {"name": "three.pdf"}])
    response = _post(client, auth, body, files=_two_files())
    assert response.status_code == 202, response.text
    assert captured["selected_pages"] == [[1, 2, 5], None]
    job = db.get(ExtractionJob, response.json()["job_id"])
    db.refresh(job)
    assert job.marks()["page_choice"] == [{"name": "six.pdf", "pages": [1, 2, 5], "of": 6}]
    # the quota counts the selected pages only: 3 of six.pdf + all 3 of three.pdf
    assert job.marks()["pages"] == 6
    r = client.get(f"/api/jobs/{job.id}", headers=auth["acme"])
    assert r.status_code == 200
    assert r.json()["page_choice_text"] == "pages 1, 2, 5 of 6"
    listed = [j for j in client.get("/api/jobs", headers=auth["acme"]).json() if j["id"] == job.id]
    assert listed and listed[0]["page_choice_text"] == "pages 1, 2, 5 of 6"


def test_per_file_choice_as_bare_lists_and_nulls(client, auth, monkeypatch):
    captured = _capture_worker(monkeypatch)
    response = _post(client, auth, json.dumps([None, [3, 1]]), files=_two_files())
    assert response.status_code == 202, response.text
    assert captured["selected_pages"] == [None, [3, 1]]


def test_two_files_both_subsets_say_so_in_words(client, auth, db, monkeypatch):
    from app.models.models import ExtractionJob
    _capture_worker(monkeypatch)
    body = json.dumps([{"pages": [6]}, {"pages": [2]}])
    response = _post(client, auth, body, files=_two_files())
    assert response.status_code == 202, response.text
    job = db.get(ExtractionJob, response.json()["job_id"])
    db.refresh(job)
    assert job.marks()["pages"] == 2
    r = client.get(f"/api/jobs/{job.id}", headers=auth["acme"]).json()
    assert r["page_choice_text"] == "six.pdf: pages 6 of 6; three.pdf: pages 2 of 3"


@pytest.mark.parametrize(
    ("selected_pages", "message"),
    [
        (json.dumps([{"name": "three.pdf", "pages": [1]}, None]), "position"),
        (json.dumps([{"pages": [1]}]), "one entry per file"),
        (json.dumps([{"pages": [7]}, None]), "out of range"),
        (json.dumps([{"pages": []}, None]), "empty"),
        (json.dumps([None, "2"]), "object"),
    ],
)
def test_per_file_mistakes_are_refused_before_side_effects(
        client, auth, db, monkeypatch, selected_pages, message):
    from app.models.models import ExtractionJob
    before = db.query(ExtractionJob).count()
    _forbid_side_effects(monkeypatch)
    response = _post(client, auth, selected_pages, files=_two_files())
    assert response.status_code == 400, response.text
    assert message in response.json()["detail"].casefold()
    db.expire_all()
    assert db.query(ExtractionJob).count() == before


def test_a_rerun_repeats_the_jobs_page_choice(client, auth, db, monkeypatch):
    """Rule 7: re-running a job reads the pages that job read."""
    from app.models.models import DocumentResult, ExtractionJob
    captured = _capture_worker(monkeypatch)
    body = json.dumps([{"name": "six.pdf", "pages": [1, 2, 5]}, None])
    response = _post(client, auth, body, files=_two_files())
    job_id = response.json()["job_id"]
    job = db.get(ExtractionJob, job_id)
    db.refresh(job)
    job.status = "completed"
    # the records a finished job has, pointing at its stored files
    for name in ("six.pdf", "three.pdf"):
        db.add(DocumentResult(job_id=job_id, filename=name, original_filename=name,
                              s3_key=f"test/{name}", document_type="other"))
    db.commit()
    stored = {"test/six.pdf": _pdf(6), "test/three.pdf": _pdf(3)}
    monkeypatch.setattr("app.core.storage.StorageService.get_bytes",
                        lambda _s, key: stored.get(key))
    captured.clear()
    r = client.post(f"/api/jobs/{job_id}/rerun", json={}, headers=auth["acme"])
    assert r.status_code == 202, r.text
    assert captured["selected_pages"] == [[1, 2, 5], None]
    new = db.get(ExtractionJob, r.json()["job_id"])
    db.refresh(new)
    assert new.marks()["page_choice"] == [{"name": "six.pdf", "pages": [1, 2, 5], "of": 6}]
