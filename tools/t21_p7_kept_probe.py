r"""RUN T21 phase 7 item 1: per counted heading row of a workbook, whether
`t19_import_check.kept_blocks` takes it as a statement block, with the texts it
looks for. Short lines only.

    backend\.venv\Scripts\python.exe tools\t21_p7_kept_probe.py <file.xlsx>
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    import app.services.paths  # noqa: F401
    import openpyxl
    from app.services.template_import import import_file
    from template_sheets import sheets_of
    from t19_import_check import heading_rows, kept_blocks
    path = Path(sys.argv[1])
    data = path.read_bytes()
    got = import_file(path.name, data)
    wb = openpyxl.load_workbook(io.BytesIO(data))
    found = []
    heading_rows(wb, found)
    for item in found:
        n = kept_blocks(wb, [item], got["grid"], sheets_of)
        sheet, r, texts = item
        print(f"r{r} kept={n} texts={[ ' '.join(str(t).split())[:20] for t in texts]}")


if __name__ == "__main__":
    main()
