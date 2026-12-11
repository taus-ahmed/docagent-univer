"""RUN T21 Phase 4: the figures of a scan's workbook against the DIGITAL
original of the scan (its text layer), for every scanned DEV document that
has one on disk.

    backend\\.venv\\Scripts\\python.exe tools\\t21_twin_check.py DIR [DIR ...]

printed = figures (with three digits or a decimal point) the original's pages
(a DIR may be `A,B`: the first of them that holds the workbook) print that the scan covers; `missing` = of those, not in the workbook;
`extra` = figures in the workbook the original does not print. Both as
multisets, over the document's sheets (not Layout check / Legend). `amber` =
marked cells holding a figure. The same measure for every DIR, so before and
after are comparable; isu_paycheck's original has a garbled text layer and is
left out."""
from __future__ import annotations

import collections
import contextlib
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import t21_spot_try as ST  # noqa: E402

TOK = re.compile(r"\d[\d,]*\.\d+|\d[\d,]*|\.\d+")


def figs(text):
    for m in TOK.finditer(str(text)):
        t = m[0].replace(",", "").rstrip(".")
        if len(re.sub(r"\D", "", t)) >= 3 or "." in t:
            f = float(t)
            yield f"{f:.4f}"


def sheet_figs(path):
    from openpyxl import load_workbook
    import fidelity_invariants as FI
    bag, amber = collections.Counter(), 0
    for ws in load_workbook(path).worksheets:
        if ws.title in ("Layout check", "Legend"):
            continue
        for row in ws.iter_rows():
            for c in row:
                if c.value is None:
                    continue
                got = list(figs(FI.display(c.value, c.number_format) if not isinstance(c.value, str) else c.value))
                bag.update(got)
                amber += bool(got and c.comment is not None and "NEEDS REVIEW" in c.comment.text)
    return bag, amber


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ST._boot()
    import perception as P
    from t20_dev_build import key_of, resolve
    dirs = [Path(d) for d in sys.argv[1:]]
    rels = json.loads((ROOT / "docs/t21_check/scan_docs.json").read_text(encoding="utf-8"))
    tot = collections.defaultdict(collections.Counter)
    for rel in rels:
        tw = ST.twin(rel)
        if tw is None or "isu_paycheck" in rel:
            continue
        k = key_of(resolve(rel))
        with contextlib.redirect_stdout(io.StringIO()):
            dig = P.read_document(str(tw))
        dub = ROOT / "docs/t21_check/r29_doubt0" / f"{k}.json"
        src = json.loads(dub.read_text(encoding="utf-8"))
        # the original's pages the scan covers: best match by shared words
        want = collections.Counter()
        for p in src["pages"]:
            ws = {ST._norm(w["text"]) for w in p["words"]}
            q = max(dig["pages"], key=lambda q: len(ws & {ST._norm(w["text"]) for w in q.get("words") or []}))
            by = {w["id"]: w for w in q.get("words") or []}
            for ln in q.get("lines") or []:
                ids = ln.get("word_ids") or ln.get("words") or []
                for i in ids:
                    if i in by:
                        want.update(figs(by[i]["text"]))
        for kind in ("as_printed", "regular"):
            row = []
            for d in dirs:
                f = next((x for x in (Path(y) / f"{k}.{kind}.xlsx" for y in str(d).split(",")) if x.exists()), None)
                if f is None:
                    row.append("-")
                    continue
                have, amber = sheet_figs(f)
                miss, extra = sum((want - have).values()), sum((have - want).values())
                tot[(kind, str(d))].update(printed=sum(want.values()), missing=miss, extra=extra, amber=amber)
                row.append(f"{miss}/{extra}/{amber}")
            print(f"{k[:40]:40} {kind[:8]:8} printed {sum(want.values()):4}  missing/extra/amber  {'  ->  '.join(row)}")
    for (kind, d), c in sorted(tot.items()):
        print("TOTAL", kind, d, dict(c))


if __name__ == "__main__":
    main()
