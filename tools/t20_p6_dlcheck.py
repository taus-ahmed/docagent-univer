"""RUN T20 Phase 6: Download Excel WITHOUT a template through the route's own
builder (`excel_download.build_results_workbook`), once with this phase's
completeness note switched off and once on, for the stored records of a
golden folder (one workbook per document, plus one two-document batch). The
records get the perception of their source PDF (as a job stores it). Then
`tools/golden_diff.py OFF ON` must show only the Layout check sheet and the
Legend's first line. No model call.

    python tools/t20_p6_dlcheck.py docs/t20_check/p5_gold/v2 docs/t20_check/p6_dl
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
V2 = ROOT / "local_docs" / "blindset_v2"


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    from tests.harness import bootstrap as bs
    with contextlib.redirect_stdout(io.StringIO()):
        bs.bootstrap()
    import openpyxl
    import perception as P
    from blindset import run as B
    from app.services import excel_download as ED
    real = ED._completeness_without_template
    recs = {}
    for js in sorted(src.glob("*.notemplate.json")):
        name = js.name.split(".")[0]
        r = json.loads(js.read_text(encoding="utf-8"))["records"]
        pdf = V2 / f"{name}.pdf"
        if not r or not pdf.exists():
            print(f"{name}: skipped (no records or no source)")
            continue
        with contextlib.redirect_stdout(io.StringIO()):
            perc = P.read_document(pdf)
            if any(p.get("needs_ocr") for p in perc["pages"]):
                P.ocr_pages(perc, pdf)
        recs[name] = []
        for e in r:
            rec = B.Rec(f"{name}.pdf", e)
            rec.perception_json = P.pack(perc)
            recs[name].append(rec)
    jobs = dict(recs)
    names = sorted(recs)
    if len(names) >= 2:
        jobs["batch_" + "_".join(names[:2])] = recs[names[0]] + recs[names[1]]
    for side in ("off", "on"):
        d = out / side
        d.mkdir(parents=True, exist_ok=True)
        ED._completeness_without_template = real if side == "on" else (lambda *a, **k: None)
        for n, docs in jobs.items():
            with contextlib.redirect_stdout(io.StringIO()):
                wb = ED.build_results_workbook(docs, None, None, openpyxl)
            wb.save(d / f"{n}.notemplate.xlsx")
            if side == "on":
                t = getattr(wb, "_completeness", {})
                print(f"{n}: {t}")
    ED._completeness_without_template = real
    print(f"built {len(jobs)} x 2 in {out}")


if __name__ == "__main__":
    main()
