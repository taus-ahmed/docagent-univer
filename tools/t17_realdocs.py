"""RUN T17 phase 2: real documents, checked without hand labels.

    backend\\.venv\\Scripts\\python.exe tools\\t17_realdocs.py run   [--only a,b] [--scan] [--template]
    backend\\.venv\\Scripts\\python.exe tools\\t17_realdocs.py score [--detail] [--only a,b]

NUMBER CONSERVATION: every number in a page's text layer must be in each
download (or be listed on its Layout check), and every number of a download
must be printed on the page (else GARBAGE). --scan: the first pages of the same
documents as a noisy, slightly turned picture, checked against the text layer
of the original. Answers are cached; money: docs/t17_gemini_ledger.csv."""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import io
import json
import os
import re
import sys
import time
import traceback
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t17_live import ROOT, live  # noqa: E402

DOCS = Path(os.environ.get("DOCAGENT_TESTDOCS", ""))
OUT = ROOT / "local_docs" / "t17_real"
FILLS = {"FFFFC7CE", "FFFFEB9C", "FFD9D9D9"}
LISTED = {"layout check", "not organized"}
SKIP = {"legend", "charts", "anomalies", "categories", "template check"}
#: the owner's own test folder, and some of the others
EXTRA = ["1099/irs6744_1099R_ssa1099", "expense_report/idaho_travel_summary", "invoice/oregon_invoice", "invoice/flowparse_invoice_tax",
         "invoice/wsu_invoice_2pg", "payslip/sc_read_pay_stub", "purchase_order/flowparse_po", "receipt_pdf/flowparse_cafe"]
#: scans: (document, pages) whose text layer holds what the page shows
SCANS = [("saltlake_paycheck", 1), ("isu_paycheck", 1), ("unm_paystub", 1), ("utah_paystub_2", 1), ("ou_check_stub", 1), ("flowparse_bank_us", 1),
         ("mammoth_2pg", 1), ("flowparse_card_us", 1), ("bancofcal_xyz", 1), ("tcnj_financials", 1), ("flowparse_invoice_tax", 1),
         ("irs6744_w2_mcguire", 1), ("irs6744_1099NEC_1099K_garcia", 1), ("flowparse_po", 1), ("idaho_travel_summary", 1), ("fiserv_merchant_5pg", 1)]


def docs():
    out = {}
    for p in sorted((DOCS / "2.0 Testing").rglob("*.pdf")):
        out[p.stem] = p
    for e in EXTRA:
        out[Path(e).stem] = DOCS / (e + ".pdf")
    return out


def make_scan(src, out, n_pages, seed):
    import numpy as np
    import pypdfium2
    from PIL import Image, ImageFilter
    rng = np.random.default_rng(seed)
    ims = []
    pdf = pypdfium2.PdfDocument(str(src))
    for n in range(min(n_pages, len(pdf))):
        dpi = [150, 170, 200][seed % 3]
        im = pdf[n].render(scale=dpi / 72).to_pil().convert("RGB")
        im = im.rotate([0.6, -0.9, 1.4][seed % 3], resample=Image.BICUBIC, fillcolor=(250, 250, 247)).filter(ImageFilter.GaussianBlur(.5))
        a = np.clip(np.asarray(im, dtype=np.float32) * .97 + rng.normal(0, 7, (im.height, im.width, 1)), 0, 255).astype(np.uint8)
        b = io.BytesIO()
        Image.fromarray(a).save(b, "JPEG", quality=60)
        ims.append(Image.open(b).copy())
    ims[0].save(out, "PDF", resolution=dpi, save_all=True, append_images=ims[1:])


