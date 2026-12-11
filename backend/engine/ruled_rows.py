"""RUN T21 (P2): one ruled row of a drawn text table is one record.

A table that holds sentences prints each record over several lines: the long
text at the top of its cell, the short ones (a number, a name, a coloured
label) half way up theirs. Read line by line, the record falls apart: its
number stands a row below the text it belongs to, and a sentence that shares
no line with another cell reads as running text and is left out.

The page itself says where a record begins and ends: it rules the row. So the
first line of every cell stands on the record's first line, the second on its
second, and every line carries the number of its row (`ruled_rows`), so the
record can be written as one.

Geometry only (`drawn_table.text_tables` finds the table). The words keep
their text and their place on the page; only the lines they are read in
change. A page without such a table is returned as the same object. Used by
Organized and As Printed only."""
from __future__ import annotations

from collections import defaultdict

import drawn_table as DT
import perception


def _band(page, ln, edges):
    """(top, bottom) of the ruled row a line stands in: its lowest cell box."""
    boxes = DT.ruled_under(page, ln, edges)
    if not boxes:
        return None
    b = min(boxes, key=lambda b: b["bottom"] - b["top"])
    return round(b["top"]), round(b["bottom"])


def level_page(page: dict) -> dict:
    lines = page.get("lines") or []
    had = "_by_id" in page
    tables = DT.text_tables(page, lines) if page.get("boxes") else []
    if not had:
        page.pop("_by_id", None)             # the look-up of this search: a later step may still change words
    if not tables:
        return page
    by_id = {w["id"]: w for w in page.get("words") or []}
    new, gone, marks = [], set(), {}
    number = 0
    for head, rows in tables:
        cells = DT._chain(DT.drawn_row(page, head))
        edges = [cells[0]["x0"]] + [b["x1"] for b in cells]
        bands = defaultdict(list)
        for ln in rows:
            band = _band(page, ln, edges)
            if band is None or ln["x0"] < edges[0] - 2 or ln["x1"] > edges[-1] + 2:
                bands = None                 # a row is ruled otherwise: the table stays as it was read
                break
            bands[band].append(ln)
        if not bands:
            continue
        for band in sorted(bands):
            number += 1
            own = sorted(bands[band], key=lambda ln: ln["top"])
            stacks = defaultdict(list)       # drawn column -> its lines, top to bottom
            for ln in own:
                parts = defaultdict(list)
                for i in ln["word_ids"]:
                    w = by_id.get(i)
                    if w is not None:
                        x = (w["x0"] + w["x1"]) / 2
                        parts[sum(1 for e in edges[1:-1] if x > e)].append(w)
                for k, ws in parts.items():
                    stacks[k].append(ws)
            for level in range(max(len(s) for s in stacks.values())):
                ws = [w for k in sorted(stacks) if level < len(stacks[k]) for w in stacks[k][level]]
                rec = {**own[level], **perception.line_record(ws, own[level]["id"], own[level].get("page"))}
                new.append(rec)
                marks[rec["id"]] = number
            gone.update(ln["id"] for ln in own)
    if not marks:
        return page
    out = {k: v for k, v in page.items() if not k.startswith("_")}
    out["lines"] = sorted([ln for ln in lines if ln["id"] not in gone] + new,
                          key=lambda ln: (ln["top"], ln["x0"]))
    out["ruled_rows"] = marks
    return out


def row_words(perc) -> set:
    """The words of every record of a drawn text table."""
    return {i for p in (perc or {}).get("pages") or [] for ln in p.get("lines") or []
            if ln["id"] in (p.get("ruled_rows") or {}) for i in ln["word_ids"]}


def level_rows(perc: dict) -> dict:
    """The perception with every record of a drawn text table on its own lines;
    the SAME object when no page has one."""
    if not perc:
        return perc
    pages = perc.get("pages") or []
    new = [level_page(p) for p in pages]
    if all(a is b for a, b in zip(new, pages)):
        return perc
    return dict(perc, pages=new)
