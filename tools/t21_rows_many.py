"""RUN T21: print rows of several workbooks: each argument is BOOK:R1:R2.

    backend\\.venv\\Scripts\\python.exe tools\\t21_rows_many.py a.xlsx:10:14 b.xlsx:3:5
"""
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
for arg in sys.argv[1:]:
    book, r1, r2 = arg.rsplit(":", 2)
    ws = openpyxl.load_workbook(book).worksheets[0]
    print("==", book.split("/")[-1].split("\\")[-1])
    for r in range(int(r1), int(r2) + 1):
        print(f"  {r}:", " | ".join(f"{c.column_letter}={str(c.value)!r}"[:34]
                                   for c in ws[r] if c.value is not None)[:170])
