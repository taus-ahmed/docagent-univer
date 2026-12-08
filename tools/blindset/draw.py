"""Blind set (RUN T16): the page canvas. Every string drawn is recorded with
its position, every field and table with its known value, so the ground truth
is exact by construction. Coordinates are points from the page's TOP left."""
from __future__ import annotations

import datetime as dt
import random

from reportlab.lib.pagesizes import A4, letter
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

FONTS = {"helv": ("Helvetica", "Helvetica-Bold"), "times": ("Times-Roman", "Times-Bold"),
         "cour": ("Courier", "Courier-Bold")}
DATE_FMTS = ["%m/%d/%Y", "%d %b %Y", "%B %d, %Y", "%Y-%m-%d", "%d-%b-%Y"]
CURR = {"USD": "$", "GBP": "£", "EUR": "€", "AED": "AED "}


class Doc:
    def __init__(self, path, doc_id, shape, seed, size="letter", font="helv", cur="USD",
                 neg="paren", datefmt=None, sym=True):
        self.id, self.shape, self.rng = doc_id, shape, random.Random(seed)
        self.W, self.H = letter if size == "letter" else A4
        self.c = canvas.Canvas(str(path), pagesize=(self.W, self.H), invariant=1)
        self.font, self.cur, self.neg, self.sym = font, cur, neg, sym
        self.datefmt = datefmt or self.rng.choice(DATE_FMTS)
        self.page, self.strings, self.fields, self.tables = 1, [], [], []
        self.absent, self.notes = [], []

    # values -------------------------------------------------------------
    def money(self, v, sym=None):
        s = f"{abs(v):,.2f}"
        cur = CURR[self.cur] if (self.sym if sym is None else sym) else ""
        if v >= 0:
            return cur + s
        return {"paren": f"({cur}{s})", "minus": f"-{cur}{s}", "trail": f"{cur}{s}-"}[self.neg]

    def date(self, d):
        return d.strftime(self.datefmt)

    def day(self, base=(2024, 3, 1), span=300):
        return dt.date(*base) + dt.timedelta(days=self.rng.randrange(span))

    def amt(self, lo=20, hi=9000):
        return round(self.rng.uniform(lo, hi), 2)

    # drawing ------------------------------------------------------------
    def t(self, x, y, s, size=9, bold=False, align="l", color=None):
        s = str(s)
        fn = FONTS[self.font][1 if bold else 0]
        w = stringWidth(s, fn, size)
        x0 = x if align == "l" else x - w if align == "r" else x - w / 2
        self.c.setFont(fn, size)
        self.c.setFillColorRGB(*(color or (0, 0, 0)))
        self.c.drawString(x0, self.H - y, s)
        self.c.setFillColorRGB(0, 0, 0)
        self.strings.append({"page": self.page, "text": s, "bold": bold, "size": size,
                             "box": [round(v, 1) for v in (x0, y - size, x0 + w, y + 2)]})
        return x0 + w

    def line(self, x0, y0, x1, y1, w=.6):
        self.c.setLineWidth(w)
        self.c.line(x0, self.H - y0, x1, self.H - y1)

    def rect(self, x0, y0, x1, y1, fill=None, w=.6, stroke=True):
        self.c.setLineWidth(w)
        if fill is not None:
            self.c.setFillGray(fill)
        self.c.rect(x0, self.H - y1, x1 - x0, y1 - y0, stroke=int(stroke), fill=int(fill is not None))
        self.c.setFillGray(0)

    def new_page(self):
        self.c.showPage()
        self.page += 1

    # truth --------------------------------------------------------------
    def reg(self, label, text, kind="text", value=None, syn=None, prose=False):
        """kind: money int pct date text id year"""
        if isinstance(value, dt.date):
            value = value.isoformat()
        self.fields.append({"label": label, "text": str(text), "kind": kind,
                            "value": text if value is None else value, "syn": syn,
                            "prose": prose, "page": self.page})

    def kv(self, lx, vx, y, label, text, kind="text", value=None, syn=None, size=9,
           colon=True, align="l", bold=False):
        self.t(lx, y, label + (":" if colon else ""), size, bold=bold)
        self.t(vx, y, text, size, align=align)
        self.reg(label, text, kind, value, syn)

    def table(self, name, x, y, cols, rows, size=8.5, lead=15, style="grid", head_bold=True,
              bottom=None, continued=True, total=None, head_every=True, draw_head=True):
        """cols: [(heading, width, kind)]; rows: [[printed or None, ...]] with
        (printed, value) tuples allowed. Returns the y under the table. Breaks
        pages at `bottom`, repeating the heading."""
        bottom = bottom or self.H - 60
        tw = sum(w for _h, w, _k in cols)

        def edge(i):
            return x + sum(w for _h, w, _k in cols[:i])

        def head(y):
            if style in ("grid", "zebra"):
                self.rect(x, y - 11, x + tw, y + 4, fill=.88, stroke=style == "grid")
            for i, (h, w, k) in enumerate(cols):
                if k in ("money", "int", "pct", "num"):
                    self.t(edge(i) + w - 3, y, h, size, bold=head_bold, align="r")
                else:
                    self.t(edge(i) + 3, y, h, size, bold=head_bold)
            if style == "rules":
                self.line(x, y + 4, x + tw, y + 4, 1)
            return y + lead

        if draw_head:
            y = head(y)
        truth = []
        for n, row in enumerate(rows):
            if y > bottom:
                self.t(self.W / 2, self.H - 28, f"Page {self.page}", 7, align="c")
                self.new_page()
                y = 60
                if continued:
                    self.t(x, y - 18, f"{name} (continued)", size, bold=True)
                if head_every:
                    y = head(y)
            if style == "zebra" and n % 2:
                self.rect(x, y - 11, x + tw, y + 4, fill=.95, stroke=False)
            cells = []
            for i, (cell, (h, w, k)) in enumerate(zip(row, cols)):
                txt, val = cell if isinstance(cell, tuple) else (cell, cell)
                if txt is not None and txt != "":
                    if k in ("money", "int", "pct", "num"):
                        self.t(edge(i) + w - 3, y, txt, size, align="r")
                    else:
                        self.t(edge(i) + 3, y, txt, size)
                cells.append({"text": txt, "value": val.isoformat() if isinstance(val, dt.date) else val,
                              "kind": k} if txt not in (None, "") else None)
            if style == "grid":
                self.rect(x, y - 11, x + tw, y + 4)
                for i in range(1, len(cols)):
                    self.line(edge(i), y - 11, edge(i), y + 4)
            truth.append(cells)
            y += lead
        if style == "rules":
            self.line(x, y - 9, x + tw, y - 9, 1)
        self.tables.append({"name": name, "columns": [h for h, _w, _k in cols],
                            "kinds": [k for _h, _w, k in cols], "rows": truth})
        if total:
            lab, txt, val = total
            self.t(x + 3, y + 2, lab, size, bold=True)
            self.t(x + tw - 3, y + 2, txt, size, bold=True, align="r")
            self.reg(lab, txt, "money", val)
            y += lead
        return y + 6

    def para(self, x, y, text, size=9.5, width=None, lead=13):
        width = width or self.W - 2 * x
        fn, cur = FONTS[self.font][0], ""
        for w in text.split():
            if stringWidth((cur + " " + w).strip(), fn, size) > width:
                self.t(x, y, cur, size)
                y, cur = y + lead, w
            else:
                cur = (cur + " " + w).strip()
        if cur:
            self.t(x, y, cur, size)
            y += lead
        return y

    def logo(self, x, y):
        self.c.setFillColorRGB(.2, .3, .6)
        self.c.circle(x, self.H - y, 14, stroke=0, fill=1)
        self.c.setFillGray(0)

    def done(self):
        self.c.save()
        return {"id": self.id, "shape": self.shape, "pages": self.page, "currency": self.cur,
                "date_format": self.datefmt, "fields": self.fields, "tables": self.tables,
                "absent": self.absent, "strings": self.strings}
