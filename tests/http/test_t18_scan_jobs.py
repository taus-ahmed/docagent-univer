"""RUN T18 phase 3, as a user sees it: a scan that does not fit in memory fails
alone, in plain words; the job list says what a running job is doing."""
from tests.http.test_batch_end_to_end import (_await_job, _results, _upload, _worker_env,  # noqa: F401
                                              bank_template, STATEMENTS)


def test_a_scan_that_does_not_fit_fails_alone(client, auth, bank_template, monkeypatch):  # noqa: F811
    import scan_worker as SW
    from app.services import job_worker as JW
    real, n = JW._extract_with_template, []

    def lost(orch, path, *a, **k):
        n.append(path)
        if len(n) == 1:
            raise SW.ScanLost(SW.LOST)
        return real(orch, path, *a, **k)
    monkeypatch.setattr(JW, "_extract_with_template", lost)
    from app.config import settings
    monkeypatch.setattr(settings, "DOCUMENT_CONCURRENCY", 1)
    monkeypatch.setattr(settings, "INFER_CONCURRENCY", None)
    job = _await_job(client, auth, _upload(client, auth, STATEMENTS[:2], bank_template.id)["job_id"])
    assert job["status"] == "partial" and (job["successful"], job["failed"]) == (1, 1)
    bad = [r for r in _results(client, auth, job["id"]) if r["validation_errors"]]
    assert any(r["validation_errors"] == SW.LOST for r in bad)


def test_the_job_list_says_what_a_running_job_is_doing(client, auth, db, users):
    import job_progress as JP
    from app.models.models import ExtractionJob
    a = auth["acme"]
    j = ExtractionJob(user_id=users["acme"].id, client_id="acme_001", status="processing", total_docs=1)
    db.add(j)
    db.commit()
    JP._NOW[j.id] = {1: (JP.WAITING, "Waiting (2 ahead of you)")}
    try:
        said = {x["id"]: x["progress_message"] for x in client.get("/api/jobs", headers=a).json()}
        assert said[j.id] == "Waiting (2 ahead of you)"
        assert client.get(f"/api/jobs/{j.id}", headers=a).json()["progress_message"] == "Waiting (2 ahead of you)"
        j.status = "failed"
        db.commit()
        assert client.get(f"/api/jobs/{j.id}", headers=a).json()["progress_message"] is None
    finally:
        JP.clear(j.id)
