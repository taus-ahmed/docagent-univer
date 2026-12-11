"""RUN T21 Phase 4 step 3: one-time edits (already applied). `page 4.01` is said
as `page 4 (picture 1)` wherever the file speaks to a person, and the checker
knows it."""
from pathlib import Path

R = Path(__file__).resolve().parent.parent


def edit(rel, pairs):
    p = R / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, s.count(a), a[:70])
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


edit("backend/engine/as_printed.py", [
    ('''def build(perc: dict, name: str = "") -> dict:
    """The As Printed LayoutDoc of a perception."""
''', '''def build(perc: dict, name: str = "") -> dict:
    """The As Printed LayoutDoc of a perception."""
    import picture_text as PX
    ldoc = _build(perc, name)
    ldoc["flags"] = [PX.said(f) for f in ldoc["flags"]]     # RUN T21 P4
    return ldoc


def _build(perc: dict, name: str = "") -> dict:
'''),
])
edit("backend/engine/structure_engine.py", [
    ('''    _date_formats(out, date_format(perc, order))   # RUN T15 L8
    return out
''', '''    _date_formats(out, date_format(perc, order))   # RUN T15 L8
    import picture_text as PX
    out["flags"] = [PX.said(f) for f in out["flags"]]   # RUN T21 P4
    return out
'''),
])
edit("backend/app/services/excel_as_printed.py", [
    ('''            ws.cell(row=r, column=2, value=f"left out (page {e.get('page')})")''',
     '''            from picture_text import said
            ws.cell(row=r, column=2, value=said(f"left out (page {e.get('page')})"))'''),
])
edit("backend/app/services/excel_organized.py", [
    ('''value=f"left out (page {e.get('page')})")''', '''value=said(f"left out (page {e.get('page')})"))'''),
    ('value=f"page {pg}")', 'value=said(f"page {pg}"))'),
    ('''        ws = wb.create_sheet("Layout check")
        ws.cell(row=1, column=1, value="Document").font''', '''        from picture_text import said
        ws = wb.create_sheet("Layout check")
        ws.cell(row=1, column=1, value="Document").font'''),
])
edit("backend/app/services/excel_completeness.py", [
    ('f"not in this file (page {pg})"', 'said(f"not in this file (page {pg})")'),
    ('f"page {pg} not read"', 'said(f"page {pg} not read")'),
    ('f"Page {pg} could not be read into this file: most of its printed "',
     'said(f"Page {pg}") + " could not be read into this file: most of its printed "'),
    ('head = (f"{n} value{\'\' if n == 1 else \'s\'} printed on page {pg} "',
     'head = (f"{n} value{\'\' if n == 1 else \'s\'} printed on " + said(f"page {pg} ") +'),
    ('''    rows = []
    for name, unread, missing in found:
''', '''    from picture_text import said
    rows = []
    for name, unread, missing in found:
'''),
])
edit("backend/engine/fidelity_invariants.py", [
    ('''    n = str(n).split(".")[-1]
    for m in''', '''    if isinstance(n, float) or str(n).count(".") == 2:     # RUN T21 P4: a picture on a page
        import picture_text
        return picture_text.said("page " + ".".join(str(n).split(".")[-2:])) in text_low
    n = str(n).split(".")[-1]
    for m in'''),
])
edit("backend/engine/picture_text.py", [
    (r'r"\bpage (\d+)\.(\d\d?)\b(?!\.?\d)"', r'r"\b([Pp]age) (\d+)\.(\d\d?)\b(?!\.?\d)"'),
    ('''lambda m: f"page {m[1]} (picture {int(m[2].ljust(2, '0'))})", str(text))''',
     '''lambda m: f"{m[1]} {m[2]} (picture {int(m[3].ljust(2, '0'))})", str(text))'''),
])
