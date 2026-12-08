"""RUN T18, phase 1: every template endpoint, as a super-admin (who belongs to
no client), a client's admin and a normal user. The words "client_id is
required" never reach a person."""
import json

import pytest

from tests.http.test_t16_template_import_route import XLSX, _book

GRID = {"cells": {"0,0": {"value": "Date"}, "0,1": {"value": "Payee"}, "0,2": {"value": "Amount"}}, "colWidths": [], "merges": {}, "repeatRows": []}
BODY = {"description": json.dumps(GRID), "document_type": "other", "columns": [{"name": "Date", "type": "Text", "order": 0}]}


@pytest.mark.parametrize("who", ["super", "acme", "acme2"])
def test_every_template_endpoint(client, auth, who):
    h = auth[who]
    ok = []

    def call(method, url, **kw):
        r = getattr(client, method)(url, headers=h, **kw)
        assert r.status_code < 400, (who, method, url, r.status_code, r.text)
        assert "client_id is required" not in r.text
        ok.append(url)
        return r
    call("get", "/api/templates")
    for keep in ("false", "true"):
        d = call("post", "/api/templates/import", files={"file": ("a.xlsx", _book(), XLSX)}, data={"keep": keep}).json()
    call("post", "/api/templates/preview", json={"grid": d["grid"]})
    call("post", "/api/templates/shape", json=d["grid"])
    t = call("post", "/api/templates", json={**BODY, "name": f"t18 {who}"}).json()["id"]
    call("get", f"/api/templates/{t}")
    call("put", f"/api/templates/{t}", json={"name": f"t18 {who} again"})
    copy = call("post", "/api/templates", json={**BODY, "name": f"Copy of t18 {who}"}).json()["id"]   # duplicate
    for x in (t, copy):
        call("delete", f"/api/templates/{x}")


@pytest.mark.parametrize("who, client_id, status", [
    ("super", "acme_001", 202), ("super", "", 400), ("acme", "", 202), ("acme2", "", 202)])
def test_a_sample_document(client, auth, pdf_bytes, monkeypatch, who, client_id, status):
    monkeypatch.setattr("app.api.routes.extract.threading.Thread",
                        lambda *a, **k: type("T", (), {"start": lambda self: None})())
    r = client.post("/api/extract/upload", headers=auth[who], data={"client_id": client_id},
                    files=[("files", ("doc.pdf", pdf_bytes, "application/pdf"))])
    assert r.status_code in (status, 200 if status == 202 else status), r.text
    assert "client_id" not in r.text or status != 400
    if status == 400:
        assert "choose which client" in r.json()["detail"]
    else:
        job = client.get(f"/api/jobs/{r.json()['job_id']}/inferred-templates", headers=auth[who])
        assert job.status_code == 200 and job.json() == []


def test_the_clients_a_super_admin_chooses_from(client, auth):
    r = client.get("/api/admin/tenants", headers=auth["super"])
    assert r.status_code == 200 and any(t["client_id"] == "acme_001" for t in r.json())
    for who in ("acme", "acme2"):
        assert client.get("/api/admin/tenants", headers=auth[who]).status_code == 403
