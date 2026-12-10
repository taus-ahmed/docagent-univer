"""RUN T20 P5 (F8, Phase 3 rule 5): an identifier stays text, without Excel's
"number stored as text" marker.

An identifier (an account suffix, a check number, a zero-padded code) is a
digit string kept as TEXT so its leading zeros and its meaning survive; Excel
then puts a green triangle on it and offers to "convert to number". The
marker is switched off per cell range by a worksheet's <ignoredErrors>
element, which openpyxl (3.1) can neither read nor write - so the workbook is
saved first and the element is written into each worksheet's XML after.

Only TEXT cells whose whole value is a digit string are covered (the exact
property Excel's marker tests that an identifier has); nothing else in the
file changes. Used by the Organized and As Printed downloads only: the
template download and Download Excel are not touched.
"""
from __future__ import annotations

import io
import re
import zipfile

_DIGITS = re.compile(r"^\d+$")
#: elements a worksheet may hold AFTER <ignoredErrors> (ECMA-376 order)
_AFTER = (b"<smartTags", b"<drawing", b"<legacyDrawing", b"<legacyDrawingHF", b"<drawingHF",
          b"<picture", b"<oleObjects", b"<controls", b"<webPublishItems", b"<tableParts",
          b"<extLst", b"</worksheet>")


def identifier_ranges(ws) -> str:
    """The sqref (space-separated ranges, runs down a column joined) of the
    text cells of `ws` that hold only digits; '' when there are none."""
    from openpyxl.utils import get_column_letter
    bycol = {}
    for row in ws.iter_rows():
        for c in row:
            v = c.value
            if isinstance(v, str) and _DIGITS.match(v.strip()) and v.strip():
                bycol.setdefault(c.column, []).append(c.row)
    out = []
    for col in sorted(bycol):
        rows, L = sorted(bycol[col]), get_column_letter(col)
        start = prev = rows[0]
        for r in rows[1:] + [None]:
            if r is not None and r == prev + 1:
                prev = r
                continue
            out.append(f"{L}{start}" if start == prev else f"{L}{start}:{L}{prev}")
            if r is not None:
                start = prev = r
    return " ".join(out)


def _insert(xml: bytes, sqref: str) -> bytes:
    if b"<ignoredErrors" in xml:
        return xml
    el = f'<ignoredErrors><ignoredError sqref="{sqref}" numberStoredAsText="1"/></ignoredErrors>'.encode()
    at = min((i for i in (xml.find(t) for t in _AFTER) if i >= 0), default=-1)
    return xml if at < 0 else xml[:at] + el + xml[at:]


def save(wb, fileobj) -> None:
    """`wb.save(fileobj)`, with the "number stored as text" marker suppressed
    on every identifier cell of every worksheet."""
    refs = {i + 1: identifier_ranges(ws) for i, ws in enumerate(wb.worksheets)}
    refs = {k: v for k, v in refs.items() if v}
    if not refs:
        wb.save(fileobj)
        return
    raw = io.BytesIO()
    wb.save(raw)
    raw.seek(0)
    with zipfile.ZipFile(raw) as zin, zipfile.ZipFile(fileobj, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            m = re.fullmatch(r"xl/worksheets/sheet(\d+)\.xml", item.filename)
            if m and int(m[1]) in refs:
                data = _insert(data, refs[int(m[1])])
            zout.writestr(item, data)
