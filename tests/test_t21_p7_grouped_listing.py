"""RUN T21 phase 7 item 1: a listing printed in GROUPS (a one-cell head line,
records, a closing label line after each record, a blank line) is ONE table in
the imported template, and its group lines are neither records nor kept.
Properties over invented workbooks; no document's values."""
from __future__ import annotations

import datetime as dt

from tests.harness import bootstrap as bs  # noqa: F401

from app.services.template_import import import_file  # noqa: E402
from tests.test_t16_template_import import _bytes, _new  # noqa: E402

HEADS = ["REF", "ORDER", "DATE", "RUN", "NUMBER", "NET", "PAID", "DUE"]


def grouped(groups=3, per=2, close="CLOSED ON:"):
    rows = [["LISTING"], [], HEADS]
    n = 0
    for g in range(groups):
        rows.append([f"{1000 + g} GROUP {chr(65 + g)}"])
        for _ in range(per):
            n += 1
            rows.append([str(5000 + n), str(26000000 + n), dt.date(2026, 5, n), "R0626", str(900000 + n),
                         10.0 * n, 10.0 * n, dt.date(2026, 6, n)])
            rows.append([close, dt.date(2026, 6, 24)])
        rows.append([])
    wb, _ws = _new(rows, [3])
    return wb


def _tables(out):
    return [x for x in out["grid"].get("regions") or [] if x.get("type") == "table"]


def test_a_listing_in_groups_is_one_table():
    out = import_file("grouped.xlsx", _bytes(grouped()))
    (reg,) = _tables(out)
    cells = out["grid"]["cells"]
    assert [cells.get(f"{reg['r1']},{c}", {}).get("value") for c in range(reg["c1"], reg["c2"] + 1)][:len(HEADS)] == HEADS
    typed = " | ".join(str(c.get("value") or "") for c in cells.values())
    assert "GROUP" not in typed and "5001" not in typed


def test_the_group_rule_is_what_joins_the_groups(monkeypatch):
    from app.services import template_structure as ts
    monkeypatch.setattr(ts.Structure, "_groups_go_on", lambda *a: None)
    out = import_file("grouped.xlsx", _bytes(grouped()))
    assert not _tables(out)          # without it the listing was no table (T20's fault)


def test_one_group_alone_still_ends_at_its_label_line():
    # a single record then a label line and nothing like a record after it:
    # no listing goes on, nothing is joined to a table
    out = import_file("one.xlsx", _bytes(grouped(groups=1, per=1)))
    assert len(_tables(out)) <= 1


def test_a_label_line_followed_by_other_rows_ends_the_table():
    rows = [["LISTING"], [], HEADS]
    for n in range(1, 5):
        rows.append([str(5000 + n), str(26000000 + n), dt.date(2026, 5, n), "R0626", str(900000 + n),
                     10.0 * n, 10.0 * n, dt.date(2026, 6, n)])
    rows += [["Prepared by:", "J. Smith"], [], ["Approved:", "Yes"], ["Note:", "none"]]
    out = import_file("ends.xlsx", _bytes(_new(rows, [3])[0]))
    (reg,) = _tables(out)
    labels = [c.get("value") for k, c in out["grid"]["cells"].items() if int(k.split(",")[0]) > reg["r2"]]
    assert "Prepared by:" in labels
