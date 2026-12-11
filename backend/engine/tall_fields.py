"""RUN T21 P1: the value of a fillable field several lines high is read from the
field's FIRST line.

A form's address block is one field three to eight text lines high. The
reading gives its value as one word as high as the field, on the base line of
the field's LAST line. So the value was joined to whatever is printed beside
the field's foot: an address started rows below its own place, and an amount
of another box was pulled onto its row.

The rule is geometry only: a field value whose box is at least MIN_LINES times
as high as its text is a block of text, and a block reads from its top. The
word keeps its text, its left and right edge and its id; its height becomes
one line at the top of the field, and it is a line of its own (what was
printed on the shared line stays there).

A page with no such field is returned as the same object. Used by Organized
and As Printed only; the template path never reads a perception."""
from __future__ import annotations

import perception

MIN_LINES = 3.0          # a one-line field is up to ~2.9 text heights high on real forms
LINE_HEIGHT = 1.2        # text size to line height


def _is_block(w) -> bool:
    size = float(w.get("size") or 0)
    return bool(w.get("origin") == "widget" and not w.get("checkbox") and size > 0
                and float(w["bottom"]) - float(w["top"]) >= MIN_LINES * size)


def first_line(w) -> dict:
    """The word standing on its field's first line; any other word as it is."""
    if not _is_block(w):
        return w
    size, top = float(w["size"]), float(w["top"])
    return dict(w, bottom=round(top + LINE_HEIGHT * size, 2), baseline=round(top + size, 2),
                field_bottom=w["bottom"])


def raise_page(page: dict) -> dict:
    words = page.get("words") or []
    new = {w["id"]: first_line(w) for w in words if _is_block(w)}
    if not new:
        return page
    words = [new.get(w["id"], w) for w in words]
    by_id = {w["id"]: w for w in words}
    groups = []
    for ln in page.get("lines") or []:
        ids = list(ln.get("word_ids") or [])
        stay = [i for i in ids if i not in new]
        if len(stay) == len(ids):
            groups.append((ln, None))
            continue
        if stay:
            groups.append((ln, [by_id[i] for i in stay if i in by_id]))
        groups += [(ln, [by_id[i]]) for i in ids if i in new]
    lines = [ln if ws is None else {**ln, **perception.line_record(ws, ln["id"], ln.get("page"))}
             for ln, ws in groups]
    lines.sort(key=lambda ln: (ln["top"], ln["x0"]))
    used = set()
    for i, ln in enumerate(lines):           # a split line needs a second id
        if ln["id"] in used:
            lines[i] = ln = dict(ln, id=f"{ln['id']}f{i}")
        used.add(ln["id"])
    return dict(page, words=words, lines=lines)


def raise_blocks(perc: dict) -> dict:
    """The perception with every multi-line field on its first line; the SAME
    object when no page has one."""
    if not perc:
        return perc
    pages = perc.get("pages") or []
    new = [raise_page(p) for p in pages]
    if all(a is b for a, b in zip(new, pages)):
        return perc
    return dict(perc, pages=new)
