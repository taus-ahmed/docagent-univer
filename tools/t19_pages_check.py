"""RUN T19 phase 1: the two measurements the phase asks for.

    backend\\.venv\\Scripts\\python.exe tools\\t19_pages_check.py ocr  --pdf <scan.pdf> [--pages 1,2,3]
    backend\\.venv\\Scripts\\python.exe tools\\t19_pages_check.py live --pdf <6+ page pdf> [--pages 1,2,5] [--max-usd 0.10]

`ocr` (rule 8): the job-time reading of a scan - `preprocess_file` (the
engine's read, OCR included) and `perception_store.read` (the words stored for
Organized / As Printed) - once for every page and once for the selected pages,
each in a fresh process with OCR in that process (SCAN_PROCESS=false, so the
process's own peak memory is the whole of it). Seconds and peak MB of each.

`live` (rule 9): ONE real run of a document with pages selected, no template,
through the response cache and this run's ledger (model name as the API
reports it, cost). Every prompt sent is kept and checked: the figures printed
only on an unselected page must be in none of them; then the three downloads
are written from the records exactly as the download routes build them (the
stored words of the selected pages) and checked the same way.

Both append to docs/t19_pages_check.md.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t19_ledger  # noqa: E402

t19_ledger.install()
from t17_live import ROOT, live  # noqa: E402

REPORT = ROOT / "docs" / "t19_pages_check.md"
OUT = ROOT / "docs" / "t19_golden" / "pages_live"


def _pages(s):
    return [int(x) for x in s.split(",") if x.strip()] if s else None


def _sentinels(texts, pattern):
    where = {}
    for i, t in enumerate(texts, 1):
        for w in set(re.findall(pattern, t)):
            where.setdefault(w.strip(".,"), set()).add(i)
    out = {}
    for w, pages in where.items():
        if len(pages) == 1 and w:
            out.setdefault(next(iter(pages)), set()).add(w)
    return out


DIGITS = r"(?<![A-Za-z0-9])(?=[A-Za-z0-9.,/-]*\d)[A-Za-z0-9][A-Za-z0-9.,/-]{5,}(?![A-Za-z0-9])"
WORDS = r"(?<![A-Za-z])[A-Za-z]{7,}(?![A-Za-z])"


def _append(lines):
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    with REPORT.open("a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


# ── ocr ──────────────────────────────────────────────────────────────────────

def ocr_one(pdf, pages):
    """Child: read `pdf` (every page, or `pages`) and print one JSON line."""
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    from core import preprocessor as PP
    from app.services import perception_store as PS
    base = PP.memory_mb() or 0.0
    peak = [base]
    stop = threading.Event()

    def sample():
        while not stop.is_set():
            m = PP.memory_mb()
            if m and m > peak[0]:
                peak[0] = m
            time.sleep(0.2)
    threading.Thread(target=sample, daemon=True).start()
    t0 = time.perf_counter()
    with contextlib.redirect_stdout(io.StringIO()):
        doc = PP.preprocess_file(pdf, pages=pages) if pages is not None else PP.preprocess_file(pdf)
        t_engine = time.perf_counter() - t0
        perc = PS.read(pdf, {}, pages=pages)
    secs = time.perf_counter() - t0
    stop.set()
    m = PP.memory_mb()
    if m and m > peak[0]:
        peak[0] = m
    print(json.dumps({
        "pages": pages, "seconds": round(secs, 1), "engine_seconds": round(t_engine, 1),
        "base_mb": round(base), "peak_mb": round(peak[0]), "added_mb": round(peak[0] - base),
        "read": sum(1 for o in doc.page_origins if o != PP.SKIPPED),
        "ocr": len(doc.ocr_pages), "stored_pages": [p["page"] for p in (perc or {}).get("pages", [])],
        "total": doc.total_pages}))


def ocr(a):
    pdf = Path(a.pdf)
    env = {**os.environ, "SCAN_PROCESS": "false", "PYTHONUTF8": "1"}
    rows = []
    for pages in (None, _pages(a.pages)):
        cmd = [sys.executable, __file__, "ocr-one", str(pdf), ",".join(map(str, pages or []))]
        t0 = time.perf_counter()
        r = subprocess.run(cmd, capture_output=True, env=env, cwd=str(ROOT), timeout=3600)
        out = r.stdout.decode("utf-8", "replace").strip().splitlines()
        err = r.stderr.decode("utf-8", "replace")[-800:]
        try:
            row = json.loads(out[-1])
        except Exception:
            row = {"error": err or "no output", "seconds": round(time.perf_counter() - t0, 1)}
        row["wall_seconds"] = round(time.perf_counter() - t0, 1)
        rows.append(row)
        print(row, flush=True)
    full, part = rows
    lines = [f"\n## OCR of a scan with pages selected ({pdf.name}, {time.strftime('%Y-%m-%d %H:%M')})",
             "OCR in-process (`SCAN_PROCESS=false`) so one process's peak memory is the whole of it; "
             "`preprocess_file` (the engine's read) then `perception_store.read` (the stored words), fresh process each.",
             "", "| pages | read | OCR'd | stored pages | seconds | engine s | peak MB | added MB |", "|---|---|---|---|---|---|---|---|"]
    for row in rows:
        if "error" in row:
            lines.append(f"| {row.get('pages') or 'all'} | ERROR {row['error'][:200]} | | | {row['seconds']} | | | |")
            continue
        lines.append(f"| {', '.join(map(str, row['pages'])) if row['pages'] else 'all ' + str(row['total'])} | "
                     f"{row['read']} | {row['ocr']} | {len(row['stored_pages'])} | {row['seconds']} | "
                     f"{row['engine_seconds']} | {row['peak_mb']} | {row['added_mb']} |")
    if "error" not in full and "error" not in part and full["seconds"]:
        k = len(part["pages"]) / max(1, full["total"])
        lines.append("")
        lines.append(f"Selected {len(part['pages'])} of {full['total']} pages ({k:.2f}): time "
                     f"{part['seconds'] / full['seconds']:.2f} of all pages, memory added "
                     f"{(part['added_mb'] / full['added_mb']) if full['added_mb'] else float('nan'):.2f} of all pages.")
    _append(lines)


# ── live ─────────────────────────────────────────────────────────────────────

def live_check(a):
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    import pdfplumber
    pdf = Path(a.pdf)
    pages = _pages(a.pages)
    with pdfplumber.open(str(pdf)) as p:
        texts = [pg.extract_text() or "" for pg in p.pages]
    total = len(texts)
    left = [n for n in range(1, total + 1) if n not in pages]
    digits, words = _sentinels(texts, DIGITS), _sentinels(texts, WORDS)
    log = []
    lines = [f"\n## Live check ({pdf.name}, {total} pages, pages {', '.join(map(str, pages))} selected, "
             f"no template, {time.strftime('%Y-%m-%d %H:%M')})"]
    with live("t19 phase 1 live check", mode="record", limit=a.max_usd) as led:
        import extractor
        from connectors.llm_router import LLMRouter
        from types import SimpleNamespace
        router = LLMRouter()

        class Logged:
            def extract(self, **kw):
                log.append(kw)
                return router.extract(**kw)

            def __getattr__(self, name):
                return getattr(router, name)
        orch = SimpleNamespace(llm=Logged())
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            res = extractor.run_extraction(orch, str(pdf), None, selected_pages=pages)
        (OUT).mkdir(parents=True, exist_ok=True)
        (OUT / "live.log").write_text(buf.getvalue(), encoding="utf-8")
        lines.append(f"Model calls: {len(log)} (cache {led.calls} live, ${led.spent:.4f} spent on this check; "
                     f"the ledger docs/t19_gemini_ledger.csv names the model the API reported).")
        lines.append("")
        lines.append("| call | pages whose own figures are in the prompt | unselected pages' figures in the prompt |")
        lines.append("|---|---|---|")
        for i, kw in enumerate(log, 1):
            sent = str(kw.get("prompt", "")) + "\n" + str(kw.get("text", ""))
            seen = [n for n in range(1, total + 1) if any(m in sent for m in digits.get(n, ()))]
            leak = {n: [m for m in digits.get(n, ()) if m in sent] for n in left}
            leak = {n: v for n, v in leak.items() if v}
            lines.append(f"| {i} | {', '.join(map(str, seen)) or '-'} | "
                         f"{'none' if not leak else '; '.join(f'page {n}: {v[:3]}' for n, v in leak.items())} |")
        ok = [r for r in res if r.success]
        lines.append("")
        lines.append(f"Records: {len(res)}, {len(ok)} succeeded" +
                     ("" if len(ok) == len(res) else f"; failed: {[r.error for r in res if not r.success]}"))
        if ok:
            v = ok[0].extracted_data.get("validation") or {}
            lines.append(f"Result says: selected_pages={v.get('selected_pages')}, "
                         f"pages_not_selected={v.get('pages_not_selected')}, file_page_count={v.get('file_page_count')}; "
                         f"pages named by values: {sorted({int(p) for p in (v.get('page_origins') or {})})}")
        # the three downloads, from the records as the routes build them
        import run as B
        from app.services import perception_store as PS
        recs = []
        for r in ok:
            rec = B.Rec(pdf.name, r.extracted_data)
            with contextlib.redirect_stdout(io.StringIO()):
                rec.perception_json = PS.packed_for(pdf, r.extracted_data, {}, None, pages=pages)
            recs.append(rec)
        import openpyxl
        checks = []
        for label, fn in (("notemplate", lambda x: B.write_notemplate(recs, x)),
                          ("regular", lambda x: B.write_layout(recs, pdf, "regular", x)),
                          ("as_printed", lambda x: B.write_layout(recs, pdf, "as_printed", x))):
            x = OUT / f"{pdf.stem}.{label}.xlsx"
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    missed = fn(x)
            except Exception as e:
                checks.append(f"| {label} | not written: {type(e).__name__}: {e} | | |")
                continue
            if missed:
                checks.append(f"| {label} | not laid out: {missed} | | |")
                continue
            wb = openpyxl.load_workbook(x)
            skip = ("Layout check", "Not organized", "Legend", "Categories", "Anomalies", "Charts")
            shown = " ".join(str(c.value) for ws in wb.worksheets if ws.title not in skip
                             for row in ws.iter_rows() for c in row if c.value is not None)
            seen = [n for n in range(1, total + 1) if any(w in shown for w in words.get(n, ()))]
            leak = {n: [w for w in words.get(n, ()) if w in shown] for n in left}
            leak = {n: v for n, v in leak.items() if v}
            note = ""
            if "Layout check" in wb.sheetnames:
                cells = [str(c.value) for row in wb["Layout check"].iter_rows() for c in row if c.value]
                note = next((c for c in cells if "not selected" in c), "MISSING")
            checks.append(f"| {label} | {', '.join(map(str, seen)) or '-'} | "
                          f"{'none' if not leak else '; '.join(f'page {n}: {v[:3]}' for n, v in leak.items())} | {note} |")
        lines.append("")
        lines.append("| download | pages whose own words are on the sheets | unselected pages' words on the sheets | Layout check line |")
        lines.append("|---|---|---|---|")
        lines += checks
    _append(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["ocr", "ocr-one", "live"])
    ap.add_argument("rest", nargs="*")
    ap.add_argument("--pdf")
    ap.add_argument("--pages", default="")
    ap.add_argument("--max-usd", type=float, default=0.10)
    a = ap.parse_args()
    if a.what == "ocr-one":
        ocr_one(Path(a.rest[0]), _pages(a.rest[1]) if len(a.rest) > 1 and a.rest[1] else None)
    elif a.what == "ocr":
        ocr(a)
    else:
        live_check(a)


if __name__ == "__main__":
    main()
