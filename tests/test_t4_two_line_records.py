"""T4 item 4: two-line record detection and merge (synthetic).

Each test calls _merge_two_line_records directly with hand-constructed cell
lists so there is no dependence on PDF parsing or the LLM.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import structure_engine as SE  # noqa: E402


def _mk(row, col, text, bold=False, nf=""):
    return {"row": row, "col": col, "text": text, "value": text,
            "bold": bold, "kind": "text", "number_format": nf, "role": "value"}


def _pair(r, desc, amt, date, bal):
    """One (line1, line2) transaction pair starting at row r."""
    return [
        _mk(r,     0, desc, bold=True),
        _mk(r,     1, amt,  bold=True,  nf='"£"#,##0.00'),
        _mk(r + 1, 0, date, bold=False, nf="mm/dd/yyyy"),
        _mk(r + 1, 1, bal,  bold=False, nf='"£"#,##0.00'),
    ]


# ── test 1: 3 pairs → 4-column table ─────────────────────────────────────────

def test_three_pairs_become_a_four_column_table():
    """Three consecutive (line1, line2) pairs must be fused into a single
    four-column table with one header row and three data rows."""
    cells = (_pair(0, "Alpha charge",  "+£10.00", "01 Jan 2026", "£110.00")
           + _pair(3, "Beta charge",   "-£5.00",  "02 Jan 2026", "£105.00")
           + _pair(6, "Gamma credit",  "+£20.00", "03 Jan 2026", "£125.00"))

    out = SE._merge_two_line_records(cells)

    headers = sorted([c for c in out if c.get("kind") == "header"],
                     key=lambda c: c["col"])
    assert [h["text"] for h in headers] == ["Description", "Amount", "Date", "Balance"]

    values = [c for c in out if c.get("role") == "value"]
    assert len(values) == 12  # 3 rows × 4 columns

    # first data row placed directly after the header row
    r0 = headers[0]["row"] + 1
    row_texts = {c["col"]: c["text"] for c in values if c["row"] == r0}
    assert row_texts[0] == "Alpha charge"
    assert row_texts[2] == "01 Jan 2026"


# ── test 2: 2 pairs → no merge ────────────────────────────────────────────────

def test_run_of_two_pairs_is_not_merged():
    """A run of only two pairs falls below the ≥3 threshold: cells unchanged."""
    cells = (_pair(0, "Alpha charge", "+£10.00", "01 Jan 2026", "£110.00")
           + _pair(3, "Beta charge",  "-£5.00",  "02 Jan 2026", "£105.00"))
    out = SE._merge_two_line_records(cells)
    assert out == cells  # list returned unchanged


# ── test 3: decoration between pairs ─────────────────────────────────────────

def test_single_cell_decoration_between_pairs_does_not_break_run():
    """A single-cell decoration row (e.g. a watermark letter) between two
    pairs must not split the run, and the decoration itself must be excluded
    from the output."""
    # Pair 1 at rows 0,1; pair 2 at rows 3,4; decoration at row 5; pair 3 at rows 6,7.
    # Gap from pair 2 line2 (row 4) to pair 3 line1 (row 6) is 2: within threshold.
    cells = (_pair(0, "P1 description", "+£10.00", "01 Jan 2026", "£110.00")
           + _pair(3, "P2 description", "+£20.00", "02 Jan 2026", "£130.00")
           + [_mk(5, 0, "SAMPLE", bold=True)]   # decoration — not a valid pair line
           + _pair(6, "P3 description", "+£30.00", "03 Jan 2026", "£160.00"))

    out = SE._merge_two_line_records(cells)

    headers = [c for c in out if c.get("kind") == "header"]
    values  = [c for c in out if c.get("role") == "value"]

    assert len(headers) == 4, "expected a merged 4-column table"
    assert len(values) == 12  # 3 rows × 4 columns
    assert not any(c["text"] == "SAMPLE" for c in out), "decoration must be excluded"
