"""RUN T6 D: a symbol font's character is the mark it PRINTS.

A check mark drawn in ZapfDingbats is stored in the PDF as the character
code `4` (✔) or `3` (✓); the text layer then reads `4`, so a box ticked on
the page reads as the digit four, and an answer "X" for that box can never
be found on the page as quoted (job 187's two 1099-K boxes were marked Low
for that reason). The page shows a tick, so the engine's text says a tick.

`install()` rewrites, once per pdfplumber page, the text of every character
whose font is a dingbat font and whose code is a known mark - for every
reader of the page (prompt text, word lists, perception, layout). Codes not
in the table are left as the text layer gives them. Idempotent.
"""
from __future__ import annotations

import re

#: ZapfDingbats (ITC Zapf Dingbats, Adobe's standard symbol encoding) codes
#: that print a check mark, a cross or a filled box
_DINGBATS = {
    "3": "✓",   # ✓ check mark
    "4": "✔",   # ✔ heavy check mark
    "5": "✕",   # ✕ multiplication x
    "6": "✖",   # ✖ heavy multiplication x
    "7": "✗",   # ✗ ballot x
    "8": "✘",   # ✘ heavy ballot x
    "n": "■",   # ■ black square
    "l": "●",   # ● filled round dot
    "o": "❏",   # ❏ (empty box, lower right drop-shadowed)
    "q": "❑",   # ❑ (empty box, lower right shadowed)
}
_DINGBAT_FONT = re.compile(r"dingbat", re.I)

#: every character that prints a mark in a box
MARKS = frozenset({"x", "X", "✓", "✔", "✕", "✖", "✗",
                   "✘", "☒", "☑", "■", "[x]", "[X]"})


def remap(chars) -> int:
    """Rewrites dingbat mark codes in a list of pdfplumber char dicts; the
    number rewritten."""
    n = 0
    for c in chars or []:
        if c.get("_glyph_mapped"):
            continue
        t = str(c.get("text", ""))
        if t in _DINGBATS and _DINGBAT_FONT.search(str(c.get("fontname", ""))):
            c["text"] = _DINGBATS[t]
            n += 1
        c["_glyph_mapped"] = True
    return n


def is_mark(text) -> bool:
    return str(text or "").strip() in MARKS


_INSTALLED = False


def install() -> None:
    global _INSTALLED
    if _INSTALLED:
        return
    try:
        from pdfplumber.page import Page
    except Exception:                         # no pdfplumber: nothing to read
        return
    orig = Page.parse_objects

    def parse_objects(self):
        objs = orig(self)
        remap(objs.get("char"))
        return objs

    Page.parse_objects = parse_objects
    _INSTALLED = True
