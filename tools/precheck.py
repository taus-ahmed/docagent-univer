"""Client pre-check (RUN T16): a folder of documents through the whole
pipeline on this machine, and ONE page saying which ones to open first.

    backend\\.venv\\Scripts\\python.exe tools\\precheck.py --folder C:\\client\\samples
    ... --template C:\\client\\their_template.xlsx      (or a saved grid .json)
    ... --template-id 12                               (a template saved in the database)

Writes <folder>\\precheck_<time>\\index.html and every workbook beside it. It
calls the model (about one US cent per short document); --max-usd stops it."""
from __future__ import annotations

import argparse
import contextlib
import html
import io
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools", ROOT / "tools" / "blindset"):
    sys.path.insert(0, str(p))
KINDS = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".bmp"}
DISAGREE = ("readings_disagree", "one_reading_only", "geometry_model_disagree", "near_reading")
BAD_LAYER = ("text_layer_distrusted", "pre_ocr_origin")


def load_template(a):
    if a.template_id:
        from app.models import SessionLocal
        from app.models.models import ColumnTemplate
        with SessionLocal() as s:
            t = s.get(ColumnTemplate, int(a.template_id))
            if t is None:
                sys.exit(f"no template with id {a.template_id}")
            return json.loads(t.description)
    if not a.template:
        return None
    p = Path(a.template)
    if p.suffix.lower() == ".json":
        return json.loads(p.read_text(encoding="utf-8"))
    from app.services.template_import import import_file
    res = import_file(p.name, p.read_bytes())
    for w in res["warnings"]:
        print("  template note:", w)
    return res["grid"]


def all_reasons(eds):
    out = []
    for ed in eds:
        for p in (ed.get("field_provenance") or {}).values():
            out += (p or {}).get("review_reasons") or []
        for k, rows in ed.items():
            if k.endswith("_rows") and isinstance(rows, list):
                for r in rows:
                    if isinstance(r, dict):
                        out += r.get("_review_reasons") or []
    return out


def flagged_in(path):
    import openpyxl
    from score import FILLS, SKIP
    n = t = 0
    for ws in openpyxl.load_workbook(path).worksheets:
        if ws.title.casefold() in SKIP:
            continue
        for row in ws.iter_rows():
            for x in row:
                if x.value is not None:
                    t += 1
                if x.fill is not None and x.fill.fill_type == "solid" and x.fill.fgColor.rgb in FILLS:
                    n += 1
    return n, t


