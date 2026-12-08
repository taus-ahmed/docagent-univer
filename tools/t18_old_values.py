r"""RUN T18, phase 2: a filled workbook is imported, the template it makes is
run on ANOTHER document, and the download is searched for the first one's
values: cells, comments, tab names, headers and properties. No model call.

    backend\.venv\Scripts\python.exe tools\t18_old_values.py [--golden docs\t18_golden] [--kinds template,...]"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))


def everything(wb):
    """Every text a workbook shows or carries: [(where, text)]."""
    out = [("properties", f"{wb.properties.title or ''} {wb.properties.subject or ''} {wb.properties.description or ''}")]
    for ws in wb.worksheets:
        out.append(("tab name", ws.title))
        for hf in (ws.oddHeader, ws.oddFooter):
            out += [("header or footer", x.text) for x in (hf.left, hf.center, hf.right) if x.text]
        for row in ws.iter_rows():
            for c in row:
                if c.value is not None:
                    out.append((f"{ws.title}!{c.coordinate}", str(c.value)))
                if c.comment:
                    out.append((f"{ws.title}!{c.coordinate} comment", c.comment.text))
    return out


def main():
    import t18_import as T
    ap = argparse.ArgumentParser()
    ap.add_argument("--golden", default=str(ROOT / "docs" / "t18_golden"))
    ap.add_argument("--kinds", default="template,notemplate,regular,as_printed")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    from tests.test_t16_template_import import _parse_template, _read, _write  # noqa: F401
    from types import SimpleNamespace
    import app.services.paths  # noqa: F401
    from app.services.template_import import import_file
    total = {k: Counter() for k in a.kinds.split(",")}
    for m in json.loads((T.SET / "manifest.json").read_text(encoding="utf-8")):
        if m["variant"] != "native":
            continue
        t = json.loads((T.SET / f"{m['id']}.json").read_text(encoding="utf-8"))
        words = {T.norm(x) for f in t["fields"] for x in (f["label"], f.get("syn") or "")} | {
            T.norm(h) for x in t["tables"] for h in x["columns"]} | {T.norm(x) for x in T.typed(t["template"]["grid"])}
        if t["shape"] == "S3":                        # the lines of a statement are its labels
            words |= {T.norm(row[0]["text"]) for x in t["tables"] for row in x["rows"] if row and row[0]}
        old = {T.norm(e["text"]): e["text"] for e in t["fields"] + [c for x in t["tables"] for row in x["rows"] for c in row if c]}
        old = {n: v for n, v in old.items() if n not in words and (len(n) >= 4 or "." in v)}
        for k in total:
            book = Path(a.golden) / "v2" / f"{m['id']}.{k}.xlsx"
            if not book.exists():
                continue
            got = import_file(book.name, book.read_bytes())
            g = json.loads(json.dumps(got["grid"]))
            for s in T.parts(g):
                s.pop("emptied", None)                # as the editor saves it
            sh = _parse_template(SimpleNamespace(description=json.dumps(g), document_type="other", name="t", columns_json=None))["shape"]
            fields = {f["row_label"]: f"Zq{i}xw" for i, f in enumerate(sh["field_slots"][:30])}
            try:
                with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
                    wb, _n = _write([_read(Path(d), g, fields or {"Nothing": "Zq"}, {})], g)
            except Exception as e:
                total[k]["failed"] += 1
                print(f"{book.name}: FAILED {type(e).__name__}: {str(e)[:120]}")
                continue
            total[k]["books"] += 1
            seen = set()
            for where, text in everything(wb):
                n = T.norm(text)
                hit = old.get(n) if "!" in where and "comment" not in where else next(
                    (v for x, v in old.items() if len(x) >= 5 and re.search(rf"(?<!\w){re.escape(v)}(?!\w)", text, re.I)), None)
                if hit and (where.split("!")[0], hit) not in seen:
                    seen.add((where.split("!")[0], hit))
                    total[k]["old values"] += 1
                    total[k]["in " + ("a cell" if "!" in where and "comment" not in where else where.split()[-1])] += 1
                    print(f"{book.name}: {where}: {text[:90]!r}")
    for k, c in total.items():
        print(k, dict(c))


if __name__ == "__main__":
    main()
