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
docs/t19_input/Tests3); the source files are those the workbook names.

RUN T21 Phase 0B: a set is checked IN PARALLEL, one document per worker
process (tools/t21_pool.py; `--workers`, `--mem-mb`); the report is put back
in the serial order, so it is the same file. `--serial` is the old loop."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import pickle
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# T21 0B: --cache-dir (passed to workers by the environment) times a cold check
# without touching the warm cache.
CACHE = Path(os.environ.get("T21_PERC_CACHE") or ROOT / "local_docs" / "t20" / "perc")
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
    layer (as the job reads them); cached by the file's bytes. RUN T21 P4: a
    scan is read to the END, its second reading and the spots read again
    included (`two_readers.reconcile_perception`), as the job and its own
    self-check have it; the first reading alone called every corrected
    figure invented. Whether a reading is RIGHT is not this checker's
    question on a scan: tools/t21_twin_check.py asks the digital original."""
    boot()
    import perception as P
    import two_readers
    h = hashlib.sha256(path.read_bytes()).hexdigest()[:24]
    cp = CACHE / f"{h}_v{P.PERCEPTION_VERSION}.pkl"
    end = CACHE / f"{h}_v{P.PERCEPTION_VERSION}_r{two_readers.READING_VERSION}.pkl"
    if end.exists():
        return pickle.loads(end.read_bytes())["pages"]
    src = path
    if cp.exists():
        perc = pickle.loads(cp.read_bytes())
        if not any(w.get("origin") == "ocr" for p in perc["pages"] for w in p.get("words") or []):
            return perc["pages"]
        with contextlib.redirect_stdout(io.StringIO()):
            if path.suffix.lower() != ".pdf":
                from app.services.excel_organized import _image_as_pdf
                src = Path(_image_as_pdf(str(path)))
            two_readers.reconcile_perception(perc, str(src), None)
        _keep(end, perc)
        return perc["pages"]
    with contextlib.redirect_stdout(io.StringIO()):
        if path.suffix.lower() != ".pdf":
            from app.services.excel_organized import _image_as_pdf
            src = Path(_image_as_pdf(str(path)))
        perc = P.read_document(src)
        if any(p.get("needs_ocr") or p.get("pictures") for p in perc["pages"]):
            P.ocr_pages(perc, src)
    _keep(cp, perc)
    if any(w.get("origin") == "ocr" for p in perc["pages"] for w in p.get("words") or []):
        return pages_of(path)
    return perc["pages"]


def _keep(cp: Path, perc) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    tmp = cp.with_name(f"{cp.name}.{os.getpid()}.part")   # T21 0B: workers may race on one file
    tmp.write_bytes(pickle.dumps(perc))
    os.replace(tmp, cp)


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


def check_doc(name, d):
    """RUN T21 0B: one document (every download of it, and I17 between them)
    -> {per, lines, tot, twins}; plain JSON so a worker process can send it."""
    boot()
    import fidelity_invariants as FI
    out = {"per": {}, "lines": [], "tot": defaultdict(dict), "twins": []}
    books = {}
    for kind, (srcs, x) in d.items():
        srcs, x = [Path(s) for s in srcs], Path(x)
        if not srcs:
            out["lines"].append(f"== {x.name}: no source file found, skipped")
            continue
        try:
            res, wb = check_file(srcs, x, kind)
        except Exception as e:                  # one file, never the run
            out["lines"].append(f"== {x.name}: {type(e).__name__}: {str(e)[:120]}")
            continue
        books[kind] = wb
        out["per"][f"{name}.{kind}"] = {k: {"breaches": r["breaches"], "examples": r["examples"][:4]}
                                        for k, r in res.items()}
        if len(srcs) == 1:                  # F24: a scan against the digital copy it was made from
            plain, raw = _stem(srcs[0])
            ncols = max((len({c.column for c in FI.used_cells(ws)}) for ws in FI.doc_sheets(wb)), default=0)
            out["twins"].append([plain, kind, raw != plain, ncols, x.name])
        for k, r in res.items():
            out["tot"][kind][k] = out["tot"][kind].get(k, 0) + r["breaches"]
        out["lines"].append(table(f"{name} {kind} ({x.name})", res))
    if "organized" in books and "as_printed" in books:
        c = FI.cross(books["organized"], books["as_printed"])
        out["per"][f"{name}.I17"] = c
        out["tot"]["as_printed"]["I17"] = out["tot"]["as_printed"].get("I17", 0) + c["breaches"]
        if c["breaches"]:
            out["lines"].append(f"  I17  {c['breaches']:5}  {'; '.join(c['examples'][:3])[:150]}")
    out["tot"] = dict(out["tot"])
    return json.loads(json.dumps(out, default=str))     # the same plain data serial or parallel


def _check_task(t):
    return {"ok": True, "out": check_doc(t["name"], {k: (v[0], v[1]) for k, v in t["d"].items()})}


def run_set(a):
    boot()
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
    tasks = [{"i": i, "name": name, "d": {k: ([str(s) for s in srcs], str(x)) for k, (srcs, x) in d.items()}}
             for i, (name, _s, d) in enumerate(work)]
    if a.serial:
        got = [(t, _check_task(t)) for t in tasks]
    else:
        sys.path.insert(0, str(ROOT / "tools"))
        from t21_pool import run_pool
        got = list(run_pool(tasks, Path(__file__), workers=a.workers, mem_mb=a.mem_mb, timeout=3600))
    got.sort(key=lambda tr: tr[0]["i"])         # the report in the same order as the serial run
    for t, r in got:
        if not r.get("ok"):
            lines.append(f"== {t['name']}: FAILED {r.get('error')}")
            print(lines[-1], flush=True)
            continue
        o = r["out"]
        per.update(o["per"])
        lines.extend(o["lines"])
        for kind, d in o["tot"].items():
            tot[kind].update(d)
        for plain, kind, is_scan, ncols, xn in o["twins"]:
            twins[(plain, kind)].append((is_scan, ncols, xn))
        print(lines[-1] if lines else "", flush=True) if a.verbose else None
    # I4 across files: a scan uses no more columns than its digital copy (x1.25)
    for (plain, kind), xs in sorted(twins.items()):
        dig = [n for s, n, _x in xs if not s]
        for s, n, xn in xs:
            if s and dig and n > 1.25 * min(dig):
                tot[kind]["I4"] += 1
                lines.append(f"== I4 scan next to digital: {xn} {n} columns, the digital copy {min(dig)}")
    _ = openpyxl
    import fidelity_invariants as FI
    order = list(FI.INVARIANTS)               # T21: I21, I22 after I19 (I20 is `no_loss`, two builds)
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


def run_twins(a):
    """RUN T22 I29 TWIN: per twin pair (docs/twins.json) and download, the
    STRUCTURE differences between the scan's workbook and its digital twin's,
    by class (moved, of which to another column; split; joined; type/format;
    extra; missing) - every one a breach - and the READING differences listed
    separately with both readings (not breaches). Built from the frozen
    readings (tests/harness/twin_frozen.py): no OCR, no source file."""
    boot()
    sys.path.insert(0, str(ROOT / "tools"))
    import t22_scan_parity as T
    got = T.frozen_counts(keep_examples=True)
    L, tot = [], Counter()
    for name, d in got.items():
        for kind, r in d.items():
            k = "organized" if kind == "regular" else kind
            tot[k] += r["structure"]
            L.append(f"== {name} {k}: I29 {r['structure']} (moved {r['moved']}, other column {r['other_column']}, "
                     f"split {r['split']}, joined {r['joined']}, type/format {r['type_format']}, extra {r['extra']}, "
                     f"missing {r['missing']}); reading {r['reading']}")
            for ex in r["examples"]["reading"][:a.examples]:
                L.append(f"     reading: digital {ex[0]!r} / scan {ex[1]!r}")
    L.insert(0, "I29 | " + " | ".join(f"{k} {v}" for k, v in tot.items()))
    print("\n".join(L))
    if a.json:
        Path(a.json).write_text(json.dumps({"totals": {"I29": dict(tot)}, "pairs": got}, indent=1,
                                           ensure_ascii=False, default=str), encoding="utf-8")
    if a.md:
        Path(a.md).write_text("\n".join(L) + "\n", encoding="utf-8")
    return 0


def worker_loop_check():
    sys.path.insert(0, str(ROOT / "tools"))
    from t21_pool import worker_loop
    return worker_loop(_check_task)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", nargs="?")
    ap.add_argument("workbook", nargs="?")
    ap.add_argument("--kind", default="")
    ap.add_argument("--set", choices=["dev", "verify", "twins"], default="")
    ap.add_argument("--examples", type=int, default=5, help="--set twins: reading differences listed per pair")
    ap.add_argument("--only", type=int, default=0)
    ap.add_argument("--json", default="")
    ap.add_argument("--md", default="")
    ap.add_argument("--limits", default="")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--ap-dir", default="", help="--set dev: As Printed workbooks from this folder")
    ap.add_argument("--index-dir", default="", help="--set dev: another built set (P11: held out)")
    ap.add_argument("--org-dir", default="", help="--set dev: Organized workbooks from this folder")
    ap.add_argument("--words", default="", help="print the page words matching this pattern (no check)")
    ap.add_argument("--serial", action="store_true", help="T21 0B: --set in one process (the old loop)")
    ap.add_argument("--workers", type=int, default=0, help="T21 0B: --set workers (default: logical cores - 2)")
    ap.add_argument("--mem-mb", type=int, default=0, help="T21 0B: memory cap per worker")
    ap.add_argument("--cache-dir", default="", help="T21 0B: perception cache folder (cold timing)")
    if "--pool-worker" in sys.argv:
        return worker_loop_check()
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.cache_dir:
        global CACHE
        os.environ["T21_PERC_CACHE"] = a.cache_dir     # the workers inherit it
        CACHE = Path(a.cache_dir)
    if a.set == "twins":
        return run_twins(a)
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