def origins(eds):
    o = {}
    for ed in eds:
        for p in (ed.get("field_provenance") or {}).values():
            if isinstance(p, dict) and p.get("page"):
                o[p["page"]] = p.get("origin")
        for k, rows in ed.items():
            if k.endswith("_rows") and isinstance(rows, list):
                for r in rows:
                    if isinstance(r, dict) and r.get("_page"):
                        o[r["_page"]] = r.get("_origin")
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", required=True)
    ap.add_argument("--template", default="")
    ap.add_argument("--template-id", default="")
    ap.add_argument("--max-usd", type=float, default=2.0)
    a = ap.parse_args()
    from app.core import review
    from app.config import settings
    import app.services.paths  # noqa: F401
    import extractor
    from connectors.llm_router import LLMRouter
    import llm_contract as C
    import run as B
    grid = load_template(a)
    folder = Path(a.folder)
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in KINDS)
    if not files:
        sys.exit(f"no PDF or image in {folder}")
    out = folder / f"precheck_{time.strftime('%Y%m%d_%H%M%S')}"
    out.mkdir()
    router, spent = LLMRouter(), 0.0
    real = router.extract

    def counted(*x, **kw):
        nonlocal spent
        r = real(*x, **kw)
        spent += sum(float(t.get("cost_estimate") or 0) for t in getattr(r, "attempts", None) or []
                     if isinstance(t, dict))
        return r
    router.extract = counted
    orch, rows = SimpleNamespace(llm=router), []
    for f in files:
        if spent >= a.max_usd:
            rows.append({"file": f.name, "error": f"not run: the ${a.max_usd:.2f} limit was reached"})
            continue
        t0, buf, rec = time.perf_counter(), io.StringIO(), {"file": f.name, "error": "", "links": {}, "flags": {}}
        eds = []
        try:
            with contextlib.redirect_stdout(buf):
                td = B.template_data(grid) if grid else None
                if td and td.get("sheets"):
                    from template_run import run_sheets
                    res = run_sheets(orch, str(f), td)
                else:
                    res = extractor.run_extraction(orch, str(f), td)
            eds = [dict(r.extracted_data or {}) for r in res if r.success]
            rec["error"] = "; ".join(str(r.error) for r in res if not r.success)
        except Exception as e:
            rec["error"] = f"{type(e).__name__}: {e}"
        rec["seconds"] = time.perf_counter() - t0
        R = [B.Rec(f.name, e) for e in eds]
        with contextlib.redirect_stdout(buf):
            for label, fn in (("Download Excel", lambda x: B.write_template(R, grid, x) if grid else B.write_notemplate(R, x)),
                              ("Organized", lambda x: B.write_layout(R, f, "regular", x)),
                              ("As Printed", lambda x: B.write_layout(R, f, "as_printed", x))):
                x = out / f"{f.stem}.{label.replace(' ', '_').lower()}.xlsx"
                if label == "Download Excel" and not R:
                    continue
                try:
                    fn(x)
                    if x.exists():
                        rec["links"][label] = x.name
                        rec["flags"][label] = flagged_in(x)
                except Exception as e:
                    rec["error"] += f" [{label}: {type(e).__name__}]"
        o, why = origins(eds), all_reasons(eds)
        try:
            import pdfplumber
            with pdfplumber.open(str(f)) as p:
                pages = len(p.pages)
        except Exception:
            pages = 1
        rec.update(pages=pages, ocr=sorted(p for p, k in o.items() if k in ("ocr", "pre_ocr")),
                   disagree=sum(str(w).split(":")[0] in DISAGREE for w in why), layer=sum(w in BAD_LAYER for w in why),
                   bad_pages=sorted({p for e in eds for p in (e.get("distrusted_pages") or [])}),
                   spp=rec["seconds"] / max(pages, 1))
        rec["score"] = (1000 if rec["error"] or not eds else 0) + 20 * rec["disagree"] + 30 * len(rec["bad_pages"]) \
            + sum(n for n, _t in rec["flags"].values())
        rows.append(rec)
        print(f"{f.name}: {rec['seconds']:.0f}s, flags {rec['flags']} {rec['error'][:80]} (${spent:.3f})", flush=True)
    rows.sort(key=lambda r: -r.get("score", 2000))
    E = html.escape
    tr = []
    for r in rows:
        if "links" not in r:
            tr.append(f"<tr class=bad><td>{E(r['file'])}<td colspan=8>{E(r['error'])}</tr>")
            continue
        cells = "".join(f"<td>{'<a href=%s>%d of %d</a>' % (json.dumps(r['links'][k]), *r['flags'][k]) if k in r['links'] else 'none'}"
                        for k in ("Download Excel", "Organized", "As Printed"))
        tr.append(f"<tr class={'bad' if r['error'] else 'warn' if r['score'] else 'ok'}><td>{E(r['file'])}<td>{r['pages']}{cells}"
                  f"<td>{r['disagree']}<td>{', '.join(map(str, r['ocr'])) or '-'}<td>{', '.join(map(str, r['bad_pages'])) or '-'}"
                  f"<td>{r['spp']:.1f}<td>{E(r['error'])}</tr>")
    first = [r["file"] for r in rows if r.get("score")][:8]
    (out / "index.html").write_text(
        "<!doctype html><meta charset=utf-8><title>Pre-check</title><style>body{font:14px system-ui;margin:24px;max-width:1200px}"
        "table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccc;padding:5px 8px;text-align:left}th{background:#eee}"
        ".bad{background:#fdd}.warn{background:#fff6da}</style>"
        f"<h1>Pre-check: {len(files)} document(s)</h1><p>Template: {E(a.template or a.template_id or 'none')}. "
        f"Model cost: ${spent:.3f}.</p><h2>Open these first</h2><ol>" + ("".join(f"<li>{E(x)}" for x in first) or "<li>Nothing stands out.")
        + "</ol><table><tr><th>Document<th>Pages<th>Download Excel: flagged cells<th>Organized: flagged cells<th>As Printed: flagged cells"
        "<th>Two readings disagree<th>Pages read by OCR<th>Pages whose text layer looks wrong<th>Seconds per page<th>Error</tr>"
        + "".join(tr) + "</table>", encoding="utf-8")
    print("report:", out / "index.html")


if __name__ == "__main__":
    main()
