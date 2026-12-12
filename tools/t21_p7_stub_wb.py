r"""RUN T21 phase 7 (run 71): write the synthetic payslip stub of
tests/test_t21_p7_import_r68.py (STUB) to an xlsx, for the trace tools.

    backend\.venv\Scripts\python.exe tools\t21_p7_stub_wb.py <out.xlsx>
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT / "tools"):
    sys.path.insert(0, str(p))

import test_t21_p7_import_r68 as t  # noqa: E402

t._wb(t.STUB, bold_rows=(1, 4, 7)).save(sys.argv[1])
