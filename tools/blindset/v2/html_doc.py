"""Blind set v2 (RUN T17): a page written as HTML and printed to PDF by the Edge
browser: other fonts, kerning, word order and table rules than the reportlab
pages. Every string is recorded as it is written, so the truth is exact."""
from __future__ import annotations

import datetime as dt
import html
import random
import subprocess
from pathlib import Path

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
CURR = {"USD": "$", "GBP": "£", "EUR": "€", "AED": "AED "}
NUM = ("money", "int", "pct", "num")


def fmt(v, style="us", cur="USD", sym=False):
    """One printed amount. us 1,234.56 | minus | trail 1,234.56- | cr 1,234.56 CR
    | eu 1.234,56 | ch 1'234.56 | int (whole, grouped)."""
    a, c = f"{abs(v):,.2f}", CURR[cur] if sym else ""
    if style == "int":
        a = f"{abs(v):,.0f}"
    if style == "eu":
        a = a.replace(",", "~").replace(".", ",").replace("~", ".")
        a = a + (" €" if sym else "")
        return ("-" if v < 0 else "") + a
    if style == "ch":
        a = a.replace(",", "'")
    if v >= 0:
        return c + a
    return {"trail": f"{c}{a}-", "cr": f"{c}{a} CR", "minus": f"-{c}{a}"}.get(style, f"({c}{a})")


