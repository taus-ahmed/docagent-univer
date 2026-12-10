"""RUN T20 Phase 3: Download Excel WITHOUT a template through the route's own
builder (`excel_download.build_results_workbook`), once with this phase's
width step and once with it switched off, for the stored records of a golden
folder (one workbook per document, plus one two-document batch). Then
`tools/golden_diff.py OFF ON` must show column widths only. No model call.

    python tools/t20_p3_dlcheck.py docs/t20_check/p3_gold/v2 docs/t20_check/p3_dl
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


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    from tests.harness import bootstrap as bs
    with contextlib.redirect_stdout(io.StringIO()):
        bs.bootstrap()
    import openpyxl
    from blindset import run as B
    from app.services import excel_download as ED
    real = ED._widths_without_template
    recs = {}
    for js in sorted(src.glob("*.notemplate.json")):
        name = js.name.split(".")[0]
        r = json.loads(js.read_text(encoding="utf-8"))["records"]
        if r:
            recs[name] = [B.Rec(f"{name}.pdf", e) for e in r]
    jobs = {n: v for n, v in recs.items()}
    names = sorted(recs)
    if len(names) >= 2:
        jobs["batch_" + "_".join(names[:2])] = recs[names[0]] + recs[names[1]]
    for side in ("off", "on"):
        d = out / side
        d.mkdir(parents=True, exist_ok=True)
        ED._widths_without_template = real if side == "on" else (lambda wb, _sd: wb)
        for n, docs in jobs.items():
            with contextlib.redirect_stdout(io.StringIO()):
                wb = ED.build_results_workbook(docs, None, None, openpyxl)
            wb.save(d / f"{n}.notemplate.xlsx")
    ED._widths_without_template = real
    print(f"built {len(jobs)} x 2 in {out}")


if __name__ == "__main__":
    main()
