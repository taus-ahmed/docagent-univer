"""RUN T21 (P2): an empty tick box takes no sheet column.

An empty box is written as NOTHING (`checkboxes.said`). A form printing three
boxes beside three labels gave each box a cell, and the sheet had columns that
were empty or were kept apart from their neighbour by a cell nobody can see.
Here the mark goes into its label's cell (`Retirement plan [ ]`, written as
`Retirement plan`).

Two steps, because the sheet's columns are settled in between: `take_out`
before the columns are folded, `write_back` once the labels have their
printed lines.

TRIGGER: an empty box in a cell of its own, right after a text cell of its
row. A ticked box is content and keeps its cell. WRONG FIRE: none that loses a
value - only empty boxes are moved, and the mark is kept in the cell.
"""
from __future__ import annotations

import checkboxes


def _empty_box(c) -> bool:
    v = c.get("value")
    return isinstance(v, str) and bool(v.strip()) and not checkboxes.said(v) and not c.get("edited")


def take_out(pages) -> int:
    """`pages`: the sheet's cells page by page, all in the same columns. The
    boxes wait on their labels (`_boxes`); a column left with no cell goes.
    Returns the number of boxes taken."""
    taken, emptied = 0, set()
    for page in pages:
        for c in [c for c in page if _empty_box(c)]:
            label = max((o for o in page if o["row"] == c["row"] and o["col"] < c["col"]),
                        key=lambda o: o["col"], default=None)
            if label is None or not isinstance(label.get("value"), str) or _empty_box(label):
                continue
            label.setdefault("_boxes", []).append(c)
            page[:] = [o for o in page if o is not c]
            emptied.add(c["col"])
            taken += 1
    cells = [c for page in pages for c in page]
    for k in sorted(emptied - set(c["col"] for c in cells), reverse=True):
        for c in cells:
            if c["col"] > k:
                c["col"] -= 1
            elif c["col"] + c.get("colspan", 1) > k:
                c["colspan"] -= 1
    return taken


def write_back(pages) -> None:
    """The marks `take_out` took, at the end of their labels."""
    for label in (c for page in pages for c in page if "_boxes" in c):
        for c in label.pop("_boxes"):
            label["value"] = f"{label['value']} {c['value']}"
            if label.get("text") is not None:
                label["text"] = f"{label['text']} {c.get('text') or c['value']}"
            label["word_ids"] = list(label.get("word_ids") or []) + list(c.get("word_ids") or [])
