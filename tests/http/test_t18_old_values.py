"""RUN T18, phase 2: a template saved from a FILLED file never copies what that
file said. The whole way: import, save, run a different document, download.
Invented files only."""
import datetime as dt
import importlib.util
import io
import json
import re

import openpyxl
import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

from tests.http.test_batch_end_to_end import _await_job, _worker_env  # noqa: E402,F401
from tests.test_t16_template_import import _SLOT, _bytes, _new, _pdf  # noqa: E402

_spec = importlib.util.spec_from_file_location("t18_old_values", bs.TESTS_DIR.parent / "tools" / "t18_old_values.py")
_tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_tool)

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
#: every word and figure of the first document
OLD = ["Plover", "Joinery", "Lantern Quay", "0042187765", "071000505", "1254", "1,254", "4980", "4,980", "8812", "Payroll", "3117.55",
       "Wren Halloway", "March"]
COLS = ("Date", "Description", "Amount")
NEW = {"Account holder": "Juniper Yard", "Account number": "5550001234", "Opening balance": "10.00"}
ROWS = [("2026-06-01", "Coffee", "4.00"), ("2026-06-02", "Refund", "9.00")]


def book():
    """A filled statement whose old words are everywhere a file can hold them."""
    wb, ws = _new([
        ["Lantern Quay Bank"],
        ["Statement of Plover Street Joinery LLC"],
        ["Account holder", "Plover Street Joinery LLC"],
        ["Account number", "0042187765"],
        ["Opening balance", 1254],
        ["Adjusted balance", "=B5+1254"],
        ["Fees", "=3117.55+12"],
        ["Prepared for", '="Plover Street Joinery LLC"'],
        [],
        ["Date", "Description", "Amount"],
        [dt.date(2026, 3, 1), "Card purchase 8812", 1254.0],
        [dt.date(2026, 3, 4), "Payroll", 4980.0],
        [dt.date(2026, 3, 9), "Wren Halloway", 220.0],
        ["Total", None, "=SUM(C11:C13)"],
    ], [10], title="Plover Street Joinery LLC")
    ws["B3"].comment = openpyxl.comments.Comment("checked with Wren Halloway", "x")
    ws.oddHeader.center.text = "Plover Street Joinery LLC, March"
    wb.properties.title = "Plover Street Joinery LLC"
    return wb


def _answer(router, text="", image_b64="", prompt="", **kw):
    from connectors.base import LLMResponse
    out = {"fields": {}, "tables": {}}
    for sid, label in _SLOT.findall(prompt or ""):
        v = NEW.get(re.sub(r'".*', "", label))
        if v:
            out["fields"][sid] = {"value": v, "source": f"{label} {v}", "page": 1}
    for name in re.findall(r'TABLE "([^"]+)"', prompt or ""):
        out["tables"][name] = [{**dict(zip(COLS, r)), "source": " ".join(r), "page": 1} for r in ROWS]
    _answer.prompts.append(prompt or "")
    return LLMResponse(success=True, raw_text=json.dumps(out), parsed_json=out, model_used="stub", tokens_used=0, error="")


def _texts(data):
    return _tool.everything(openpyxl.load_workbook(io.BytesIO(data)))


