r"""RUN T20 P8: the import Structure's verdict on the long text cells of a filled
workbook (kind name by length): kept / claimed / emptied, region, label.

    backend\.venv\Scripts\python.exe tools\t20_p8_struct.py FILE.xlsx
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT):
    sys.path.insert(0, str(p))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    import openpyxl
    import app.services.paths  # noqa: F401
    from app.services import template_import as TI
    from app.services.template_structure import Structure, is_filled
    f = Path(sys.argv[1])
    wb = openpyxl.load_workbook(io.BytesIO(f.read_bytes()))
    ws = [w for w in wb.worksheets if w.title.lower() not in TI._OURS][0]
    sh = TI._Sheet(ws, {}, [])
    sh.strip = TI._undress(ws)
    sh.empty_template()
    print("is_filled", is_filled([sh]), "regions(empty)", sh.regions)
    sh.filled()
    st = sh.shape
    print("regions", st.regions)
    for rc, v in sorted(st.v.items()):
        if len(str(v)) > 40:
            inside = [g for g in st.regions if g["r1"] <= rc[0] <= g["r2"] and g["c1"] <= rc[1] <= g["c2"]]
            print(rc, st.k.get(rc), "kept" if rc in st.kept else "", "claimed" if rc in st.claimed else "",
                  "emptied" if rc in st.emptied else "", "IN" if inside else "", repr(str(v)[:70]))


if __name__ == "__main__":
    main()
