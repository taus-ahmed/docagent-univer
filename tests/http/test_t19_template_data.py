"""RUN T19, phase 0B, routes a to d over HTTP: a filled workbook is imported,
saved as a template and run on ANOTHER document; no word or figure of the
file's DATA cells reaches the prompt or any of the three downloads. Real
workbooks from disk when they are there (the owner's Tests3 downloads), an
invented one always. Also: the shape endpoint names an old template's typed
values; /health carries the build stamp."""
from __future__ import annotations

import io
import json
import re
from pathlib import Path

import openpyxl
import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

from tests.http.test_batch_end_to_end import _await_job, _worker_env  # noqa: E402,F401
from tests.http.test_t18_old_values import _texts  # noqa: E402
from tests.test_t16_template_import import _SLOT, _bytes, _pdf  # noqa: E402
from tests.test_t19_import_structure import OLD, vendor_list  # noqa: E402

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
INPUT = bs.TESTS_DIR.parent / "docs" / "t19_input"
REAL = [INPUT / "template_bug" / "job_257_organized.xlsx",
        INPUT / "Tests3" / "bank_statement" / "job_248_results.xlsx",
        INPUT / "Tests3" / "payslip" / "job_258_results.xlsx",
        INPUT / "Tests3" / "credit_card" / "job_253_organized.xlsx",
        INPUT / "Tests3" / "w2" / "job_242_results.xlsx",
        INPUT / "Tests3" / "1099" / "job_237_as_printed.xlsx"]
OURS = {"legend", "layout check", "not organized", "anomalies", "template check", "categories", "charts"}


def _answer(router, text="", image_b64="", prompt="", **kw):
    """The model: a made-up value for every cell asked for, no table rows."""
    from connectors.base import LLMResponse
    out = {"fields": {}, "tables": {}}
    for sid, _label in _SLOT.findall(prompt or ""):
        out["fields"][sid] = {"value": f"NEW-{sid}", "source": f"NEW-{sid}", "page": 1}
    _answer.prompts.append(prompt or "")
    return LLMResponse(success=True, raw_text=json.dumps(out), parsed_json=out, model_used="stub", tokens_used=0, error="")


def _norm(s):
    return " ".join(str(s).casefold().split())


def _data_texts(data, grid):
    """The texts of the file's cells that are NOT typed in the template: a
    figure or reference of four digits or more, or a text of a word or more
    that is not one short word (the engine's own prompt says "page")."""
    from template_sheets import sheets_of
    typed = {_norm(c.get("value")) for _n, g in sheets_of(grid) for c in g["cells"].values() if str(c.get("value") or "").strip()}
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    out = set()
    for ws in wb.worksheets:
        if ws.title.lower() in OURS:
            continue
        for row in ws.iter_rows():
            for c in row:
                if c.value is None or str(c.value).startswith("="):
                    continue
                t = _norm(c.value)
                if t in typed:
                    continue
                if re.fullmatch(r"[\d.,\- :/]+", t):
                    if re.search(r"\d{4}", t):
                        out.add(t)
                elif len(t) >= 4 and not (len(t.split()) == 1 and len(t) <= 6):
                    out.add(t)
    return out


def _own(texts):
    """Of the data texts, those no prompt could say on its own: with a digit,
    or three words or more (a label's words, "Statement date", are the
    engine's vocabulary too; a vendor's or a person's name is not)."""
    return {t for t in texts if re.search(r"\d", t) or len(t.split()) >= 3}


def _run(client, auth, monkeypatch, tmp_path, name, data, n):
    from connectors.llm_router import LLMRouter
    h = auth["acme"]
    got = client.post("/api/templates/import", headers=h, files={"file": (name, data, XLSX)}).json()
    assert got.get("hadData"), f"{name}: not seen as a filled file"
    grid = json.loads(json.dumps(got["grid"]))
    for g in grid.get("sheets") or [grid]:
        g.pop("emptied", None)                                                # as the editor saves it
    old = _data_texts(data, grid)
    r = client.post("/api/templates", headers=h, json={"name": f"t19 real {n}", "document_type": "other", "description": json.dumps(grid),
                                                       "columns": [{"name": "A", "type": "Text", "order": 0}]})
    assert r.status_code == 201, r.text[:300]
    tid = r.json()["id"]
    pdf = tmp_path / f"doc{n}.pdf"
    _pdf(pdf, [[(60, 60, "Sample document"), (60, 80, "June 2026"), (60, 100, "Reference 77")]])
    _answer.prompts = []
    monkeypatch.setattr(LLMRouter, "extract", _answer)
    up = client.post("/api/extract/upload", headers=h, data={"client_id": "acme_001", "template_id": str(tid)},
                     files=[("files", (f"other{n}.pdf", pdf.read_bytes(), "application/pdf"))])
    assert up.status_code == 202, up.text
    job = up.json()["job_id"]
    _await_job(client, auth, job)
    hits = [(o, p[:60]) for p in _answer.prompts for o in _own(old) if re.search(rf"(?<!\w){re.escape(o)}(?!\w)", _norm(p))]
    assert not hits, f"{name}: the model was told of the file's data: {hits[:5]}"
    for q in ("", "?include_audit=true", "?layout=regular", "?layout=as_printed"):
        x = client.get(f"/api/jobs/{job}/export{q}", headers=h)
        assert x.status_code == 200, x.text[:200]
        seen = _texts(x.content)
        bad = [(w, t) for w, t in seen if _norm(t) in old]
        assert bad == [], f"{name} {q or 'excel'}: {bad[:6]}"


def test_an_invented_register_runs_clean(client, auth, _worker_env, monkeypatch, tmp_path):  # noqa: F811
    _run(client, auth, monkeypatch, tmp_path, "register.xlsx", _bytes(vendor_list()), 0)


@pytest.mark.parametrize("path", REAL, ids=[p.name for p in REAL])
def test_a_real_filled_workbook_runs_clean(client, auth, _worker_env, monkeypatch, tmp_path, path):  # noqa: F811
    if not path.exists():
        pytest.skip(f"{path.name} is not on this disk")
    _run(client, auth, monkeypatch, tmp_path, path.name, path.read_bytes(), 1 + REAL.index(path))


def test_the_shape_endpoint_names_the_data_cells(client, auth):
    d = client.post("/api/templates/shape", headers=auth["acme"], json={"grid": OLD}).json()
    keys = {x["key"] for x in d["looks_like_data"]}
    assert {"1,1", "2,1", "3,1"} <= keys and all(x["sheet"] == 0 for x in d["looks_like_data"])
    assert client.post("/api/templates/shape", headers=auth["acme"], json={"grid": {**OLD, "typed": sorted(keys)}}).json()["looks_like_data"] == []


def test_health_carries_the_build_stamp(client):
    d = client.get("/health").json()
    assert d["status"] == "ok" and isinstance(d["commit"], str) and 1 <= len(d["commit"]) <= 12
