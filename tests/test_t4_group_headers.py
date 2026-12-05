"""T4 item 5: group tables get header cells at col 0 ("#") and col 1 ("Name").

Three tests cover the header property, the zero-empty-group-rows property,
and cross-page group inheritance for an orphaned group at a page boundary.
All are synthetic (no model, no live PDFs).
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


def _right(x_right, y, text, size=10):
    return (x_right - 0.556 * size * len(text), y, text)


def _lay(tmp_path, pages, name="d.pdf"):
    doc = P.read_document(t1_pdf.make(tmp_path / name, pages))
    return S.layout_document(doc), doc


# ── test 1: group columns get NO invented headers (RUN T8) ─────────────────────────

def test_group_table_header_row_has_id_and_name_columns(tmp_path):
    """When a table has group lines (vendor # + name) the first header row
    must include '#' at col 0 and 'Name' at col 1 in addition to the
    normal column headers."""
    items = [(40, 720, "INVOICE"), (120, 720, "DATE"), (220, 720, "AMOUNT")]
    # three vendors, each with one invoice row
    for vi, (vendor_id, vendor_name, inv, date, amt) in enumerate([
        ("10001", "ALPHA SUPPLY CO", "INV-001", "01/02/2026", "250.00"),
        ("10002", "BETA SERVICES INC", "INV-002", "01/05/2026", "120.00"),
        ("10003", "GAMMA PARTS LTD", "INV-003", "01/08/2026", "75.00"),
    ]):
        y = 706 - vi * 28
        # group line: vendor id + name on one line, wide apart (group geometry)
        items.append((40, y, vendor_id))
        items.append((120, y, vendor_name))
        y -= 14
        items += [(40, y, inv), (120, y, date), _right(250, y, amt)]
    lay, _ = _lay(tmp_path, [items])
    cells = lay["pages"][0]
    headers = {c["col"]: c["text"] for c in cells if c.get("kind") == "header"}
    # RUN T8 (stage 3) kept the group columns' heading cells empty; RUN T15
    # L10 (owner) reverses it: every data column gets a header, one derived
    # from the content where none is printed (`ID`, `Name`), marked derived
    # and listed on the Layout check; the printed headings head their own
    # columns after them
    assert headers.get(0) == "ID" and headers.get(1) == "Name", headers
    derived = [c for c in cells if c.get("kind") == "header" and c.get("_derived_header")]
    assert sorted(c["text"] for c in derived) == ["ID", "Name"], derived
    assert any("header added" in f for f in lay.get("flags") or []), lay.get("flags")
    assert {"INVOICE", "DATE", "AMOUNT"} <= set(headers.values()), headers
    assert min(c for c, t in headers.items() if t == "INVOICE") >= 2


# ── test 2: 0 empty group rows ────────────────────────────────────────────────

def test_no_empty_group_rows_in_vendor_table(tmp_path):
    """Every row that carries group cells (vendor # and name) must also
    carry at least one value cell.  Orphaned group rows with zero values
    must not appear in the output."""
    items = [(40, 720, "INVOICE"), (120, 720, "DATE"), (220, 720, "AMOUNT")]
    # four vendors, each with one invoice row; last vendor is at the
    # bottom of the page (a potential edge case for T3 S4a)
    for vi, (vendor_id, vendor_name, inv, date, amt) in enumerate([
        ("10001", "ALPHA SUPPLY CO", "INV-001", "01/02/2026", "250.00"),
        ("10002", "BETA SERVICES INC", "INV-002", "01/05/2026", "120.00"),
        ("10003", "GAMMA PARTS LTD", "INV-003", "01/08/2026", "75.00"),
        ("10004", "DELTA CORP", "INV-004", "01/10/2026", "90.00"),
    ]):
        y = 706 - vi * 28
        items.append((40, y, vendor_id))
        items.append((120, y, vendor_name))
        y -= 14
        items += [(40, y, inv), (120, y, date), _right(250, y, amt)]
    lay, _ = _lay(tmp_path, [items])
    cells = lay["pages"][0]
    rows = {}
    for c in cells:
        rows.setdefault(c["row"], []).append(c)
    empty_group_rows = [
        r for r, cs in rows.items()
        if any(c.get("role") == "group" for c in cs)
        and not any(c.get("role") == "value" for c in cs)
    ]
    assert empty_group_rows == [], (
        f"unexpected empty group rows at rows {empty_group_rows}"
    )


# ── test 3: cross-page group inheritance ─────────────────────────────────────

def test_group_at_page_boundary_carries_to_next_page(tmp_path):
    """A vendor whose group header falls at the end of page 1 (no invoice on
    that page) must have their invoice on page 2 attributed to them: the row
    on page 2 must carry group cells at col 0 and col 1."""
    # page 1: two vendors with invoices, then vendor C group at the bottom
    p1 = [(40, 760, "INVOICE"), (120, 760, "DATE"), (220, 760, "AMOUNT")]
    p1 += [(40, 746, "10001"), (120, 746, "VENDOR A")]
    p1 += [(40, 732, "INV-001"), (120, 732, "01/02/2026"), _right(250, 732, "100.00")]
    p1 += [(40, 718, "10002"), (120, 718, "VENDOR B")]
    p1 += [(40, 704, "INV-002"), (120, 704, "01/03/2026"), _right(250, 704, "200.00")]
    # Vendor C header at the very bottom of page 1 — no invoice here
    p1 += [(40, 690, "10003"), (120, 690, "VENDOR C")]

    # page 2: invoice for vendor C (before any new group header)
    p2 = [(40, 760, "INVOICE"), (120, 760, "DATE"), (220, 760, "AMOUNT")]
    p2 += [(40, 746, "INV-003"), (120, 746, "01/05/2026"), _right(250, 746, "300.00")]
    p2 += [(40, 732, "10004"), (120, 732, "VENDOR D")]
    p2 += [(40, 718, "INV-004"), (120, 718, "01/06/2026"), _right(250, 718, "400.00")]

    lay, _ = _lay(tmp_path, [p1, p2], name="pages.pdf")

    p2_cells = lay["pages"][1]
    rows = {}
    for c in p2_cells:
        rows.setdefault(c["row"], []).append(c)

    # The first row of page 2 should belong to Vendor C
    first_row_num = min(r for r, cs in rows.items()
                        if any(c.get("role") == "value" for c in cs))
    first_row = rows[first_row_num]
    group_texts = [c["text"] for c in first_row if c.get("role") == "group"]
    # Vendor C's id or name must appear alongside the first invoice
    assert any("10003" in t or "VENDOR C" in t for t in group_texts), (
        f"expected Vendor C group cells on page 2 first row; got {group_texts}"
    )
