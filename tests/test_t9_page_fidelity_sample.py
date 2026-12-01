"""RUN T9 (stage 3.9): the page-fidelity check on a fixed sample of 20
committed corpus PDFs; no document may get worse than the recorded
baseline (tests/fixtures/t9_fidelity_baseline.json, written by
`python -m tests.test_t9_page_fidelity_sample` from the RUN T9 code)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "tests" / "fixtures" / "t9_fidelity_baseline.json"
SAMPLE = sorted(p.name for p in (ROOT / "tests" / "test_pdfs").glob("*.pdf"))[:20]


def _measure(name):
    sys.path.insert(0, str(ROOT / "tools"))
    import openpyxl
    import as_printed as AP
    import page_fidelity as PF
    import perception as P
    from app.services.excel_as_printed import write_as_printed
    perc = P.read_document(ROOT / "tests" / "test_pdfs" / name)
    ld = AP.build(perc, "x")
    wb = openpyxl.Workbook()
    write_as_printed(wb.active, ld)
    r = PF.check(perc, ld, wb.active)
    return {k: r[k] for k in PF.CHECKS + ("total",)}


@pytest.mark.parametrize("name", SAMPLE)
def test_no_document_gets_less_faithful(name):
    base = json.loads(BASE.read_text(encoding="utf-8"))
    if name not in base:
        pytest.skip("not in the baseline")
    got = _measure(name)
    worse = {k: (base[name][k], got[k]) for k in got if got[k] > base[name][k]}
    assert not worse, worse


if __name__ == "__main__":
    BASE.write_text(json.dumps({n: _measure(n) for n in SAMPLE}, indent=1), encoding="utf-8")
    print("baseline written for", len(SAMPLE), "documents")
