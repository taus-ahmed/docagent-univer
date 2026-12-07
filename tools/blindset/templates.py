"""Blind set (RUN T16): a template grid for each document, with what each cell
must hold. `build(truth, kind)` -> {"grid", "kind", "fields": {sheet: {ref:
entry or None}}, "tables": [{sheet, cols, rows}]}; None = must stay empty."""
from __future__ import annotations


def ref(r, c):
    s = ""
    c += 1
    while c:
        c, m = divmod(c - 1, 26)
        s = chr(65 + m) + s
    return f"{s}{r + 1}"


class G:
    def __init__(self, name="Sheet1"):
        self.name, self.cells, self.regions, self.fields, self.tables = name, {}, [], {}, []

    def put(self, r, c, v):
        self.cells[f"{r},{c}"] = {"value": v}

    def grid(self):
        return {"cells": self.cells, "colWidths": [], "merges": {}, "repeatRows": [], "regions": self.regions}

    def kv(self, r, entries, c=0):
        for label, e in entries:
            self.put(r, c, label)
            self.fields[ref(r, c + 1)] = e
            r += 1
        return r

    def band(self, r, t, c=0, step=1, rows=3):
        for i, h in enumerate(t["columns"]):
            self.put(r, c + i * step, h)
        self.tables.append({"cols": [c + i * step for i in range(len(t["columns"]))],
                            "columns": t["columns"], "rows": t["rows"], "kinds": t["kinds"]})
        return r + rows + 1


def _entries(truth, syn=False, absent=True):
    out = [((f["syn"] if syn and f.get("syn") else f["label"]), f) for f in truth["fields"]]
    if absent:
        out += [(a["label"], None) for a in truth["absent"][:5]]
    return out


def build(truth, kind):
    g, T = G(), truth["tables"]
    sheets = [g]
    if kind in ("kv_table", "syn", "stacked"):
        r = g.kv(0, _entries(truth, kind == "syn"))
        for t in T:
            r = g.band(r + 1, t)
    elif kind == "two_label":            # labels in A and D
        es = _entries(truth)
        h = (len(es) + 1) // 2
        g.kv(0, es[:h])
        g.kv(0, es[h:], 3)
    elif kind == "header_only":
        g.band(0, T[0], rows=0)
        g.put(0, 0, T[0]["columns"][0])
    elif kind == "spacer":
        g.band(0, T[0], step=2)
    elif kind == "side":
        c = 0
        for t in T[:2]:
            g.band(0, t, c)
            c += len(t["columns"]) + 1
    elif kind == "transposed":
        t = T[0]
        n = len(t["rows"])
        for i, h in enumerate(t["columns"]):
            g.put(i, 0, h)
        g.regions = [{"type": "table", "r1": 0, "c1": 0, "r2": len(t["columns"]) - 1, "c2": 3,
                      "orientation": "columns", "name": t["name"]}]
        g.tables.append({"rows_axis": list(range(len(t["columns"]))), "cols": [], "columns": t["columns"],
                         "rows": t["rows"], "kinds": t["kinds"]})
    elif kind == "matrix":
        r = 0
        for f in truth["fields"]:
            r = g.kv(r, [(f["label"], f)])
        for t in T:
            r += 1
            for i, h in enumerate(t["columns"]):
                g.put(r, i, h)
            for row in t["rows"]:
                r += 1
                g.put(r, 0, row[0]["text"])
                for i in range(1, len(row)):
                    g.fields[ref(r, i)] = row[i]
            r += 1
    elif kind == "sheets":
        g.name = "Summary"
        g.kv(0, _entries(truth))
        for t in T:
            s = G(t["name"][:31])
            s.band(0, t)
            sheets.append(s)
    if len(sheets) == 1:
        grid = g.grid()
    else:
        grid = {"sheets": [{"name": s.name, **s.grid()} for s in sheets]}
    return {"kind": kind, "grid": grid, "fields": {s.name: s.fields for s in sheets},
            "tables": [{"sheet": s.name, **t} for s in sheets for t in s.tables]}


KINDS = {"S1": ["kv_table", "syn", "two_label", "kv_table", "syn", "two_label"],
         "S2": ["kv_table", "syn", "header_only", "stacked", "spacer", "sheets"],
         "S3": ["matrix", "side", "kv_table", "header_only", "spacer", "matrix"],
         "S4": ["kv_table", "stacked", "side", "syn", "stacked", "transposed"],
         "S5": ["kv_table", "syn", "syn", "spacer", "transposed", "sheets"],
         "S6": ["header_only", "kv_table", "kv_table", "header_only", "header_only", "kv_table"],
         "S7": ["kv_table"] * 6, "other": ["kv_table", "header_only", "spacer", "kv_table", "kv_table", "kv_table"]}
