"""RUN T21 Phase 7 item 2: a TEMPLATE job with several documents, and the
`sheets` switch, through the real upload route, the real job thread and the
real download route (no browser). T19 built the switch; nothing ran it on a
job extracted with a template.

Asserted on what the user downloads:
  * three documents, one template, ONE job -> three results, each once;
  * the template download, `sheets=combined` (the default): one sheet of
    blocks, and each document's block equals that document's own one-document
    download cell for cell (golden_diff.block_diff);
  * `sheets=per_document`: one sheet per document, each equal to the
    document's own one-document download;
  * nothing is extracted twice: no download asks the model anything (the
    replay cache's counters do not move), and the job asked nothing live;
  * RULE A for a one-document job: the switch changes nothing - the default,
    `combined` and `per_document` downloads are the same workbook;
  * the organized layouts (regular, as printed) answer both switches the same
    way: one sheet of blocks, or one sheet per document.

The register case (a template of one table: documents are rows, never blocks)
is proved at the builder in tests/test_t19_blocks.py; no register template has
recorded model answers, and a live run would cost money.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

# Replays recorded model answers (tests/conftest.py: under
# DOCAGENT_REPLAY_ENV=skip a ReplayEnvironmentError becomes a named skip).
pytestmark = pytest.mark.replay

from tests.http.test_batch_end_to_end import (  # noqa: E402
    _await_job, _results_for, _upload, _worker_env, bank_template,  # noqa: F401
)

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import golden_diff  # noqa: E402

STEMS = ["STMT-2024-01", "STMT-2024-02", "STMT-2024-03"]
NOT_CONTENT = ("Legend", "Layout check", "Format notes", "Categories", "Anomalies", "Charts")


def _content(wb):
    return [ws for ws in wb.worksheets if ws.title not in NOT_CONTENT]


def _get(client, auth, job_id, query=""):
    import openpyxl
    r = client.get(f"/api/jobs/{job_id}/export{query}", headers=auth["acme"])
    assert r.status_code == 200, r.text[:400]
    return r.content, openpyxl.load_workbook(io.BytesIO(r.content))


def _placements(wb):
    """The Layout check's `Where each document is` rows: name -> (sheet, first)."""
    ws = wb["Layout check"]
    out, on = {}, False
    for row in ws.iter_rows(values_only=True):
        if row and row[0] == "Document" and row[1] == "Sheet":
            on = True
            continue
        if on and row and row[0] and isinstance(row[2], int):
            out[row[0]] = (row[1], row[2])
    return out


@pytest.fixture(scope="module")
def jobs(client, auth, bank_template, _worker_env):
    cache = _worker_env
    before = dict(cache.stats)
    three = _upload(client, auth, STEMS, template_id=bank_template.id)
    job3 = _await_job(client, auth, three["job_id"])
    after3 = dict(cache.stats)
    singles = {}
    for s in STEMS:
        one = _upload(client, auth, [s], template_id=bank_template.id)
        singles[s] = _await_job(client, auth, one["job_id"])
    after1 = dict(cache.stats)
    return {"three": job3, "singles": singles, "cache": cache,
            "stats": (before, after3, after1)}


def test_three_documents_come_back_once_each(jobs, client, auth):
    job = jobs["three"]
    assert job["status"] == "completed", job
    docs = _results_for(client, auth, job["id"], STEMS)
    assert sorted(d["filename"] for d in docs) == sorted(f"{s}.pdf" for s in STEMS)


def _answered(stats) -> int:
    """Every recorded answer served, by exact key OR by alias. A runner that
    renders page images differently from the recording machine (CI) serves
    native-text requests by alias, which LLMCache counts in `alias_hits`, not
    `hits`; counting `hits` alone read (0, 0) there although every request was
    answered (fix/ci-red item 1, reproduced locally with
    DOCAGENT_REPLAY_ALIAS_ONLY=1). Live calls and misses are still asserted
    unmoved, so nothing is answered without a recording."""
    return stats["hits"] + stats.get("alias_hits", 0)


def test_the_job_asked_no_live_question_and_missed_none(jobs):
    before, after3, after1 = jobs["stats"]
    assert after1["live"] == before["live"] and after1["misses"] == before["misses"]
    asked3 = _answered(after3) - _answered(before)
    asked1 = _answered(after1) - _answered(after3)
    # the three documents of one job ask exactly what the three jobs of one
    # document ask: no document is extracted twice, none skipped
    assert asked3 == asked1 > 0, (asked3, asked1)


def test_combined_is_one_sheet_of_blocks_each_its_own_download(jobs, client, auth):
    _b, wb = _get(client, auth, jobs["three"]["id"])
    _b2, wb2 = _get(client, auth, jobs["three"]["id"], "?sheets=combined")
    assert golden_diff.diff(golden_diff.load(io.BytesIO(_b)), golden_diff.load(io.BytesIO(_b2))) == []
    assert len(_content(wb)) == 1, [ws.title for ws in wb.worksheets]
    where = _placements(wb)
    assert sorted(where) == sorted(f"{s}.pdf" for s in STEMS)
    for s in STEMS:
        _o, own = _get(client, auth, jobs["singles"][s]["id"])
        sheet, first = where[f"{s}.pdf"]
        assert golden_diff.block_diff(_content(own)[0], wb[sheet], first) == [], s


def test_per_document_is_one_sheet_each_equal_to_its_own_download(jobs, client, auth):
    _b, wb = _get(client, auth, jobs["three"]["id"], "?sheets=per_document")
    sheets = _content(wb)
    assert len(sheets) == 3, [ws.title for ws in wb.worksheets]
    where = _placements(wb)
    for s in STEMS:
        _o, own = _get(client, auth, jobs["singles"][s]["id"])
        sheet, first = where[f"{s}.pdf"]
        assert first == 1
        mine = golden_diff.sheet(wb[sheet])
        theirs = golden_diff.sheet(_content(own)[0])
        assert mine["cells"] == theirs["cells"], s
        assert mine["layout"]["merged"] == theirs["layout"]["merged"], s


def test_a_one_document_job_is_the_same_whatever_the_switch(jobs, client, auth):
    """RULE A: the switch never touches a one-document template download."""
    jid = jobs["singles"][STEMS[0]]["id"]
    books = [golden_diff.load(io.BytesIO(_get(client, auth, jid, q)[0]))
             for q in ("", "?sheets=combined", "?sheets=per_document")]
    assert golden_diff.diff(books[0], books[1]) == []
    assert golden_diff.diff(books[0], books[2]) == []
    assert "Layout check" not in books[0]["order"]


def test_downloads_ask_the_model_nothing(jobs, client, auth):
    cache = jobs["cache"]
    seen = dict(cache.stats)
    jid = jobs["three"]["id"]
    for layout in ("template", "regular", "as_printed"):
        for sheets in ("combined", "per_document"):
            _get(client, auth, jid, f"?layout={layout}&sheets={sheets}")
    assert cache.stats == seen


@pytest.mark.parametrize("layout", ["regular", "as_printed"])
def test_the_organized_layouts_answer_the_switch(jobs, client, auth, layout):
    jid = jobs["three"]["id"]
    _b, one = _get(client, auth, jid, f"?layout={layout}&sheets=combined")
    _b, each = _get(client, auth, jid, f"?layout={layout}&sheets=per_document")
    assert len(_content(one)) == 1, one.sheetnames
    assert len(_content(each)) == 3, each.sheetnames
