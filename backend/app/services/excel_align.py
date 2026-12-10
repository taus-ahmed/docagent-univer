"""RUN T20 Phase 3: alignment and indent of a page sheet (Organized, As
Printed), decided per COLUMN of each BLOCK (a run of rows without an empty
row), from what the cells hold - never from a word, a document or a column
letter.

  * a number is right-aligned (on the column's shared right edge);
  * a lone dash in a column of figures is right-aligned like the figures;
  * a date in a column with two or more dates (a table column) is left;
  * text is left. Centre stays only on a heading MERGED over a span (the
    page spans it over several columns); in Organized a title - a centred
    span alone on its row - is left too. An unmerged centred or
    right-aligned text had an offset nothing explains: the offset is dropped.
  * indent: in each block-column of text cells an indent is kept only when
    at least two cells share it, and the shallowest label has indent 0 (the
    page margin is not an indent); deeper levels keep their step.

Values, fonts, fills, borders and merges are not touched (only alignment).
"""
from __future__ import annotations

import datetime as _dt
import re
from collections import Counter, defaultdict
from copy import copy

_DASH = re.compile(r"^[\-−–—]$")
_TEXT_OFF = ("right", "justify", "distributed")


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _date(v) -> bool:
    return isinstance(v, (_dt.date, _dt.datetime))


def _blocks(ws):
    rows = defaultdict(list)
    for row in ws.iter_rows():
        for c in row:
            if c.value is not None and str(c.value).strip() != "":
                rows[c.row].append(c)
    out, cur, last = [], [], None
    for r in sorted(rows):
        if last is not None and r > last + 1 and cur:
            out.append(cur)
            cur = []
        cur += rows[r]
        last = r
    if cur:
        out.append(cur)
    return out, rows


def _set(c, **kw):
    al = copy(c.alignment)
    for k, v in kw.items():
        setattr(al, k, v)
    c.alignment = al


def normalise(ws, as_printed: bool) -> Counter:
    """Applies the rules above to `ws`; returns what changed, by kind."""
    spans = {(m.min_row, m.min_col): m for m in ws.merged_cells.ranges}
    blocks, rows = _blocks(ws)
    done = Counter()
    for b in blocks:
        bycol = defaultdict(list)
        for c in b:
            bycol[c.column].append(c)
        for col, cs in bycol.items():
            dates = sum(1 for c in cs if _date(c.value))
            figures = sum(1 for c in cs if _num(c.value))
            for c in cs:
                h = c.alignment.horizontal if c.alignment is not None else None
                v = c.value
                if _num(v):
                    if h not in (None, "general", "right"):
                        _set(c, horizontal="right")
                        done["number right"] += 1
                    continue
                if _date(v):
                    if dates >= 2 and h != "left":
                        _set(c, horizontal="left")
                        done["table date left"] += 1
                    continue
                if not isinstance(v, str):
                    continue
                if _DASH.match(v.strip()):
                    if figures >= 2 and h != "right":
                        _set(c, horizontal="right")
                        done["dash right"] += 1
                    continue
                m = spans.get((c.row, c.column))
                spanned = m is not None and m.max_col > m.min_col
                if h in _TEXT_OFF:
                    _set(c, horizontal="left")
                    done["text left"] += 1
                elif h == "center" and not spanned:
                    _set(c, horizontal="left")
                    done["text left"] += 1
                elif h == "center" and not as_printed and len(rows[c.row]) == 1:
                    _set(c, horizontal="left")          # Organized: titles are left
                    done["title left"] += 1
            done += _indents(cs)
    return done


def _indent_of(c) -> int:
    al = c.alignment
    return int((al.indent if al is not None else 0) or 0)


def _indents(cs) -> Counter:
    done = Counter()
    text = [c for c in cs if isinstance(c.value, str) and c.value.strip()
            and (c.alignment is None or (c.alignment.horizontal or "left") in ("left", "general"))]
    if not text:
        return done
    labels = [c for c in text if not re.search(r"\d", c.value)]
    if len(labels) >= 2:
        base = min(_indent_of(c) for c in labels)
        if base > 0:
            for c in text:
                _set(c, indent=max(0, _indent_of(c) - base))
            done["indent base"] += 1
    seen = Counter(_indent_of(c) for c in text)
    for c in text:
        k = _indent_of(c)
        if k and seen[k] < 2:
            _set(c, indent=0)                        # an indent no other cell shares
            done["lone indent"] += 1
    return done