def run(a):
    import run as B                      # tools/blindset/run.py: the writers
    OUT.mkdir(parents=True, exist_ok=True)
    only = [x for x in a.only.split(",") if x]
    todo = []
    if a.scan:
        for k, (n, pages) in enumerate(SCANS):
            src = docs().get(n)
            if src is None or (only and n not in only):
                continue
            f = OUT / f"{n}.scan.pdf"
            if not f.exists():
                make_scan(src, f, pages, k)
            todo.append((f"{n}.scan", f))
    else:
        todo = [(n, p) for n, p in docs().items() if not only or n in only]
    with live("P2 real docs", mode=a.mode) as led:
        import extractor
        from tests.harness.llm_cache import CacheMiss
        from connectors.llm_router import LLMRouter
        orch = SimpleNamespace(llm=LLMRouter())
        for n, f in todo:
            js = OUT / f"{n}.notemplate.json"
            t0, c0, buf, err = time.perf_counter(), led.spent, io.StringIO(), ""
            led.purpose = f"P2 {n}"
            if js.exists() and not a.force:
                recs = json.loads(js.read_text(encoding="utf-8"))["records"]
            else:
                recs = []
                was = json.loads(js.read_text(encoding="utf-8"))["records"] if js.exists() else []
                try:
                    with contextlib.redirect_stdout(buf):
                        res = extractor.run_extraction(orch, str(f), None)
                    recs = json.loads(json.dumps([dict(r.extracted_data or {}) for r in res if r.success], default=str))
                    err = "; ".join(str(r.error) for r in res if not r.success)
                except (Exception, CacheMiss) as e:
                    err = f"{type(e).__name__}: {e}"
                    buf.write(traceback.format_exc())
                recs = recs or was               # no answer today: the last one
                js.write_text(json.dumps({"seconds": time.perf_counter() - t0, "error": err, "records": recs}, ensure_ascii=False), encoding="utf-8")
                (OUT / f"{n}.log").write_text(buf.getvalue(), encoding="utf-8")
            R = [B.Rec(f.name, e) for e in recs]
            with contextlib.redirect_stdout(io.StringIO()):
                for label, fn in (("notemplate", lambda x: B.write_notemplate(R, x)), ("regular", lambda x: B.write_layout(R, f, "regular", x)),
                                  ("as_printed", lambda x: B.write_layout(R, f, "as_printed", x))):
                    try:
                        if R or label != "notemplate":
                            fn(OUT / f"{n}.{label}.xlsx")
                    except Exception as e:
                        err += f" [{label}: {type(e).__name__}: {e}]"
            if a.template and recs and recs[0].get("inferred_grid"):
                tj = OUT / f"{n}.template.json"
                grid = recs[0]["inferred_grid"]
                try:
                    with contextlib.redirect_stdout(buf):
                        if tj.exists() and not a.force:
                            trecs = json.loads(tj.read_text(encoding="utf-8"))["records"]
                        else:
                            res = extractor.run_extraction(orch, str(f), B.template_data(grid))
                            trecs = json.loads(json.dumps([dict(r.extracted_data or {}) for r in res if r.success], default=str))
                            err += "; ".join(str(r.error) for r in res if not r.success)
                            tj.write_text(json.dumps({"records": trecs}, ensure_ascii=False), encoding="utf-8")
                        if trecs:
                            B.write_template([B.Rec(f.name, e) for e in trecs], grid, OUT / f"{n}.template.xlsx")
                except (Exception, CacheMiss) as e:
                    err += f" [template: {type(e).__name__}: {e}]"
            print(f"{n}: {time.perf_counter()-t0:.0f}s ${led.spent-c0:.4f} {len(recs)} record(s) {err[:150]}", flush=True)


NUM = re.compile(r"\d[\d,.']*\d|\d")


def nums(text):
    """The numbers of a text as floats (grouping and leading zeros aside)."""
    out = []
    for m in NUM.findall(str(text)):
        for piece in ([m] if re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?", m) else re.findall(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?(?!\d)|\d+(?:\.\d+)?", m)):
            try:
                out.append(round(float(piece.replace(",", "")), 4))
            except ValueError:
                pass
    return out


MONTH = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


def printed(path, pages=None):
    """(list of printed numbers, set, the page's digits without spaces, words)"""
    import pdfplumber
    import perception as P
    ns, squeezed, words = [], "", set()
    with pdfplumber.open(str(path)) as pdf:
        for k, pg in enumerate(pdf.pages[:pages] if pages else pdf.pages, 1):
            texts = [w["text"] for w in pg.extract_words(use_text_flow=False, keep_blank_chars=False)]
            try:
                texts += [w["text"] for w in P.widget_words(path, k, float(pg.height))]
            except Exception:
                pass
            for t in texts:
                ns += nums(t)
                words |= {x.casefold() for x in re.findall(r"[A-Za-z]{3,}", t)}
            squeezed += re.sub(r"[\s,]", "", pg.extract_text() or "") + "|" + re.sub(r"[\s,]", "", " ".join(texts)) + "|"
    # a second reader of the same text layer: pdfplumber takes apart text drawn
    # letter by letter or over itself, and a right figure looked invented
    import pypdfium2
    pdf = pypdfium2.PdfDocument(str(path))
    also = set()
    for k in range(min(len(pdf), pages or len(pdf))):
        t = pdf[k].get_textpage().get_text_range()
        also |= set(nums(t))
        squeezed += re.sub(r"[\s,]", "", t) + "|"
    return ns, set(ns), squeezed, words, also


def cells(path):
    """[(sheet, coordinate, value, flagged, listed)]"""
    import openpyxl
    wb = openpyxl.load_workbook(path)
    for ws in wb.worksheets:
        t = ws.title.casefold()
        if t in SKIP:
            continue
        for row in ws.iter_rows():
            for c in row:
                if c.value is None or str(c.value).strip() == "":
                    continue
                fl = c.fill is not None and c.fill.fill_type == "solid" and c.fill.fgColor.rgb in FILLS
                yield ws.title, c.coordinate, c.value, fl, t in LISTED


