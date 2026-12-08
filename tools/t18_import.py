"""RUN T18, phase 1: what a FILLED workbook becomes when it is imported as a
template, against truth that needs no hand labels.

    backend\\.venv\\Scripts\\python.exe tools\\t18_import.py [--golden docs\\t18_golden] [--detail] [--only VS1-0] [--kinds template]

template     the download of a document read with a template, imported again:
             the original template's words, values and tables are the truth
as_printed, regular (Organized), notemplate: the document's own truth file
Only native documents: a scan's own misreadings have no truth to compare with."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools" / "blindset"):
    sys.path.insert(0, str(p))
SET = ROOT / "local_docs" / "blindset_v2"


def norm(s):
    return re.sub(r"[^0-9a-z%]+", "", str(s).casefold())


def parts(grid):
    return grid["sheets"] if "sheets" in grid else [grid]


def typed(grid):
    return [c["value"].strip() for g in parts(grid) for c in g["cells"].values() if str(c.get("value") or "").strip()]


def heads(grid):
    from template_shape import compute_shape
    out = []
    for g in parts(grid):
        for b in compute_shape({**g, "readTables": 2})["repeat_bands"]:
            hs = [c["header"] for c in b.get("columns") or []] or [f["header"] for f in b.get("fields") or []]
            out.append(tuple(sorted(norm(h) for h in hs)))
    return out


def same(v, texts):
    if norm(v) in texts:
        return True
    if isinstance(v, (int, float)):
        return norm(v) in texts
    return False


def measure(kind, t, book):
    """Counter and the faults of one workbook."""
    import openpyxl
    from app.services.template_import import import_file
    out, faults = Counter(), []
    got = import_file(book.name, book.read_bytes())
    grid = got["grid"]
    left = typed(grid)
    have = Counter(norm(x) for x in left)
    wb = openpyxl.load_workbook(book)
    shown = {norm(c.value) for ws in wb if ws.title.lower() not in ("legend", "layout check") for row in ws.iter_rows() for c in row if c.value is not None}
    # -- values ---------------------------------------------------------------
    labels = [f["label"] for f in t["fields"]] + [f.get("syn") or f["label"] for f in t["fields"]] + [h for x in t["tables"] for h in x["columns"]]
    if kind == "template":
        tg = t["template"]["grid"]
        labels = typed(tg)
    lab = {norm(x) for x in labels}
    if t["shape"] == "S3":                        # the lines of a statement are its labels
        lab_rows = {norm(row[0]["text"]) for x in t["tables"] for row in x["rows"] if row and row[0]}
    else:
        lab_rows = set()
    vals = {}
    for e in t["fields"] + [c for x in t["tables"] for row in x["rows"] for c in row if c]:
        for f in (e["text"], e["value"]):
            if norm(f) and norm(f) not in lab and norm(f) not in lab_rows:
                vals[norm(f)] = e["text"]
    out["values"] = sum(1 for n in vals if n in shown)
    dates = set()
    for x in left:
        n = norm(x)
        if n in vals or re.fullmatch(r"-?[\d,]+\.\d+", x.strip()) or re.fullmatch(r"\d{4}-\d\d-\d\d.*", x.strip()):
            out["values kept"] += 1
            faults.append(f"VALUE kept: {x!r}")
            dates.add(n)
    # -- labels ---------------------------------------------------------------
    for n in lab:
        if n in shown:
            out["labels"] += 1
            if n in have:
                out["labels kept"] += 1
            else:
                faults.append(f"LABEL lost: {next(x for x in labels if norm(x) == n)!r}")
    # -- tables ---------------------------------------------------------------
    if kind == "template":
        truth = heads(tg)
        sizes = {tuple(sorted(norm(h) for h in x["columns"])): len(x["rows"]) for x in t["tables"]}
        truth = [h for h in truth]
    else:
        sizes = {tuple(sorted(norm(h) for h in x["columns"])): len(x["rows"]) for x in t["tables"]}
        truth = [h for h in sizes if sum(x in shown for x in h) == len(h)]
    mine = heads(grid)
    for h in truth:
        if h in mine:
            out["tables right"] += 1
            mine.remove(h)
        elif sizes.get(h, 2) < 2:
            out["tables of one record (read as labels)"] += 1
        elif t["shape"] == "S3" and all(x in have for x in h):
            out["statement lines kept as labels"] += 1
        else:
            near = next((m for m in mine if len(set(m) & set(h)) * 2 >= len(h)), None)
            out["tables wrong" if near else "tables missing"] += 1
            faults.append(f"TABLE {'wrong' if near else 'missing'}: {h} -> {near}")
            if near:
                mine.remove(near)
    own = {norm(f[k]) for f in t["fields"] for k in ("label", "syn") if f.get(k)} - {norm(h) for x in t["tables"] for h in x["columns"]}
    pairs = [m for m in mine if any(h in own or h in vals for h in m)]
    out["label/value as a table"] = len(pairs)
    out["tables not in the truth"] = len(mine) - len(pairs)
    faults += [f"TABLE {'OF PAIRS' if m in pairs else 'extra'}: {m}" for m in mine]
    from template_shape import compute_shape, template_warnings
    for g in parts(grid):
        sh = compute_shape({**g, "readTables": 2})
        said = template_warnings(g, sh) + (sh["coverage"].get("warnings") or []) + (sh["coverage"].get("blocking") or [])
        out["warnings"] += len(said)
        faults += [f"WARNING: {w}" for w in said]
    if not got["hadData"]:
        faults.append("NOT SEEN as filled")
        out["not seen as filled"] = 1
    return out, faults


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--golden", default=str(ROOT / "docs" / "t18_golden"))
    ap.add_argument("--detail", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--split", default="dev")
    ap.add_argument("--kinds", default="template,notemplate,regular,as_printed")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    import app.services.paths  # noqa: F401
    total = defaultdict(Counter)
    for m in json.loads((SET / "manifest.json").read_text(encoding="utf-8")):
        if m["variant"] != "native" or a.only and m["id"] not in a.only.split(",") or a.split != "all" and m["split"] != a.split:
            continue
        t = json.loads((SET / f"{m['id']}.json").read_text(encoding="utf-8"))
        for k in a.kinds.split(","):
            x = Path(a.golden) / "v2" / f"{m['id']}.{k}.xlsx"
            if not x.exists():
                continue
            try:
                o, faults = measure(k, t, x)
            except Exception as e:
                o, faults = Counter({"failed": 1}), [f"FAILED {type(e).__name__}: {e}"]
            o["books"] = 1
            total[(k, m["shape"])] += o
            total[(k, "ALL")] += o
            if a.detail and faults:
                print(f"{m['id']}.{k} {t['template'].get('kind', '') if k == 'template' else ''}")
                for f in faults[:14]:
                    print("    ", f[:200])
    cols = ["books", "labels", "labels kept", "values", "values kept", "tables right", "tables wrong", "tables missing", "label/value as a table",
            "tables not in the truth", "tables of one record (read as labels)", "statement lines kept as labels", "warnings", "not seen as filled", "failed"]
    print("| file | shape | " + " | ".join(cols) + " | labels kept % |\n|" + "---|" * (len(cols) + 3))
    for (k, s), o in total.items():
        print(f"| {k} | {s} | " + " | ".join(str(o[c]) for c in cols) + f" | {100 * o['labels kept'] / max(1, o['labels']):.1f} |")


if __name__ == "__main__":
    main()
