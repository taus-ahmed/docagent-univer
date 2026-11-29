"""RUN T7b (stage 1): the readability checks on every corpus document, in
both Organized layouts (As Printed and Regular).

    backend\\.venv\\Scripts\\python.exe tools\\lo_check.py OUT_DIR [--doc NAME] [--no-lo]

Per document and layout:
  * computed  - number / date cells whose spanned width is less than the
                formatted text needs (`excel_fit.short_numbers`), text cells
                cut by a full neighbour (`text_overflow`), values on a fill
                with contrast under 4.5 (`low_contrast`)
  * LibreOffice - the workbook converted to PDF by soffice (headless); the
                PDF text searched for `###`; a conversion that produces no
                PDF is an open error. Page count and page size recorded.
Scan pages are read by OCR first (local Tesseract, as the download does),
cached under local_docs/t7b/ocr_cache.
Writes OUT_DIR/summary.json.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import io
import json
import pickle
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))

SOFFICE = r"C:\Program Files\LibreOffice\program\soffice.exe"
OCR_CACHE = ROOT / "local_docs" / "t7b" / "ocr_cache"


def safe(name) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name)[-90:]


def with_ocr(name, perc):
    import perception as P
    import layout_snapshot as LS
    if not any(p.get("needs_ocr") for p in perc.get("pages") or []):
        return perc
    path = dict(LS.documents()).get(name)
    if path is None:
        return perc
    OCR_CACHE.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256(Path(path).read_bytes()).hexdigest()[:24] + f"_v{P.PERCEPTION_VERSION}"
    cp = OCR_CACHE / f"{h}.pkl"
    if cp.exists():
        return pickle.loads(cp.read_bytes())
    P.ocr_pages(perc, path)
    cp.write_bytes(pickle.dumps(perc))
    return copy.deepcopy(perc)


def build(name, perc, out: Path):
    import openpyxl
    import as_printed as AP
    import structure_engine as S
    from app.services.excel_as_printed import write_as_printed
    from app.services.excel_organized import write_layout
    files = {}
    ld = AP.build(perc, name)
    if ld.get("sheets"):
        wb = openpyxl.Workbook()
        write_as_printed(wb.active, ld)
        f = out / f"{safe(name)}__ap.xlsx"
        wb.save(f)
        files["as_printed"] = f
    lay = S.layout_document(perc)
    if lay["pages"]:
        wb = openpyxl.Workbook()
        write_layout(wb.active, lay, filename=name)
        f = out / f"{safe(name)}__reg.xlsx"
        wb.save(f)
        files["regular"] = f
    return files


def computed(path):
    import openpyxl
    from app.services import excel_fit as F
    ws = openpyxl.load_workbook(path).active
    return {"short": F.short_numbers(ws), "cut_text": F.text_cut(ws),
            "contrast": F.low_contrast(ws),
            "orientation": ws.page_setup.orientation,
            "fit_width": ws.page_setup.fitToWidth if ws.sheet_properties.pageSetUpPr
            and ws.sheet_properties.pageSetUpPr.fitToPage else None}


def convert(files, pdf_dir: Path):
    pdf_dir.mkdir(parents=True, exist_ok=True)
    files = [str(f) for f in files]
    for i in range(0, len(files), 40):
        subprocess.run([SOFFICE, "--headless", "--norestore", "--convert-to", "pdf",
                        "--outdir", str(pdf_dir)] + files[i:i + 40],
                       capture_output=True, timeout=1800)


def lo_result(xlsx: Path, pdf_dir: Path):
    import pdfplumber
    pdf = pdf_dir / (xlsx.stem + ".pdf")
    if not pdf.exists():
        return {"open_error": True}
    with pdfplumber.open(pdf) as d:
        text = "\n".join((p.extract_text() or "") for p in d.pages)
        sizes = sorted({(round(p.width), round(p.height)) for p in d.pages})
        # pages a column spilled to: LibreOffice prints across, then down;
        # fit-to-width keeps every page holding the first column
        n = len(d.pages)
    # LibreOffice shows a value too wide for its cell as a run of `#` alone;
    # a printed `TIN####0000` is the page's own text, not counted
    return {"open_error": False, "hashes": sum(1 for t in text.split() if re.fullmatch(r"#{2,}", t)),
            "pages": n, "page_sizes": sizes}


def main():
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--doc", default="")
    ap.add_argument("--no-lo", action="store_true")
    a = ap.parse_args()
    import layout_snapshot as LS
    out = Path(a.out)
    xdir = out / "xlsx"
    xdir.mkdir(parents=True, exist_ok=True)
    res, allfiles = {}, []
    for name, perc, err in LS.perceptions():
        if a.doc and a.doc not in name:
            continue
        if perc is None:
            res[name] = {"error": err}
            continue
        try:
            perc = with_ocr(name, perc)
            files = build(name, perc, xdir)
        except Exception as e:                        # one document, never the run
            res[name] = {"error": f"{type(e).__name__}: {e}"[:200]}
            continue
        res[name] = {}
        for k, f in files.items():
            res[name][k] = {"file": f.name, **computed(f)}
            allfiles.append(f)
        print(name, {k: len(v["short"]) for k, v in res[name].items()}, flush=True)
    if not a.no_lo:
        convert(allfiles, out / "pdf")
        for name, r in res.items():
            for k, v in r.items():
                if isinstance(v, dict) and "file" in v:
                    v.update(lo_result(xdir / v["file"], out / "pdf"))
    tot = {}
    for r in res.values():
        for k, v in r.items():
            if not isinstance(v, dict):
                continue
            t = tot.setdefault(k, {"docs": 0, "short": 0, "short_docs": 0, "cut_text": 0,
                                   "contrast": 0, "hashes": 0, "hash_docs": 0,
                                   "open_error": 0})
            t["docs"] += 1
            t["short"] += len(v["short"])
            t["short_docs"] += bool(v["short"])
            t["cut_text"] += len(v["cut_text"])
            t["contrast"] += len(v["contrast"])
            t["hashes"] += v.get("hashes", 0) or 0
            t["hash_docs"] += bool(v.get("hashes"))
            t["open_error"] += bool(v.get("open_error"))
    print("TOTAL", json.dumps(tot))
    print("errors", [n for n, r in res.items() if "error" in r])
    (out / "summary.json").write_text(json.dumps({"total": tot, "docs": res}, indent=1,
                                                 default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
