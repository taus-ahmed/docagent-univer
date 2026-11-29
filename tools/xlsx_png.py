"""RUN T7: draw a worksheet as a PNG (grid, merges, fills, bold, alignment)
with Pillow, to LOOK at a sheet next to its PDF page when LibreOffice is
not installed. Not a spreadsheet renderer - a picture of the cell layout.

    backend\\.venv\\Scripts\\python.exe tools\\xlsx_png.py BOOK.xlsx OUT.png [sheet] [max_rows]
"""
from __future__ import annotations

import sys


def render(path, out, sheet=None, max_rows=80, px_per_char=7, row_px=18):
    import openpyxl
    from openpyxl.utils import get_column_letter
    from PIL import Image, ImageDraw, ImageFont
    wb = openpyxl.load_workbook(path)
    ws = wb[sheet] if sheet else wb.worksheets[0]
    ncol = ws.max_column
    nrow = min(ws.max_row, max_rows)
    xs = [40]
    for c in range(1, ncol + 1):
        w = ws.column_dimensions[get_column_letter(c)].width or 8.43
        xs.append(xs[-1] + int(w * px_per_char))
    ys = [20]
    for r in range(1, nrow + 1):
        h = ws.row_dimensions[r].height or 15
        ys.append(ys[-1] + int(h / 15 * row_px))
    img = Image.new("RGB", (xs[-1] + 20, ys[-1] + 20), "white")
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("arial.ttf", 11)
        fb = ImageFont.truetype("arialbd.ttf", 11)
    except OSError:
        f = fb = ImageFont.load_default()
    merged = {}
    covered = set()
    for m in ws.merged_cells.ranges:
        merged[(m.min_row, m.min_col)] = (m.max_row, m.max_col)
        for r in range(m.min_row, m.max_row + 1):
            for c in range(m.min_col, m.max_col + 1):
                if (r, c) != (m.min_row, m.min_col):
                    covered.add((r, c))
    for i, x in enumerate(xs):
        d.line([(x, ys[0]), (x, ys[-1])], fill=(225, 225, 225))
        if i < ncol:
            d.text((x + 2, 4), get_column_letter(i + 1), fill=(150, 150, 150), font=f)
    for j, y in enumerate(ys):
        d.line([(xs[0], y), (xs[-1], y)], fill=(225, 225, 225))
        if j < nrow:
            d.text((4, y + 2), str(j + 1), fill=(150, 150, 150), font=f)
    for r in range(1, nrow + 1):
        for c in range(1, ncol + 1):
            if (r, c) in covered:
                continue
            cell = ws.cell(row=r, column=c)
            r2, c2 = merged.get((r, c), (r, c))
            r2 = min(r2, nrow)
            box = (xs[c - 1], ys[r - 1], xs[c2], ys[r2])
            fill = cell.fill.fgColor.rgb if cell.fill and cell.fill.fill_type == "solid" else None
            if isinstance(fill, str) and len(fill) >= 6:
                d.rectangle(box, fill="#" + fill[-6:])
            if (r, c) in merged:
                d.rectangle(box, outline=(90, 120, 200))
            v = cell.value
            if v is None:
                continue
            fmt = cell.number_format or ""
            if hasattr(v, "strftime"):
                t = v.strftime("%d %b %Y" if "mmm" in fmt else "%m/%d/%Y")
            elif isinstance(v, (int, float)) and not isinstance(v, bool):
                dec = len(fmt.split(".")[1].split(";")[0].rstrip('_)"')) if "." in fmt else 0
                t = f"{abs(v):,.{min(dec, 4)}f}" if "#" in fmt or "0" in fmt else str(v)
                sym = next((s for s in "$£€¥" if s in fmt), "")
                sign = "-" if v < 0 else ("+" if '"+"' in fmt else "")
                t = (f"({sym}{t})" if v < 0 and "(" in fmt else f"{sign}{sym}{t}")
            else:
                t = str(v).replace("\n", " / ")
            font = fb if cell.font and cell.font.b else f
            col = cell.font.color.rgb if cell.font and cell.font.color and isinstance(
                cell.font.color.rgb, str) else "FF000000"
            tw = d.textlength(t, font=font)
            al = (cell.alignment.horizontal if cell.alignment else None) or (
                "right" if isinstance(v, (int, float)) else "left")
            x = box[0] + 2 if al == "left" else box[2] - tw - 2 if al == "right" else \
                (box[0] + box[2] - tw) / 2
            d.text((x, box[1] + 2), t, fill="#" + col[-6:], font=font)
    img.save(out)


if __name__ == "__main__":
    a = sys.argv
    render(a[1], a[2], a[3] if len(a) > 3 and a[3] else None, int(a[4]) if len(a) > 4 else 80)