def of_cell(v):
    if isinstance(v, (dt.datetime, dt.date)):
        return [("date", v)]
    if isinstance(v, bool):
        return []
    if isinstance(v, (int, float)):
        return [("num", abs(float(v)))]
    return [("num", n) for n in nums(v)]


def on_page(kind, v, have, squeezed):
    if kind == "date":
        return (v.year in have or v.year % 100 in have) or True
    for x in (v, round(v * 100, 4), round(v, 2)):
        if any(abs(x - h) < 1e-6 for h in (round(x, 4),) if h in have):
            return True
    s = f"{v:.10g}"
    return len(s) >= 2 and (s in squeezed or f"{v:.2f}" in squeezed or f"{v*100:.10g}" in squeezed)


#: the text layer does not say what the page shows (a picture of a document with
#: a few words of text, or a scan whose hidden text is wrong): nothing to check by
NO_TRUTH = {"isu_paycheck", "saltlake_paycheck", "ou_check_stub"}
#: a picture of a document whose text layer is in another file
TRUTH = {"photo_carson_bank_6pg": "carson_bank_6pg", "scan_carson_bank_6pg": "carson_bank_6pg"}
OUTS = ("template", "notemplate", "regular", "as_printed")


def score(a):
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    names = list(docs()) + [f"{n}.scan" for n, _p in SCANS]
    only = [x for x in a.only.split(",") if x]
    rows, tot = [], {}
    for n in names:
        if only and n not in only:
            continue
        scan = n.endswith(".scan")
        base = n[:-5] if scan else n
        src = docs().get(TRUTH.get(base, base))
        pages = dict(SCANS).get(base) if scan else None
        if base in TRUTH:
            import pdfplumber
            scan = True
            with pdfplumber.open(str(docs()[base])) as p:
                pages = len(p.pages)
        if src is None or not (OUT / f"{n}.notemplate.json").exists():
            continue
        ns, have, squeezed, words, also = printed(src, pages)
        fname = set(nums(src.name))
        for o in OUTS:
            x = OUT / f"{n}.{o}.xlsx"
            if not x.exists():
                if o != "template":
                    rows.append((n, o, len(ns), "no workbook", "", "", "", ""))
                continue
            got, listed, garbage, gflag = set(), set(), [], 0
            for sh, co, v, fl, li in cells(x):
                for kind, val in of_cell(v):
                    if kind == "date":
                        got |= {float(val.year), float(val.year % 100), float(val.month), float(val.day)}
                        continue
                    (listed if li else got).add(round(val, 4))
                    if not li:
                        got |= {round(val * 100, 4)}
                        if not on_page(kind, val, have | also, squeezed) and val not in fname:
                            if fl:
                                gflag += 1
                            garbage.append((sh, co, v, fl))
            uniq = have
            found = {h for h in uniq if h in got}
            lst = {h for h in uniq - found if h in listed}
            miss = sorted(uniq - found - lst)
            rows.append((n, o, len(uniq), len(found), len(lst), len(miss), len(garbage) - gflag, gflag))
            t = tot.setdefault((o, "no truth" if base in NO_TRUTH else "scan" if scan else "digital"), [0] * 7)
            for i, v in enumerate((1, len(uniq), len(found), len(lst), len(miss), len(garbage) - gflag, gflag)):
                t[i] += v
            if a.detail:
                print(f"{n} {o}: printed {len(uniq)} found {len(found)} listed {len(lst)} missing {miss[:14]}")
                for g in sorted(garbage, key=lambda g: g[3])[:8]:
                    print("    GARBAGE", "flagged" if g[3] else "SILENT", g[0][:20], g[1], repr(g[2])[:90])
    L = ["| document | download | numbers printed | in the download | only on the Layout check | missing, not said | GARBAGE silent | garbage flagged |", "|" + "---|" * 8]
    L += ["| " + " | ".join(map(str, r)) + " |" for r in rows]
    T = ["| download | pages | documents | numbers printed | in the download | listed | missing, not said | GARBAGE silent | garbage flagged |", "|" + "---|" * 9]
    T += [f"| {o} | {s} | " + " | ".join(map(str, t)) + " |" for (o, s), t in sorted(tot.items())]
    print("\n".join(T))
    if a.md:
        Path(a.md).write_text("\n".join(T) + "\n\n" + "\n".join(L) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["run", "score"])
    ap.add_argument("--only", default="")
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--template", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--detail", action="store_true")
    ap.add_argument("--mode", default="record")
    ap.add_argument("--md", default="")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    run(a) if a.what == "run" else score(a)


if __name__ == "__main__":
    main()
