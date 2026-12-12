"""RUN T21 Phase 7 item 1, run 72 (template import only).

A statement prints the SAME heading line over every section
(`Description | Previous Year | Current Year`). Over a section of ONE record
and its total, that line was read as headings DOWN THE SIDE (a transposed
table headed `Description` only, whose first "record" was `Previous Year`),
or, with that gone, `Previous Year` was emptied as the value of
`Description`. A word line printed whole 3+ times is a heading: never
headings down the side, every word kept."""
from __future__ import annotations

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT / "tools"):
    sys.path.insert(0, str(p))

import openpyxl  # noqa: E402
from openpyxl.styles import Font, PatternFill  # noqa: E402

import app.services.paths  # noqa: E402,F401
import app.services.template_structure as TS  # noqa: E402
from app.services.template_import import import_file  # noqa: E402
from template_sheets import sheets_of  # noqa: E402

HEAD = ["Description", "Previous Year", "Current Year"]
ROWS = [["Current assets:"], HEAD, ["Cash", 100.0, 120.0], ["Receivables", 40.0, 55.0], ["Total current assets", 140.0, 175.0],
        [],
        ["Other assets:"], HEAD, ["Goodwill", 10.0, 10.0], ["Total other assets", 10.0, 10.0],
        [],
        ["Current liabilities:"], HEAD, ["Payables", 30.0, 35.0], ["Accrued", 5.0, 6.0], ["Total current liabilities", 35.0, 41.0]]


def _grid(rows):
    """The rows as one of DocAgent's own downloads (a Legend sheet, the file's
    name in a bold filled strip over the document), as 255's statement is."""
    wb = openpyxl.Workbook()
    ws = wb.active
    strip = ws.cell(row=1, column=1, value="statement.pdf")
    strip.font = Font(bold=True)
    strip.fill = PatternFill("solid", fgColor="4F46E5")
    for r, vals in enumerate(rows, start=2):
        for c, v in enumerate(vals, start=1):
            ws.cell(row=r, column=c, value=v)
    wb.create_sheet("Legend").cell(row=1, column=1, value="Legend")
    buf = io.BytesIO()
    wb.save(buf)
    got = import_file("statement.xlsx", buf.getvalue())
    return [g for _n, g in sheets_of(got["grid"])][0]


def _texts(g):
    return {tuple(map(int, k.split(","))): str(c.get("value") or "").strip() for k, c in g["cells"].items()
            if str(c.get("value") or "").strip()}


def test_heading_printed_again_is_no_side_heading_and_keeps_its_words():
    g = _grid(ROWS)
    assert not [x for x in g.get("regions") or [] if x["orientation"] == "columns"]
    t = _texts(g)
    heads = [r for (r, c), v in t.items() if c == 0 and v == "Description"]
    assert len(heads) == 3
    for r in heads:                         # every copy of the heading keeps all three words
        assert t.get((r, 1)) == "Previous Year" and t.get((r, 2)) == "Current Year"
    assert "Goodwill" in t.values()


def test_rule_off_is_the_old_reading():
    TS.TURNED_AGAIN = False
    try:
        g = _grid(ROWS)
    finally:
        TS.TURNED_AGAIN = True
    t = _texts(g)
    lost = [r for (r, c), v in t.items() if c == 0 and v == "Description" and t.get((r, 1)) != "Previous Year"]
    assert lost                              # the one-record section lost `Previous Year`


def test_a_line_printed_twice_only_is_not_taken():
    rows = ROWS[:12]                         # the heading line twice: the rule needs three
    TS.TURNED_AGAIN = False
    try:
        old = _texts(_grid(rows))
    finally:
        TS.TURNED_AGAIN = True
    assert _texts(_grid(rows)) == old
