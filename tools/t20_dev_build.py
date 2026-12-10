"""RUN T20: Organized and As Printed of every DEV document, as the download route builds them.

    backend\\.venv\\Scripts\\python.exe tools\\t20_dev_build.py [--out docs\\t20_check\\dev] [--match REGEX] [--force] [--kind as_printed]

No model call: both downloads are geometry only (`structure_result` with no
stored record reads the file itself, OCR for pages without a text layer, as the
route does for an old job). One document per call; an existing workbook is
not built again unless --force. Writes <out>/<key>.regular.xlsx and
<key>.as_printed.xlsx, <key> = the file stem + 8 characters of its sha256, and
<out>/index.json: key -> source path."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def key_of(p: Path) -> str:
    return re.sub(r"[^\w\-]+", "_", p.stem)[:60] + "_" + hashlib.sha256(p.read_bytes()).hexdigest()[:8]


def resolve(rel: str) -> Path:
    p = Path(rel)
    return p if p.is_absolute() else ROOT / p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "t20_check" / "dev"))
    ap.add_argument("--match", default="")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--kind", choices=["regular", "as_printed", ""], default="",
                    help="build only this download (RUN T20 P1: the phase touches one)")
    ap.add_argument("--list", default="",
                    help="RUN T20 P11: a JSON list of source paths instead of the DEV side")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    from app.services.excel_cells import _add_review_legend
    from app.services.excel_organized import structure_result
    if a.list:
        todo = json.loads(Path(a.list).read_text(encoding="utf-8"))
    else:
        todo = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))["dev"]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ix_path = out / "index.json"
    index = json.loads(ix_path.read_text(encoding="utf-8")) if ix_path.exists() else {}
    done = fail = 0
    for rel in todo:
        if a.match and not re.search(a.match, rel):
            continue
        p = resolve(rel)
        k = key_of(p)
        index[k] = rel
        for rend in ((a.kind,) if a.kind else ("regular", "as_printed")):
            x = out / f"{k}.{rend}.xlsx"
            if x.exists() and not a.force:
                continue
            t = time.time()
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    wb, n, missed = structure_result([(p.name, None, str(p))], renderer=rend)
                    if n:
                        _add_review_legend(wb, [])
                if n:
                    try:
                        from app.services import excel_ignore
                    except ImportError:              # P11: the baseline code has none
                        excel_ignore = None
                    with open(x, "wb") as fh:
                        if excel_ignore:
                            excel_ignore.save(wb, fh)    # as the route saves it (RUN T20 P5)
                        else:
                            wb.save(fh)
                    done += 1
                else:
                    fail += 1
                    print(f"{k} {rend}: not laid out {[m[2] for m in missed][:2]}", flush=True)
            except Exception as e:             # one document, never the run
                fail += 1
                print(f"{k} {rend}: {type(e).__name__}: {str(e)[:120]}", flush=True)
            if time.time() - t > 60:
                print(f"{k} {rend}: {time.time() - t:.0f} s", flush=True)
        ix_path.write_text(json.dumps(index, indent=1), encoding="utf-8")
    print(f"built {done}, not laid out {fail}, index {len(index)}")


if __name__ == "__main__":
    main()
