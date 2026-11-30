"""T4 item 6: fill-in worksheet pages are skipped by layout_document.

Three tests:
1. A page whose lines are mostly underscores is excluded ("fill-in worksheet").
2. A normal data page (no underscores) is not excluded.
3. Two fill-in blank lines is below the threshold (≥3 required) — not excluded.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import perception as P      # noqa: E402
import structure_engine as S  # noqa: E402
from tests import t1_pdf     # noqa: E402


def _lay(tmp_path, pages, name="d.pdf"):
    doc = P.read_document(t1_pdf.make(tmp_path / name, pages))
    return S.layout_document(doc), doc


# ── test 1: fill-in page excluded ────────────────────────────────────────────

def test_fill_in_worksheet_page_is_skipped(tmp_path):
    """A page whose lines are mostly underscores (fill-in blanks) must not
    appear in layout_document output — it is skipped with a reason."""
    # Page 1: a real data page with a table
    p1 = [(40, 760, "Date"), (120, 760, "Amount")]
    for i in range(5):
        p1 += [(40, 746 - i * 14, f"01/0{i+1}/2026"),
               (120, 746 - i * 14, f"{(i+1)*100}.00")]

    # Page 2: a reconciliation worksheet — 5 fill-in lines (40%+ underscores)
    p2 = [
        (40, 760, "Account Reconciliation Form"),
        (40, 746, "A. Ending balance on statement $ ____________________"),
        (40, 732, "B. Deposits not shown $ ____________________"),
        (40, 718, "C. Total $ ____________________"),
        (40, 704, "Check #   $ _____________ Check #   $ _____________"),
        (40, 690, "_______ $ _____________  _______ $ _____________"),
    ]

    lay, _ = _lay(tmp_path, [p1, p2], name="reconciliation.pdf")

    # RUN T8 (stage 2, owner rule): the worksheet BLOCK is left out and
    # listed line by line with its reason (was: the whole page skipped)
    assert len(lay["pages"]) == 1, (
        f"expected 1 page (worksheet left out); got {len(lay['pages'])}")
    assert not any("_" in str(c["text"]) for page in lay["pages"] for c in page)
    listed = [e for e in lay["excluded"] if "fill-in worksheet" in str(e.get("reason"))]
    assert len(listed) == 6, lay["excluded"]


# ── test 2: data page not excluded ───────────────────────────────────────────

def test_normal_data_page_is_not_skipped(tmp_path):
    """A page with no fill-in blanks must appear normally in the output."""
    p1 = [(40, 760, "Date"), (120, 760, "Amount")]
    for i in range(5):
        p1 += [(40, 746 - i * 14, f"01/0{i+1}/2026"),
               (120, 746 - i * 14, f"{(i+1)*100}.00")]

    lay, _ = _lay(tmp_path, [p1])

    assert len(lay["pages"]) == 1, f"expected 1 page; got {len(lay['pages'])}"
    assert not any("fill-in" in s for s in lay.get("skipped", [])), (
        f"unexpected fill-in skip on data page: {lay.get('skipped')}")


# ── test 3: two fill-in lines not enough ─────────────────────────────────────

def test_two_fill_in_lines_below_threshold_not_skipped(tmp_path):
    """Two fill-in lines is below the ≥3 threshold: the page must not be skipped."""
    p1 = [
        (40, 760, "Date"), (120, 760, "Amount"),
        (40, 746, "07/01/2026"), (120, 746, "100.00"),
        (40, 732, "Name: ________________________"),   # 1 fill-in line
        (40, 718, "Signature: __________________"),   # 2 fill-in lines
        (40, 704, "07/02/2026"), (120, 704, "200.00"),
    ]

    lay, _ = _lay(tmp_path, [p1])

    assert len(lay["pages"]) == 1, (
        f"expected page not skipped with only 2 blank lines; got {len(lay['pages'])}")
    assert not any("fill-in" in s for s in lay.get("skipped", [])), (
        f"unexpected skip with only 2 blank lines: {lay.get('skipped')}")
