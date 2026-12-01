"""RUN T10 stage 2.4: documents of one job run in parallel (DOCUMENT_CONCURRENCY),
saved in upload order; a failed document and a cancel behave as before."""
import threading
import time
from pathlib import Path

from tests.harness import bootstrap as bs

bs.bootstrap()

from tests.http.test_job_cancel import _job, _ok, _rows, _set_status, worker  # noqa: E402,F401


def test_five_documents_three_at_once_one_fails_one_cancelled(
        db, users, worker, _db_url, monkeypatch):  # noqa: F811
    from app.config import settings
    from app.models.models import ExtractionJob
    monkeypatch.setattr(settings, "INFER_CONCURRENCY", None)
    monkeypatch.setattr(settings, "DOCUMENT_CONCURRENCY", 3)
    job = _job(db, users["acme2"], status="pending", n=5)
    live, peak, lock = [0], [0], threading.Lock()

    def fake(_o, path, *a, **k):
        name = Path(path).name
        with lock:
            live[0] += 1
            peak[0] = max(peak[0], live[0])
        try:
            time.sleep(0.15)
            if name == "c.pdf":
                raise RuntimeError("engine failed on this document")
            if name == "e.pdf":
                time.sleep(1.0)          # a..d are saved first
                _set_status(_db_url, job.id, "cancelled")
            return [_ok(name)]
        finally:
            with lock:
                live[0] -= 1

    worker(job, ["a.pdf", "b.pdf", "c.pdf", "d.pdf", "e.pdf"], fake)
    rows = _rows(db, job.id)
    assert peak[0] == 3                                  # three documents at once
    assert rows[0] == ("a.pdf", "cheque", True) and rows[1] == ("b.pdf", "cheque", True)
    assert rows[2][0] == "c.pdf" and rows[2][1] not in ("cheque", "cancelled")
    assert rows[3] == ("d.pdf", "cheque", True)
    assert rows[4] == ("e.pdf", "cancelled", False)
    db.expire_all()
    j = db.get(ExtractionJob, job.id)
    assert j.status == "cancelled" and j.successful == 3
