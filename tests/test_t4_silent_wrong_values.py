"""T4 item 7: column-sum check on labeled total rows.

Three tests covering:
1. A total row whose value is <10% of the computed sum generates a flag.
2. A total row whose value is a small but >10% difference (rounding) is not flagged.
3. A total row whose value EQUALS the sum (correct document) is not flagged.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import structure_engine as S  # noqa: E402


def _make_region(rows, labels):
    """Minimal region dict with _rows and _labels."""
    return {"_rows": rows, "_labels": labels, "_n": len(labels)}


def _ws(text):
    """Single-word list for a cell."""
    return [{"text": text}]


def _row(*cells):
    """Dict of int_index -> word_list; None entries are skipped."""
    return {i: _ws(str(v)) for i, v in enumerate(cells) if v is not None}


class _FakePage:
    """Minimal page substitute for arithmetic()."""
    def __init__(self):
        self.page = 1

    def __getitem__(self, k):
        return 1 if k == "page" else None

    def get(self, k, d=None):
        return 1 if k == "page" else d


# ── test 1: total < 10% of sum → flagged ─────────────────────────────────────

def test_total_far_below_sum_is_flagged():
    """'Total Deduction: 12' when the deduction rows sum to 712 — the printed
    total is 1.7% of the sum and must generate an arithmetic flag."""
    rows = [
        _row("Medicare",        None, "$320"),
        _row("Social Security", None, "$120"),
        _row("Federal Tax",     None, "$96"),
        _row("UtahTax",         None, "$80"),
        _row("Other",           None, "$96"),
        _row("Total Deduction:", None, "12"),    # should be 712
    ]
    region = _make_region(rows, ["", "Current", "YTD"])
    page = _FakePage()
    flags = S.arithmetic(page, region)
    matching = [f for f in flags if "12" in f and "712" in f]
    assert matching, (
        f"expected a flag about 12 vs 712; got flags={flags}"
    )


# ── test 2: total close to sum (rounding) → not flagged ──────────────────────

def test_total_within_10_percent_is_not_flagged():
    """A total that is 95% of the sum (rounding difference) must not be flagged."""
    rows = [
        _row("Line 1", None, "100.00"),
        _row("Line 2", None, "100.00"),
        _row("Total", None, "195.00"),    # 2% short of 200; > 10% of 200
    ]
    region = _make_region(rows, ["", "Desc", "Amount"])
    page = _FakePage()
    flags = [f for f in S.arithmetic(page, region)
             if "does not match computed sum" in f]
    assert not flags, f"unexpected flag for a close total: {flags}"


# ── test 3: total equals sum → not flagged ───────────────────────────────────

def test_correct_total_is_not_flagged():
    """A total that equals the sum of the rows above is not flagged."""
    rows = [
        _row("Line 1", None, "100.00"),
        _row("Line 2", None, "200.00"),
        _row("Total", None, "300.00"),    # exactly equals 100+200
    ]
    region = _make_region(rows, ["", "Desc", "Amount"])
    page = _FakePage()
    flags = [f for f in S.arithmetic(page, region)
             if "does not match computed sum" in f]
    assert not flags, f"unexpected flag for a correct total: {flags}"
