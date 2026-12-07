"""RUN T16, phase 4: POST /api/templates/import - sign-in, limits, plain words, nothing stored."""
import io
import json

import openpyxl

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _book():
    wb = openpyxl.Workbook()
    wb.active.append(["Date", "Payee", "Amount"])
    wb.active.append(["2026-01-01", "Example", 5])
    for c in wb.active[1]:
        c.font = openpyxl.styles.Font(bold=True)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def _up(client, hdr, name, data):
    return client.post("/api/templates/import", headers=hdr, files={"file": (name, data, XLSX)})


def test_it_needs_a_sign_in(client):
    assert _up(client, {}, "a.xlsx", _book()).status_code in (401, 403)
    assert client.post("/api/templates/preview", json={"grid": {}}).status_code in (401, 403)


def test_a_workbook_is_previewed_saved_and_read_back(client, auth):
    before = len(client.get("/api/templates", headers=auth["acme"]).json())
    r = _up(client, auth["acme"], "My bills.xlsx", _book())
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["name"] == "My bills" and d["findings"][0]["kind"] == "table"
    assert len(client.get("/api/templates", headers=auth["acme"]).json()) == before, "a preview saves nothing"
    p = client.post("/api/templates/preview", headers=auth["acme"], json={"grid": d["grid"]})
    assert p.json()["findings"] == d["findings"]
    s = client.post("/api/templates", headers=auth["acme"], json={
        "name": "t16 import", "description": json.dumps(d["grid"]), "document_type": "other",
        "columns": [{"name": "Date", "type": "Text", "order": 0}]})
    assert s.status_code == 201, s.text
    assert [c["header"] for c in s.json()["shape"]["repeat_bands"][0]["columns"]] == ["Date", "Payee", "Amount"]
    t = s.json()["id"]
    assert client.get(f"/api/templates/{t}", headers=auth["acme"]).status_code == 200


def test_refusals_are_plain_words_and_never_a_crash(client, auth):
    for name, data in (("a.xls", b"x"), ("a.pdf", b"%PDF"), ("a.xlsx", b"nonsense"), ("a.xlsx", b""), ("", b"x"),
                       ("a.xlsx", b"PK" + b"0" * (6 * 1024 * 1024))):
        r = _up(client, auth["acme"], name or "noname", data)
        assert r.status_code == 422, (name, r.status_code)
        assert "Traceback" not in r.text and len(r.json()["detail"]) > 15


def test_used_count_is_the_firms_own(client, auth, db):
    from app.models import ExtractionJob
    s = client.post("/api/templates", headers=auth["acme"], json={
        "name": "t16 used", "description": json.dumps({"cells": {"0,0": {"value": "Date"}}}), "document_type": "other",
        "columns": [{"name": "Date", "type": "Text", "order": 0}]}).json()
    me = client.get("/api/auth/me", headers=auth["acme"]).json()["client_id"]

    def row():
        return next(t for t in client.get("/api/templates", headers=auth["acme"]).json() if t["id"] == s["id"])
    assert row()["used_count"] == 0 and row()["last_used_at"] is None
    for who in (me, me, "some_other_firm"):
        db.add(ExtractionJob(client_id=who, schema_id=str(s["id"]), status="completed"))
    db.commit()
    assert row()["used_count"] == 2 and row()["last_used_at"]


def test_the_editors_table_answer_covers_every_sheet(client, auth):
    sh = {"cells": {"0,0": {"value": "Date"}, "0,1": {"value": "Payee"}, "0,2": {"value": "Amount"}}}
    one = client.post("/api/templates/shape", headers=auth["acme"], json={"grid": sh}).json()
    assert (one["bands"][0]["c1"], one["bands"][0]["c2"]) == (0, 2)
    two = client.post("/api/templates/shape", headers=auth["acme"],
                      json={"grid": {"sheets": [{"name": "A", **sh}, {"name": "B", **sh}]}}).json()
    assert two["usable"] and len(two["bands"]) == 2
