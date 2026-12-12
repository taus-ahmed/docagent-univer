"""RUN T21 phase 7 item 1 (run 66): two template-import classes and one checker
correction. Properties over invented workbooks; no document's values.

  - titles over label/value PANELS side by side are no table: the records'
    figures stand only in columns no heading stands over;
  - a heading printed over TWO lines whose words stand in different columns is
    ONE table, each column named by the words over it (or one step beside it);
  - the import checker counts a name joined from two printed cells as printed.
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

from tests.harness import bootstrap as bs  # noqa: F401

from app.services.template_import import import_file  # noqa: E402
from tests.test_t16_template_import import _bytes, _new  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from t19_import_check import printed_name  # noqa: E402


def _tables(out):
    return [x for x in out["grid"].get("regions") or [] if x.get("type") == "table"]


def panels():
    rows = [["STATEMENT"], [],
            ["Left Panel", None, "Right Panel"],
            ["Opening", 482.42, "Closing", 1392.71],
            ["Paid", -350.42, "Due", 25.0],
            ["Bought", 1258.56, "Limit", 5000.0],
            ["Fees", 0.0]]
    return _new(rows, [3])[0]


def test_titles_over_label_value_panels_are_no_table():
    out = import_file("panels.xlsx", _bytes(panels()))
    cells = out["grid"]["cells"]
    for reg in _tables(out):
        head = {cells.get(f"{reg['r1']},{c}", {}).get("value") for c in range(reg["c1"], reg["c2"] + 1)}
        assert "Left Panel" not in head and "Right Panel" not in head


def test_a_real_table_with_figures_under_its_headings_stays():
    rows = [["LIST"], [], ["Date", "Item", "Amount", "Total"],
            [dt.date(2026, 1, 2), "Bolts", 4.5, 9.0], [dt.date(2026, 1, 3), "Nuts", 2.25, 4.5],
            [dt.date(2026, 1, 4), "Pins", 1.0, 2.0]]
    out = import_file("real.xlsx", _bytes(_new(rows, [3])[0]))
    assert len(_tables(out)) == 1


def two_lines():
    rows = [["CHARGES"], [],
            [None, None, None, "Yearly", None, "Number of", None, "Base Amount", "Charge"],
            ["Day", None, "Rate Paid"],
            [dt.date(2026, 7, 1), None, 0.18, None, None, 21, 926.18, None, 9.59],
            [dt.date(2026, 7, 22), None, 0.18, None, None, 10, 913.01, None, 4.5],
            [None, None, None, "Total:", None, 31, None, None, 14.09]]
    return _new(rows, [3, 4])[0]


def test_a_heading_over_two_lines_is_one_table_with_its_words():
    out = import_file("two.xlsx", _bytes(two_lines()))
    (reg,) = _tables(out)
    assert reg.get("headRows") == 2 and reg.get("recordRows") == 1
    assert sorted(reg["heads"].values()) == sorted(["Day", "Yearly Rate Paid", "Number of", "Base Amount", "Charge"])
    typed = " | ".join(str(c.get("value") or "") for c in out["grid"]["cells"].values())
    assert "926.18" not in typed and "Yearly" in typed and "Rate Paid" in typed


def test_a_word_beside_two_headed_columns_leaves_no_table():
    # `Base Amount` stands between two record columns, neither headed on its
    # line: nothing says which it names, so no two-line table is made
    rows = [["CHARGES"], [],
            [None, None, None, "Yearly", None, "Base Amount", None, None],
            ["Day", None, "Rate Paid", None, None, None, None, "Charge"],
            [dt.date(2026, 7, 1), None, 0.18, None, 21, None, 926.18, 9.59],
            [dt.date(2026, 7, 22), None, 0.18, None, 10, None, 913.01, 4.5]]
    out = import_file("amb.xlsx", _bytes(_new(rows, [3, 4])[0]))
    assert not any(reg.get("headRows") == 2 for reg in _tables(out))


def test_checker_takes_a_name_joined_from_two_printed_cells():
    texts = {"annual", "percentage rate", "# of\ndays", "balance"}
    assert printed_name("Annual Percentage Rate", texts)
    assert printed_name("# of Days", texts)
    assert not printed_name("Annual Balance Rate", texts)
    assert not printed_name("Daily Rate", texts)
