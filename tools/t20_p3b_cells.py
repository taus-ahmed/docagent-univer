"""RUN T20 P3 (resumed) debug: full text, length, wrap and merge of cells.

    backend\\.venv\\Scripts\\python.exe tools\\t20_p3b_cells.py WORKBOOK A1 B2 ...
(first sheet; prints the column widths A-H and merges touching those rows)"""
import sys

import openpyxl


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    wb = openpyxl.load_workbook(sys.argv[1])
    ws = wb.worksheets[0]
    rows = set()
    for ref in sys.argv[2:]:
        c = ws[ref]
        rows.add(c.row)
        v = c.value
        print(ref, len(str(v)), "wrap", bool(c.alignment and c.alignment.wrap_text), repr(v))
    print("merges", [str(m) for m in ws.merged_cells.ranges if m.min_row in rows])
    print("widths", [(k, ws.column_dimensions[k].width) for k in "ABCDEFGH"])


if __name__ == "__main__":
    main()
