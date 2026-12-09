"""RUN T20 phase 0: where the real documents and the verification downloads are.

    backend\\.venv\\Scripts\\python.exe tools\\t20_inventory.py [--names]

Prints counts per folder (never document contents)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXT = {".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp"}
FOLDERS = ["local_docs/DocAgent_testdocs", "local_docs/t17_real", "tests/fixtures/acceptance/source_docs",
           "tests/test_pdfs/round2", "local_docs/blindset_v2", "local_docs/blindset_v3", "local_docs/blindset",
           "docs/t19_input/Tests3", "docs/t20_input/verify"]


def sources_named(folder):
    """Every workbook of a verification folder: the document file names its cells name."""
    import re
    import openpyxl
    rx = re.compile(r"[\w .()\-]+\.(?:pdf|jpe?g|png|tiff?)", re.I)
    for x in sorted(Path(folder).rglob("*.xlsx")):
        wb = openpyxl.load_workbook(x, read_only=True)
        names = set()
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True, max_row=400):
                for v in row:
                    if isinstance(v, str):
                        names.update(m.strip() for m in rx.findall(v))
        print(x.relative_to(folder).as_posix(), "|", ",".join(wb.sheetnames)[:60], "|", sorted(names)[:4])


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if "--wb" in sys.argv:
        return sources_named(sys.argv[sys.argv.index("--wb") + 1])
    extra = [os.environ.get("DOCAGENT_TESTDOCS", ""), "F:/2.0 Testing"]
    for f in FOLDERS + [e for e in extra if e]:
        p = Path(f) if Path(f).is_absolute() else ROOT / f
        try:
            fs = [x for x in p.rglob("*") if x.is_file()] if p.exists() else None
        except OSError as e:
            print(f"{f}: unreadable {type(e).__name__}")
            continue
        if fs is None:
            print(f"{f}: absent")
            continue
        docs = [x for x in fs if x.suffix.lower() in EXT]
        xl = [x for x in fs if x.suffix.lower() == ".xlsx"]
        print(f"{f}: {len(docs)} documents, {len(xl)} workbooks")
        if "--names" in sys.argv:
            for x in docs:
                print("   ", x.relative_to(p).as_posix())


if __name__ == "__main__":
    main()
