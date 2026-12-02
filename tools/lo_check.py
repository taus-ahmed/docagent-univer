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
                RUN T13: `clipped` - text in the PDF outside its cell's clip
                (cut at the bottom or side; `clipped_text`); a tall cell
                printed across a page break (top on one page, bottom on
                the next) is listed as `page_split`, not cut. The Layout
                check sheet is converted and checked too (`check`).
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
        # RUN T13 (W1): the Layout check sheet the download adds, checked too
        wb = openpyxl.Workbook()
        from app.services.excel_as_printed import write_layout_check
        write_layout_check(wb.active, [(name, ld)])
        f = out / f"{safe(name)}__chk.xlsx"
        wb.save(f)
        files["check"] = f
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


#: a glyph less than this share inside its cell's clip is cut (a line
#: clipped through its middle reads as cut)
CUT_FRACTION = 0.8


def clipped_text(pdf: Path) -> list:
    """RUN T13 (W1): text LibreOffice wrote but clipped away. LibreOffice
    writes every glyph of a cell and clips the cell's text to the cell (a
    `re W n` clip path around the text), so a wrapped label taller than its
    row is still in the PDF's text, only outside its clip. Each glyph is
    checked against the clip in force when it was drawn: less than half of
    it inside = cut. One entry per clip (one cell) holding a cut glyph:
    page, the text shown and the text cut. Read from the PDF only - nothing
    from the workbook or the layout."""
    from pdfminer.converter import PDFPageAggregator
    from pdfminer.layout import LAParams, LTChar
    from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
    from pdfminer.pdfpage import PDFPage
    from pdfminer.utils import apply_matrix_pt

    class Interp(PDFPageInterpreter):
        clip = None

        def get_current_state(self):
            return (*super().get_current_state(), self.clip)

        def set_current_state(self, state):
            super().set_current_state(state[:3])
            self.clip = state[3] if len(state) > 3 else None

        def _clip_now(self):
            pts = [apply_matrix_pt(self.ctm, (seg[-2], seg[-1]))
                   for seg in self.curpath if len(seg) >= 3]
            if not pts:
                return
            box = (min(p[0] for p in pts), min(p[1] for p in pts),
                   max(p[0] for p in pts), max(p[1] for p in pts))
            if self.clip is not None:
                c = self.clip
                box = (max(box[0], c[0]), max(box[1], c[1]), min(box[2], c[2]), min(box[3], c[3]))
            self.clip = box

        def do_W(self):
            self._clip_now()

        def do_W_a(self):
            self._clip_now()

    class Dev(PDFPageAggregator):
        interp = None
        seen = None

        def render_char(self, *a, **k):
            adv = super().render_char(*a, **k)
            ch = self.cur_item._objs[-1] if self.cur_item._objs else None
            if isinstance(ch, LTChar) and ch.get_text().strip():
                self.seen.append((ch, self.interp.clip))
            return adv

    out = []
    rm = PDFResourceManager()
    with open(pdf, "rb") as fh:
        for pno, page in enumerate(PDFPage.get_pages(fh), start=1):
            dev = Dev(rm, laparams=LAParams())
            it = Interp(rm, dev)
            dev.interp, dev.seen = it, []
            it.process_page(page)
            cells = {}
            for ch, clip in dev.seen:
                if clip is None:
                    continue
                w, h = max(ch.x1 - ch.x0, 0.01), max(ch.y1 - ch.y0, 0.01)
                ix = max(0.0, min(ch.x1, clip[2]) - max(ch.x0, clip[0]))
                iy = max(0.0, min(ch.y1, clip[3]) - max(ch.y0, clip[1]))
                cut = (ix * iy) / (w * h) < CUT_FRACTION
                e = cells.setdefault(clip, {"shown": [], "cut": []})
                e["cut" if cut else "shown"].append(ch)
            for clip, e in cells.items():
                if not e["cut"]:
                    continue

                def text(chs):
                    chs = sorted(chs, key=lambda c: (-round(c.y0), c.x0))
                    s, last = "", None
                    for c in chs:
                        if last is not None and (abs(c.y0 - last.y0) > 2 or c.x0 - last.x1 > 1.5):
                            s += " "
                        s += c.get_text()
                        last = c
                    return s.strip()
                out.append({"page": pno, "shown": text(e["shown"])[:80],
                            "cut": text(e["cut"])[:80]})
    # a tall cell crossing a printed page break: LibreOffice prints its top
    # on one page and its bottom on the next, each clipped to its page -
    # the text shown on one page is the text cut on the other. Printed
    # whole across the break, nothing lost: marked `split`, not counted cut
    norm = lambda t: re.sub(r"\s+", "", t)
    for a in out:
        for b in out:
            if b["page"] == a["page"] + 1 and norm(a["cut"]) == norm(b["shown"])                     and norm(a["shown"]) == norm(b["cut"]):
                a["split"] = b["split"] = True
    return out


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
            "pages": n, "page_sizes": sizes, **_clips(pdf)}


def _clips(pdf):
    cl = clipped_text(pdf)
    return {"clipped": [c for c in cl if not c.get("split")],
            "page_split": [c for c in cl if c.get("split")]}


def main():
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--doc", default="")
    ap.add_argument("--no-lo", action="store_true")
    ap.add_argument("--part", default="", help="K/N: only every N-th document from the K-th "
                    "(1-based), so a run fits a time limit; give each part its own OUT_DIR")
    a = ap.parse_args()
    import layout_snapshot as LS
    out = Path(a.out)
    xdir = out / "xlsx"
    xdir.mkdir(parents=True, exist_ok=True)
    res, allfiles = {}, []
    k_n = [int(x) for x in a.part.split("/")] if a.part else None
    for i, (name, perc, err) in enumerate(LS.perceptions()):
        if a.doc and a.doc not in name:
            continue
        if k_n and i % k_n[1] != k_n[0] - 1:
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
                                   "open_error": 0, "clipped": 0, "clipped_docs": 0,
                                   "page_split": 0})
            t["docs"] += 1
            t["short"] += len(v["short"])
            t["short_docs"] += bool(v["short"])
            t["cut_text"] += len(v["cut_text"])
            t["contrast"] += len(v["contrast"])
            t["hashes"] += v.get("hashes", 0) or 0
            t["hash_docs"] += bool(v.get("hashes"))
            t["open_error"] += bool(v.get("open_error"))
            t["clipped"] += len(v.get("clipped") or [])
            t["clipped_docs"] += bool(v.get("clipped"))
            t["page_split"] += len(v.get("page_split") or [])
    print("TOTAL", json.dumps(tot))
    print("errors", [n for n, r in res.items() if "error" in r])
    (out / "summary.json").write_text(json.dumps({"total": tot, "docs": res}, indent=1,
                                                 default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
