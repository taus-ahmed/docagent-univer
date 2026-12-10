"""RUN T20: the fidelity checker - any (source document, Organized / As Printed / Download Excel) pair.

    backend\\.venv\\Scripts\\python.exe tools\\fidelity_check.py SOURCE.pdf WORKBOOK.xlsx [--kind as_printed|organized|results]
    backend\\.venv\\Scripts\\python.exe tools\\fidelity_check.py --set dev     [--only N] [--json OUT] [--limits FILE]
    backend\\.venv\\Scripts\\python.exe tools\\fidelity_check.py --set verify  [--json OUT]

The invariants are measured from the page itself (backend/engine/fidelity_invariants.py):
the text layer, or the OCR words for a page without one (the same reading
the job does), with no knowledge of the document type. One table per file
and one score per invariant (breaches; lower is better).

Exit code: single-file mode exits 1 when any invariant has a breach; set mode
exits 1 when a total is above --limits (default docs/t20_check/limits.json
when it exists), 0 otherwise.

`--set dev`: the Organized and As Printed workbooks of every DEV document
(tools/t20_dev_build.py, docs/t20_check/dev), plus I17 per pair.
`--set verify`: the owner's verification downloads (docs/t20_input/verify,
docs/t19_input/Tests3); the source files are those the workbook names."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import pickle
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
CACHE = ROOT / "local_docs" / "t20" / "perc"
CHECK = ROOT / "docs" / "t20_check"
VERIFY = [ROOT / "docs" / "t20_input" / "verify", ROOT / "docs" / "t19_input" / "Tests3"]
_boot = False


def boot():
    global _boot
    if not _boot:
        from tests.harness import bootstrap as bs
        with contextlib.redirect_stdout(io.StringIO()):
            bs.bootstrap()
        _boot = True


def pages_of(path: Path) -> list:
    """The perception pages of a source file, OCR'd where there is no text
    layer (as the job reads them); cached by the file's bytes."""
    boot()
    import perception as P
    h = hashlib.sha256(path.read_bytes()).hexdigest()[:24]
    cp = CACHE / f"{h}_v{P.PERCEPTION_VERSION}.pkl"
    if cp.exists():
        return pickle.loads(cp.read_bytes())["pages"]
    src = path
    with contextlib.redirect_stdout(io.StringIO()):
        if path.suffix.lower() != ".pdf":
            from app.services.excel_organized import _image_as_pdf
            src = Path(_image_as_pdf(str(path)))
        perc = P.read_document(src)
        if any(p.get("needs_ocr") for p in perc["pages"]):
            P.ocr_pages(perc, src)
    CACHE.mkdir(parents=True, exist_ok=True)
    cp.write_bytes(pickle.dumps(perc))
    return perc["pages"]


def kind_of(path: Path) -> str:
    n = path.name.lower()
    return "as_printed" if "as_printed" in n else "organized" if ("organized" in n or "regular" in n) else "results"


def check_file(sources, wbp: Path, kind=None):
    boot()
    import openpyxl
    import fidelity_invariants as FI
    pages = []
    for i, s in enumerate(sources):
        for p in pages_of(s):
            q = dict(p)
            q["page"] = p["page"] if len(sources) == 1 else f"{i + 1}.{p['page']}"
            pages.append(q)
    wb = openpyxl.load_workbook(wbp)
    return FI.measure(pages, wb, names=[s.name for s in sources], kind=kind or kind_of(wbp), path=wbp), wb


def table(name, res):
    L = [f"== {name}"]
    for k, r in res.items():
        if r["breaches"]:
            L.append(f"  {k:4} {r['breaches']:5}  {'; '.join(r['examples'][:3])[:150]}")
    if len(L) == 1:
        L.append("  no breach")
    return "\n".join(L)


# ------------------------------------------------------------------ sets
def dev_items(only=0, ap_dir="", org_dir="", index_dir=""):
    """RUN T20 P1: `ap_dir` - the As Printed workbooks come from this folder
    (a phase that rebuilt only As Printed); Organized from docs/t20_check/dev.
    P11: `index_dir` - another built set (the held-out side): its index.json
    and, unless given, both downloads from it."""
    base = Path(index_dir) if index_dir else CHECK / "dev"
    ap_dir = ap_dir or (str(base) if index_dir else "")
    org_dir = org_dir or (str(base) if index_dir else "")
    ix = json.loads((base / "index.json").read_text(encoding="utf-8"))
    items = []
    for k, rel in sorted(ix.items()):
        src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
        wbs = {r: (Path(ap_dir) if ap_dir and r == "as_printed" else
                   Path(org_dir) if org_dir and r == "regular" else CHECK / "dev") / f"{k}.{r}.xlsx"
               for r in ("regular", "as_printed")}
        if all(x.exists() for x in wbs.values()):
            items.append((k, [src], wbs))
    if only:
        items = items[:only]
    return items


def _stem(s):
    s = Path(s).stem.lower()
    return re.sub(r"^(scan|photo|phone|scanned)_", "", s), s


def verify_items():
    import openpyxl
    split = json.loads((CHECK / "split.json").read_text(encoding="utf-8"))
    by_stem = {}
    for rel in split["dev"]:
        p = Path(rel) if Path(rel).is_absolute() else ROOT / rel
        by_stem.setdefault(p.stem.lower(), p)
    rx = re.compile(r"[\w .()\-]+\.(?:pdf|jpe?g|png|tiff?)", re.I)
    groups = defaultdict(dict)
    for folder in VERIFY:
        for x in sorted(folder.rglob("*.xlsx")):
            wb = openpyxl.load_workbook(x, read_only=True)
            names = []
            for ws in wb.worksheets:
                if ws.title in ("Layout check", "Legend") or ws.title == wb.sheetnames[0]:
                    for row in ws.iter_rows(values_only=True, max_row=300):
                        for c in row:
                            if isinstance(c, str):
                                for m in rx.findall(c):
                                    if m.strip() not in names:
                                        names.append(m.strip())
            srcs = [by_stem[Path(n).stem.lower()] for n in names if Path(n).stem.lower() in by_stem]
            job = re.match(r"job_(\d+)_[a-z_]+(?: \((\d+)\))?", x.name)
            gk = f"{job[1]}{'-' + job[2] if job and job[2] else ''}" if job else x.stem
            groups[gk][kind_of(x)] = (srcs, x)
    return groups