class H:
    def __init__(self, path, doc_id, shape, seed, cur="USD", style="us", datefmt="%m/%d/%Y", landscape=False, font="Segoe UI"):
        self.path, self.id, self.shape, self.rng = Path(path), doc_id, shape, random.Random(seed)
        self.cur, self.style, self.datefmt, self.landscape, self.font = cur, style, datefmt, landscape, font
        self.out, self.strings, self.fields, self.tables, self.absent, self.css = [], [], [], [], [], ""

    # values
    def m(self, v, sym=False):
        return (fmt(v, self.style, self.cur, sym), round(v, 2))

    def date(self, d):
        return d.strftime(self.datefmt)

    def dt(self, d):
        return (self.date(d), d)

    def day(self, base=(2025, 2, 1), span=300):
        return dt.date(*base) + dt.timedelta(days=self.rng.randrange(span))

    def amt(self, lo=20, hi=9000):
        return round(self.rng.uniform(lo, hi), 2)

    # writing
    def s(self, text, bold=False):
        """The text as HTML, recorded as printed."""
        self.strings.append({"page": 1, "text": str(text), "bold": bold, "size": 9, "box": [0, 0, 0, 0]})
        e = html.escape(str(text))
        return f"<b>{e}</b>" if bold else e

    def w(self, markup):
        self.out.append(markup)

    def p(self, text, style="", bold=False):
        self.w(f'<div style="{style}">{self.s(text, bold)}</div>')

    def reg(self, label, text, kind="text", value=None, syn=None, prose=False):
        if isinstance(value, dt.date):
            value = value.isoformat()
        self.fields.append({"label": label, "text": str(text), "kind": kind, "value": text if value is None else value,
                            "syn": syn, "prose": prose, "page": 1})

    def kv(self, label, text, kind="text", value=None, syn=None, colon=":", reg=True):
        """A label / value pair as two table cells (inside <table>)."""
        if reg:
            self.reg(label, text, kind, value, syn)
        a = "r" if kind in NUM else ""
        return f'<tr><td class="k">{self.s(label + colon)}</td><td class="v {a}">{self.s(text)}</td></tr>'

    def kvs(self, entries, cls="kvs"):
        return f'<table class="{cls}">' + "".join(self.kv(*e) for e in entries) + "</table>"

    def table(self, name, cols, rows, cls="grid", foot=None, hide=(), head=True, truth=True):
        """cols [(heading, kind)], rows [[cell]]: a cell is text, (text, value) or
        None. `hide`: (row, col) printed blank though the truth has no value."""
        o = [f'<table class="t {cls}">']
        if head:
            o.append("<thead><tr>" + "".join(f'<th class="{"r" if k in NUM else ""}">{self.s(h, True)}</th>' for h, k in cols) + "</tr></thead>")
        o.append("<tbody>")
        tr = []
        for row in rows:
            if isinstance(row, str):                       # a heading inside the table
                o.append(f'<tr><td class="sec" colspan="{len(cols)}">{self.s(row, True)}</td></tr>')
                continue
            cells = []
            o.append("<tr>")
            for cell, (_h, k) in zip(row, cols):
                txt, val = cell if isinstance(cell, tuple) else (cell, cell)
                o.append(f'<td class="{"r" if k in NUM else ""}">{self.s(txt) if txt not in (None, "") else ""}</td>')
                cells.append({"text": txt, "value": val.isoformat() if isinstance(val, dt.date) else val, "kind": k}
                             if txt not in (None, "") else None)
            o.append("</tr>")
            tr.append(cells)
        if foot:
            lab, txt, val = foot
            o.append(f'<tr class="foot"><td colspan="{len(cols) - 1}">{self.s(lab, True)}</td><td class="r">{self.s(txt, True)}</td></tr>')
            self.reg(lab, txt, "money", val)
        o.append("</tbody></table>")
        if truth:
            self.tables.append({"name": name, "columns": [h for h, _k in cols], "kinds": [k for _h, k in cols], "rows": tr})
        return "".join(o)

    def mess(self, watermark=None, footer=None, stray=None):
        """Watermark across every page, footer on every page, stray text."""
        if watermark:
            self.w(f'<div class="wm">{self.s(watermark)}</div>')
        if footer:
            self.s(footer)
            self.css += f"@page{{@bottom-left{{content:'{footer}';font:7pt sans-serif;color:#555}}}}"
        if stray:
            self.s(stray)
            self.css += f"@page{{@top-right{{content:'{stray}';font:7pt sans-serif;color:#777}}}}"

    def done(self):
        css = f"""@page{{size:{'letter landscape' if self.landscape else 'letter'};margin:14mm 14mm 18mm 14mm}}
body{{font:9.5pt '{self.font}';color:#111;margin:0}} table{{border-collapse:collapse}} td,th{{padding:2px 6px;text-align:left;vertical-align:top}}
.r{{text-align:right!important}} .t{{width:100%;margin:8px 0}} thead{{display:table-header-group}} tr{{page-break-inside:avoid}}
.grid td,.grid th{{border:1px solid #555}} .grid th{{background:#e4e4e4}} .dark th{{background:#1f2d4d;color:#fff}} .dark td{{border-bottom:1px solid #ddd}}
.bare th{{border-bottom:1.5px solid #000}} .zeb tbody tr:nth-child(even) td{{background:#f1f4f8}} .sec{{padding-top:8px}} .foot td{{border-top:1.5px solid #000}}
.k{{color:#444;padding-right:14px}} .row{{display:flex;justify-content:space-between;gap:18px}} .box{{border:1px solid #333;padding:5px 8px}}
h1{{font-size:17pt;margin:0 0 6px}} h2{{font-size:11.5pt;margin:12px 0 4px}}
.wm{{position:fixed;top:40%;left:8%;font-size:70pt;color:#000;opacity:.07;transform:rotate(-28deg)}}
{self.css}"""
        f = self.path.with_suffix(".html")
        f.write_text(f"<!doctype html><meta charset=utf-8><style>{css}</style>{''.join(self.out)}", encoding="utf-8")
        subprocess.run([EDGE, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={self.path}", f.resolve().as_uri()],
                       check=True, capture_output=True, timeout=120)
        f.unlink()
        from pypdf import PdfReader
        return {"id": self.id, "shape": self.shape, "pages": len(PdfReader(str(self.path)).pages), "currency": self.cur,
                "date_format": self.datefmt, "fields": self.fields, "tables": self.tables, "absent": self.absent,
                "strings": self.strings, "renderer": "html"}
