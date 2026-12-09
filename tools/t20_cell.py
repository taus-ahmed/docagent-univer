"""RUN T20: one cell of a workbook - value, comment, fill, font, alignment (to debug a checker result).

    backend\\.venv\\Scripts\\python.exe tools\\t20_cell.py WORKBOOK "Sheet!A1" ["Sheet!B2" ...]"""
from __future__ import annotations

import sys

import openpyxl


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    wb = openpyxl.load_workbook(sys.argv[1])
    for ref in sys.argv[2:]:
        if ref.startswith("~"):           # find the cells whose text holds this
            for ws in wb.worksheets:
                for row in ws.iter_rows():
                    for x in row:
                        if x.value is not None and ref[1:] in str(x.value):
                            print(f"{ws.title}!{x.coordinate}", repr(str(x.value)[:100]))
            continue
        if ref.startswith("="):           # find the cells holding this value
            for ws in wb.worksheets:
                for row in ws.iter_rows():
                    for x in row:
                        if x.value is not None and str(x.value).replace(",", "") == ref[1:]:
                            print(f"{ws.title}!{x.coordinate}")
            continue
        s, c = ref.rsplit("!", 1)
        ws = wb[s] if s in wb.sheetnames else next(w for w in wb.worksheets if w.title.startswith(s))
        if ":" in c:                      # a range: values only, one row per line
            for row in ws[c]:
                print(row[0].row, [x.value if not isinstance(x.value, str) else x.value[:20]
                                   for x in row], "bold" if row[0].font.b else "")
            continue
        x = ws[c]
        f = x.fill
        print(ref, "|", repr(x.value)[:60], "|", x.number_format, "| comment:",
              (x.comment.text[:140].replace("\n", " / ") if x.comment else None),
              "| fill:", f.fgColor.rgb if f and f.fill_type else None,
              "| font:", x.font.sz, x.font.b, "| align:", x.alignment.horizontal, x.alignment.indent, x.alignment.wrap_text)


if __name__ == "__main__":
    main()
