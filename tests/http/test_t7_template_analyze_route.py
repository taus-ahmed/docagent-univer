"""RUN T7 Stage 6: POST /api/templates/analyze - roles, regions and problems
for a posted grid (single or multi-sheet); nothing stored is read."""
from tests.harness import bootstrap as bs

bs.bootstrap()

GRID = {"cells": {"0,0": {"value": "Invoice No"}, "1,0": {"value": "Total"},
                  "3,0": {"value": "Date"}, "3,1": {"value": "Item"}, "3,2": {"value": "Amount"}},
        "colWidths": [], "merges": {}, "repeatRows": []}


def test_analyze_names_roles_and_regions(client, auth):
    r = client.post("/api/templates/analyze", json={"grid": GRID}, headers=auth["acme2"])
    assert r.status_code == 200, r.text
    a = r.json()
    assert a["cells"]["0,1"]["role"] == "slot" and a["cells"]["3,0"]["role"] == "table_header"
    assert {x["type"] for x in a["regions"]} == {"table", "form"}
    assert all(x["reason"] for x in a["regions"])


def test_analyze_answers_per_sheet(client, auth):
    g = {"sheets": [dict(GRID, name="One"), dict(GRID, name="Two")]}
    r = client.post("/api/templates/analyze", json={"grid": g}, headers=auth["acme2"])
    assert r.status_code == 200 and [s["name"] for s in r.json()["sheets"]] == ["One", "Two"]


def test_analyze_refuses_what_is_not_a_grid(client, auth):
    r = client.post("/api/templates/analyze", json={"grid": {"nope": 1}}, headers=auth["acme2"])
    assert r.status_code == 422


def test_analyze_needs_a_sign_in(client):
    assert client.post("/api/templates/analyze", json={"grid": GRID}).status_code in (401, 403)


def test_a_multi_sheet_template_is_saved_and_read_back(client, auth):
    import json
    g = {"sheets": [dict(GRID, name="One"), dict(GRID, name="Two")]}
    r = client.post("/api/templates", headers=auth["acme"],
                    json={"name": "t7 multi", "description": json.dumps(g), "columns": []})
    assert r.status_code == 201, r.text
    assert json.loads(r.json()["description"])["sheets"][1]["name"] == "Two"
    assert r.json()["shape"]["field_slots"] or r.json()["shape"]["repeat_bands"]
    r = client.post("/api/templates", headers=auth["acme"],
                    json={"name": "t16 none", "description": json.dumps({"sheets": []}), "columns": []})
    assert r.status_code == 422
