"""RUN T7: print the Regular (structure engine, geometry) layout of PDFs as
a grid of A1 cells - for reading a page block by eye.

    backend\.venv\Scripts\python.exe tools\regular_dump.py PDF [first_page] [max_rows]
"""
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT):
    sys.path.insert(0, str(p))


def main():
    import perception as P
    import structure_engine as S
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    pdf = sys.argv[1]
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    maxr = int(sys.argv[3]) if len(sys.argv) > 3 else 40
    lay = S.layout_document(P.read_document(pdf))
    pages = sorted(lay["plan_source"])
    for pi, cells in enumerate(lay["pages"]):
        pg = pages[pi] if pi < len(pages) else "?"
        if isinstance(pg, int) and pg < first:
            continue
        print(f"=== page {pg}")
        rows = {}
        for c in cells:
            rows.setdefault(c["row"], []).append(c)
        for r in sorted(rows)[:maxr]:
            print(f"{r + 1:3d} " + " | ".join(f"{S._a1(c['row'], c['col'])}={c['text'][:40]!r}"
                                         for c in sorted(rows[r], key=lambda c: c["col"])))
    for f in lay["flags"]:
        print("FLAG", f)
    for e in lay["excluded"]:
        print("OUT", e.get("page"), repr(e["text"][:60]), "-", e["reason"][:80])


if __name__ == "__main__":
    main()