def test_no_old_value_anywhere_in_the_output(client, auth, _worker_env, monkeypatch, tmp_path):  # noqa: F811
    from connectors.llm_router import LLMRouter
    h = auth["acme"]
    got = client.post("/api/templates/import", headers=h, files={"file": ("Plover March.xlsx", _bytes(book()), XLSX)}).json()
    assert got["hadData"] and got["grid"]["structureOnly"] is True
    grid = {k: v for k, v in got["grid"].items() if k != "emptied"}              # as the editor saves it
    r = client.post("/api/templates", headers=h, json={"name": "t18 old values", "document_type": "other", "description": json.dumps(grid),
                                                       "columns": [{"name": "Date", "type": "Text", "order": 0}]})
    assert r.status_code == 201, r.text
    tid = r.json()["id"]
    saved = json.loads(client.get(f"/api/templates/{tid}", headers=h).json()["description"])
    assert saved["structureOnly"] is True, "the template says it holds no data of its file"
    assert sorted(saved["formulas"].values()) == [f for f in saved["formulas"].values() if f.startswith("=SUM(")]

    items, y = [], 60
    for k, v in NEW.items():
        items += [(60, y, k), (220, y, v)]
        y += 18
    for row in [COLS, *ROWS]:
        y += 18
        items += [(60 + 120 * i, y, t) for i, t in enumerate(row)]
    pdf = tmp_path / "doc.pdf"
    _pdf(pdf, [items])
    _answer.prompts = []
    monkeypatch.setattr(LLMRouter, "extract", _answer)
    up = client.post("/api/extract/upload", headers=h, data={"client_id": "acme_001", "template_id": str(tid)},
                     files=[("files", ("june.pdf", pdf.read_bytes(), "application/pdf"))])
    assert up.status_code == 202, up.text
    job = up.json()["job_id"]
    _await_job(client, auth, job)
    assert _answer.prompts and not [x for x in OLD for p in _answer.prompts if x in p], "nor is the model told of one"
    for q in ("", "?include_audit=true", "?draft=true"):
        x = client.get(f"/api/jobs/{job}/export{q}", headers=h)
        assert x.status_code == 200, x.text[:200]
        seen = _texts(x.content)
        flat = " | ".join(t for _w, t in seen)
        assert "Juniper Yard" in flat and "Coffee" in flat and "Refund" in flat
        assert [(w, t) for w, t in seen for o in OLD if o.casefold() in t.casefold() and "t18 old" not in t] == []


@pytest.mark.parametrize("typed, kept", [("Summary", True), ("Account", True), ("2025", True), ("Sheet1", True), ("INV 2026-0142", False), ("Meridian Card Services State", False), ("Plover Street Joinery LLC", False)])
def test_a_tab_named_after_the_document(typed, kept):
    from app.services.template_import import import_file
    wb = book()
    wb.active.title = typed
    assert (import_file("a.xlsx", _bytes(wb))["grid"]["sheetName"] == typed) is kept
    assert import_file("a.xlsx", _bytes(wb), keep=True)["grid"]["sheetName"] == typed


def test_formulas_follow_a_renamed_tab():
    from app.services.template_import import import_file
    wb = book()
    s = wb.create_sheet("Summary")
    s.append(["Total spent", "='Plover Street Joinery LLC'!C14"])
    g = import_file("a.xlsx", _bytes(wb))["grid"]
    assert [x["name"] for x in g["sheets"]] == ["Sheet1", "Summary"]
    (f,) = g["sheets"][1]["formulas"].values()
    assert f.startswith("='Sheet1'!C") and "Plover" not in f


def test_the_editor_is_told_what_to_look_at_beside_its_cell(client, auth):
    def ask(rows, **k):
        g = {"cells": {f"{r},{c}": {"value": v} for r, row in rows.items() for c, v in row.items()}, **k}
        return client.post("/api/templates/shape", headers=auth["acme"], json={"grid": g}).json()
    d = ask({0: {1: "Date", 2: "Item", 3: "Amount"}, 14: {0: "Total"}})
    (n,) = d["notes"]
    assert (n["sheet"], n["row"], n["col"], n["blocks"]) == (0, 0, 0, False) and "has no heading" in n["text"]
    assert ask({0: {0: "Expense report"}, 1: {0: "Employee"}, 3: {0: "Date", 1: "Item", 2: "Amount"}})["notes"] == []
    multi = {"sheets": [{"name": "A", "cells": {"0,0": {"value": "Name"}}},
                        {"name": "B", "cells": {"0,1": {"value": "Date"}, "0,2": {"value": "Item"}, "0,3": {"value": "Amount"}, "14,0": {"value": "Total"}}}]}
    (n,) = client.post("/api/templates/shape", headers=auth["acme"], json={"grid": multi}).json()["notes"]
    assert (n["sheet"], n["row"]) == (1, 0)


def test_a_label_filled_below_it_is_not_called_unfilled(client, auth):
    g = {"cells": {"0,0": {"value": "Payer"}, "0,1": {"value": "Payer number"}, "2,0": {"value": "Total"}}, "structureOnly": True,
         "fill": {"1,0": "0,0", "1,1": "0,1", "2,1": "2,0"}}
    d = client.post("/api/templates/shape", headers=auth["acme"], json={"grid": g}).json()
    assert d["coverage"]["orphan_count"] == 0 and d["notes"] == []