def run_set(a):
    boot()
    import fidelity_invariants as FI
    import openpyxl
    tot = {k: Counter() for k in ("as_printed", "organized", "results")}
    per = {}
    lines = []
    twins = defaultdict(list)
    if a.set == "dev":
        work = [(k, srcs, {("organized" if r == "regular" else r): (srcs, x) for r, x in wbs.items()})
                for k, srcs, wbs in dev_items(a.only, a.ap_dir, a.org_dir, a.index_dir)]
    else:
        work = [(g, None, d) for g, d in sorted(verify_items().items())]
    for name, _s, d in work:
        books = {}
        for kind, (srcs, x) in d.items():
            if not srcs:
                lines.append(f"== {x.name}: no source file found, skipped")
                continue
            try:
                res, wb = check_file(srcs, x, kind)
            except Exception as e:                  # one file, never the run
                lines.append(f"== {x.name}: {type(e).__name__}: {str(e)[:120]}")
                continue
            books[kind] = wb
            per[f"{name}.{kind}"] = {k: {"breaches": r["breaches"], "examples": r["examples"][:4]}
                                     for k, r in res.items()}
            if len(srcs) == 1:                  # F24: a scan against the digital copy it was made from
                plain, raw = _stem(srcs[0])
                ncols = max((len({c.column for c in FI.used_cells(ws)}) for ws in FI.doc_sheets(wb)), default=0)
                twins[(plain, kind)].append((raw != plain, ncols, x.name))
            for k, r in res.items():
                tot[kind][k] += r["breaches"]
            lines.append(table(f"{name} {kind} ({x.name})", res))
        if "organized" in books and "as_printed" in books:
            c = FI.cross(books["organized"], books["as_printed"])
            per[f"{name}.I17"] = c
            tot["as_printed"]["I17"] += c["breaches"]
            if c["breaches"]:
                lines.append(f"  I17  {c['breaches']:5}  {'; '.join(c['examples'][:3])[:150]}")
        print(lines[-1] if lines else "", flush=True) if a.verbose else None
    # I4 across files: a scan uses no more columns than its digital copy (x1.25)
    for (plain, kind), xs in sorted(twins.items()):
        dig = [n for s, n, _x in xs if not s]
        for s, n, xn in xs:
            if s and dig and n > 1.25 * min(dig):
                tot[kind]["I4"] += 1
                lines.append(f"== I4 scan next to digital: {xn} {n} columns, the digital copy {min(dig)}")
    _ = openpyxl
    order = [f"I{i}" for i in range(1, 20)]
    summ = ["invariant | " + " | ".join(k for k in tot if sum(tot[k].values())) ]
    for i in order:
        summ.append(f"{i} | " + " | ".join(str(tot[k][i]) for k in tot if sum(tot[k].values())))
    files = Counter(k.rsplit(".", 1)[1] for k in per)
    head = f"set {a.set}: files {dict(files)}"
    print(head)
    print("\n".join(summ))
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps({"totals": {k: dict(v) for k, v in tot.items()}, "files": per},
                                           indent=1, ensure_ascii=False), encoding="utf-8")
    if a.md:
        Path(a.md).write_text("\n".join([head, ""] + summ + [""] + lines) + "\n", encoding="utf-8")
    lim = Path(a.limits) if a.limits else CHECK / f"limits_{a.set}.json"
    if lim.exists():
        want = json.loads(lim.read_text(encoding="utf-8"))
        over = [(k, i, tot[k][i], n) for k, d in want.items() for i, n in d.items() if tot[k][i] > n]
        for k, i, have, n in over:
            print(f"ABOVE LIMIT: {k} {i} {have} > {n}")
        return int(bool(over))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", nargs="?")
    ap.add_argument("workbook", nargs="?")
    ap.add_argument("--kind", default="")
    ap.add_argument("--set", choices=["dev", "verify"], default="")
    ap.add_argument("--only", type=int, default=0)
    ap.add_argument("--json", default="")
    ap.add_argument("--md", default="")
    ap.add_argument("--limits", default="")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--ap-dir", default="", help="--set dev: As Printed workbooks from this folder")
    ap.add_argument("--index-dir", default="", help="--set dev: another built set (P11: held out)")
    ap.add_argument("--org-dir", default="", help="--set dev: Organized workbooks from this folder")
    ap.add_argument("--words", default="", help="print the page words matching this pattern (no check)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.set:
        return run_set(a)
    if a.words:                       # debugging a breach: the page words matching a pattern
        for p in pages_of(Path(a.source)):
            for w in p["words"]:
                if re.search(a.words, str(w["text"])):
                    print(p["page"], repr(w["text"]), round(w["x0"]), round(w["x1"]), round(w["top"]),
                          w.get("size"), w.get("bold"), w.get("origin"))
        return 0
    res, _wb = check_file([Path(a.source)], Path(a.workbook), a.kind or None)
    print(table(Path(a.workbook).name, res))
    return int(any(r["breaches"] for r in res.values()))


if __name__ == "__main__":
    sys.exit(main())
