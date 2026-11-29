"""RUN T7 Stage 3: the download choice - `layout=regular` (the organized
layout) and `layout=as_printed` (the page as printed) on the job export."""
import io

from openpyxl import load_workbook

from tests.harness import bootstrap as bs
from tests.http.test_organized_export_route import _job

bs.bootstrap()


def _values(ws):
    return [c.value for row in ws.iter_rows() for c in row if c.value is not None]


def test_as_printed_export_lays_out_every_word(client, db, users, auth, tmp_path):
    j = _job(db, users, tmp_path)
    r = client.get(f"/api/jobs/{j.id}/export?layout=as_printed", headers=auth["acme"])
    assert r.status_code == 200, r.text
    assert "as_printed" in r.headers["content-disposition"]
    wb = load_workbook(io.BytesIO(r.content))
    vals = _values(wb["stub"])
    assert "Employer Name:" in vals and "ACME Corp" in vals and 5731.0 in vals
    assert "stub.pdf" not in vals                     # nothing added to the page
    assert "Layout check" in wb.sheetnames and "Legend" in wb.sheetnames


def test_regular_is_the_organized_layout(client, db, users, auth, tmp_path):
    j = _job(db, users, tmp_path)
    a = client.get(f"/api/jobs/{j.id}/export?layout=regular", headers=auth["acme"])
    b = client.get(f"/api/jobs/{j.id}/export?layout=organized", headers=auth["acme"])
    assert a.status_code == b.status_code == 200
    wa, wb_ = load_workbook(io.BytesIO(a.content)), load_workbook(io.BytesIO(b.content))
    assert _values(wa["stub"]) == _values(wb_["stub"])


def test_unknown_layout_is_refused(client, db, users, auth, tmp_path):
    j = _job(db, users, tmp_path)
    r = client.get(f"/api/jobs/{j.id}/export?layout=pretty", headers=auth["acme"])
    assert r.status_code == 400 and "as_printed" in r.text


def test_another_firms_job_is_not_found(client, db, users, auth, tmp_path):
    j = _job(db, users, tmp_path)
    r = client.get(f"/api/jobs/{j.id}/export?layout=as_printed", headers=auth["other"])
    assert r.status_code == 404
