r"""RUN T19, phase 0B: the acceptance properties of a FILLED workbook imported as
a template, for ANY workbook (the owner's case stated as rules):

  1. tables == distinct heading rows of the file
  2. no table column has an invented name (every name is a cell of the file)
  3. no typed cell of the template is a value (template_structure.looks_like_data)
  4. no example row holds a value
  5. at most one empty row in a row; no leading empty row
  6. the banner's count == cells of the file with content - cells typed in the template

    backend\.venv\Scripts\python.exe tools\t19_import_check.py docs\t19_input\Tests3 [--out docs\t19_import_check.md] [--detail]

Says UTF-8 out loud; writes the failures by file and cause."""
from __future__ import annotations

import argparse
import datetime as dt
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT):
    sys.path.insert(0, str(p))

OURS = {"legend", "layout check", "not organized", "anomalies", "template check", "categories", "charts"}


def _text(v):
    if isinstance(v, dt.datetime):
        return v.strftime("%Y-%m-%d" if not (v.hour or v.minute) else "%Y-%m-%d %H:%M")
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def heading_rows(wb):
    """The heading rows of the file: a row of two or more words (or periods),
    all bold or filled, with TWO or more rows of records (two or more cells,
    a figure or a date among them) in the three rows beneath. Returns (rows
    by position, distinct by their texts): a heading printed again on every
    page heads the same table; the same headings over another section do
    not. The import is right when text-distinct <= tables <= positions."""
    from app.services.template_structure import _PERIOD, kind
    seen, at = set(), 0
    for ws in wb.worksheets:
        if ws.title.lower() in OURS:
            continue
        rows = {}
        for row in ws.iter_rows():
            cells = [c for c in row if c.value is not None and str(c.value).strip()]
            if cells:
                rows[row[0].row] = cells
        for r, cells in rows.items():
            if len(cells) < 2 or not all(isinstance(c.value, str) and (kind(c.value) == "word" or _PERIOD.match(c.value.strip()))
                                         for c in cells):
                continue
            if not all(c.font.b or (c.fill is not None and c.fill.fill_type == "solid") for c in cells):
                continue
            below = [rows[x] for x in (r + 1, r + 2, r + 3) if x in rows]
            records = [b for b in below if len(b) >= 2 and any(kind(c.value) in ("num", "date", "id") for c in b)]
            if len(records) < 2:
                continue
            at += 1
            seen.add(tuple(_text(c.value).casefold() for c in cells))
    return at, seen


def check(path, keep_typed=()):
    """(verdicts {property: (ok, detail)}, the import's answer)."""
    import openpyxl
    from app.services.template_import import import_file
    from app.services.template_structure import looks_like_data
    from template_sheets import sheets_of
    data = path.read_bytes()
    got = import_file(path.name, data)
    wb = openpyxl.load_workbook(io.BytesIO(data))
    file_texts = {_text(c.value).casefold() for ws in wb.worksheets if ws.title.lower() not in OURS
                  for row in ws.iter_rows() for c in row if c.value is not None and str(c.value).strip()}
    filled = sum(1 for ws in wb.worksheets if ws.title.lower() not in OURS for row in ws.iter_rows() for c in row
                 if c.value is not None and str(c.value).strip() and not str(c.value).startswith("="))
    out = {}
    positions, heads = heading_rows(wb)
    tables, invented, values, examples, gaps, typed_n = 0, [], [], 0, [], 0
    for name, g in sheets_of(got["grid"]):
        cells = {k: str(c.get("value") or "").strip() for k, c in g["cells"].items() if str(c.get("value") or "").strip()}
        typed_n += len(cells)
        regs = [x for x in g.get("regions") or [] if x.get("orientation") != "columns"]
        tables += len(regs)
        for x in g.get("regions") or []:
            for h in (x.get("heads") or {}).values():
                if str(h).strip().casefold() not in file_texts and "(no heading)" not in str(h):
                    invented.append(f"{name}: {h}")
        for k, v in cells.items():
            if looks_like_data(v) and k not in keep_typed:
                values.append(f"{name} {k}: {v[:40]}")
        examples += sum(1 for v in (g.get("examples") or {}).values() if str(v).strip())
        content = {int(k.split(",")[0]) for k in cells} | {int(k.split(",")[0]) for k in g.get("formulas") or {}}
        content |= {int(k.split(",")[0]) for k in g.get("fill") or {}}
        for x in g.get("regions") or []:
            content |= set(range(x["r1"], x["r2"] + 1))
        if content and 0 not in content:
            gaps.append(f"{name}: first row with content is {min(content) + 1}")
        run = 0
        for r in range(max(content, default=-1) + 1):
            run = 0 if r in content else run + 1
            if run == 2:
                gaps.append(f"{name}: two empty rows before row {r + 2}")
    out["1 one table per heading row"] = (len(heads) <= tables <= max(positions, len(heads)),
                                          f"{tables} tables; the file has {positions} heading rows, {len(heads)} distinct")
    out["2 no invented column name"] = (not invented, "; ".join(invented[:5]))
    out["3 no value typed"] = (not values, "; ".join(values[:6]))
    out["4 example rows empty"] = (examples == 0, f"{examples} example values")
    out["5 compact"] = (not gaps, "; ".join(gaps[:4]))
    read = got.get("cellsRead", filled)
    out["6 count agrees"] = (got.get("emptied", 0) == read - typed_n, f"banner {got.get('emptied')}, read {read} - typed {typed_n}")
    return out, got


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--out", default="")
    ap.add_argument("--detail", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    import app.services.paths  # noqa: F401
    files = sorted(Path(a.folder).rglob("*.xlsx"))
    lines = ["| file | result | cause |", "|---|---|---|"]
    passed = 0
    per = {}
    for f in files:
        try:
            v, got = check(f)
        except Exception as e:                       # noqa: BLE001 - every file is reported
            lines.append(f"| {f.relative_to(a.folder)} | ERROR | {type(e).__name__}: {str(e)[:120]} |")
            per["error"] = per.get("error", 0) + 1
            continue
        bad = [(k, d) for k, (ok, d) in v.items() if not ok]
        if not bad:
            passed += 1
            lines.append(f"| {f.relative_to(a.folder)} | pass | {'' if not got.get('hadData') else 'filled file'} |")
        else:
            for k, _d in bad:
                per[k] = per.get(k, 0) + 1
            lines.append(f"| {f.relative_to(a.folder)} | FAIL | " + "; ".join(f"{k}: {d}" for k, d in bad).replace("|", "/") + " |")
        if a.detail:
            print(lines[-1])
    head = [f"# T19 phase 0B: import acceptance on {a.folder}", "",
            f"{passed} of {len(files)} workbooks pass all six properties.", "",
            "Failures by property: " + (", ".join(f"{k}: {n}" for k, n in sorted(per.items())) or "none"), ""]
    text = "\n".join(head + lines) + "\n"
    print("\n".join(head))
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
        print("written", a.out)


if __name__ == "__main__":
    main()
