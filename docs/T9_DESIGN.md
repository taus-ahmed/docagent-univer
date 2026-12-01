# RUN T9 design note - page properties to sheet properties

## What the PageModel carries (perception v6+, `page_model.py`, `perception.py`)
- words: text, x0/x1/top/bottom/baseline, `size`, `font` (the most common PDF font
  name of its chars), `bold`, `italic`, `color` (non-stroking colour, 1/3/4 channels),
  `rotation`, `origin` (text/ocr).
- lines: word ids, extent, baseline, size.
- boxes: filled rectangles (`fill` colour, source `fill`) and closed ruled cells
  rebuilt from the edges (source `ruled`, no fill).
- edges: drawn ruling `h` [[x0,x1,y]] and `v` [[y0,y1,x]]; rules: horizontal strokes
  [[x0,x1,y,thickness]].

## What was read but NOT written to the sheet (before T9)
| page property | As Printed before T9 | Regular before T9 |
|---|---|---|
| word font family | not written (Excel default) | not written |
| word colour (red/green amounts) | not written (only white on a dark fill) | not written |
| ruled boxes (cell outlines) | not written (no border at all) | not written |
| horizontal rules (dark rule under a header, totals rule) | not written | header thick bottom only |
| row banding (alternate fills) | only when a fill box holds bold/header text or is a bar | not written |
| size | 9 / 11 / scaled heading (`sheet_size`) | same |
| separators inside a segment (`·`, `|`) | kept glued in the cell text | split by `split_pairs` only |
| identifier type | `OL.typed` with the label before it on the row | same |

## Mapping (T9)
| page | sheet |
|---|---|
| font family | `Arial` when the page font is sans or unknown; `Times New Roman` only when the page's font name says serif (Times, Serif, Georgia, Garamond, Cambria, Book, Roman) - never a serif default |
| size | `sheet_size` (body 11, small 9, heading scaled) - floor 8 pt |
| bold / italic | as printed (all words of the cell) |
| text colour | the cell's words' common colour when saturated or dark-not-black (hex); black stays default; the contrast rule (`excel_fit.fix_contrast`) runs last |
| filled box | fill on exactly the cells the box covers (bars, header bars, banding: any non-white fill box that holds the cell, not only bold/wide ones) |
| ruled box | thin border on the sides of the cell(s) that lie on the box's sides |
| horizontal rule under a line | bottom border on that row's cells inside the rule's x extent (medium when the stroke is >= 1.5 pt) |
| separator word between pieces | its own cut: label, value are separate cells; the separator is left out and listed (`SEPARATOR_REASON`) |
| identifier (account, routing, check, invoice, P.O., ZIP, a leading-zero digit run) | text, left-aligned |

## Rules
- **Column grid**: one grid per document (`_solve_document`), table column edges first;
  no column narrower than the narrowest one-column cell text it holds (minimum 3
  characters); the renderer never shrinks a column below that minimum.
- **Alignment**: in a box by where the text sits; outside a box a figure is right-aligned,
  text left; identifiers left. A value printed under a left-aligned label keeps the label's
  start column (shared left edge -> shared grid line).
- **Spans**: a merge covers only grid columns the printed text (or its box) covers;
  `_settle` never lets a span run into another cell.
- **Borders**: only where the page draws a line; never invented.

## The page-fidelity check (`tools/page_fidelity.py`, permanent)
Reads the As Printed LayoutDoc cells (sheet positions, spans, align, fill, border)
and the PageModel words they come from (each cell carries `word_ids`), and counts per
document:
1. label/value pairs printed side by side or one under the other (label ends with `:` or is
   text, value is a figure/identifier on the same line right of it, or directly below with
   the same left edge): relation kept (same row and value right of label, or value row below
   and same start column when both are left-aligned); alignment equal to the printed one.
2. table columns: for each table region the plan names, the header cell and every value in
   that printed column share one grid column (or span).
3. separator-only cells; separators glued into a cell's text.
4. text fit: one-line cell text longer than its column span (characters at the sheet size).
5. fill match: a cell inside a non-white filled box carries a fill; a cell with a fill sits
   in a filled box.
The LibreOffice render (`tools/lo_check.py` + `tools/xlsx_png.py`) is the visual step: the
renders are LOOKED at, the counts do not replace that.
