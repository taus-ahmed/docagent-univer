"""RUN T20: Organized and As Printed of every DEV document, as the download route builds them.

    backend\\.venv\\Scripts\\python.exe tools\\t20_dev_build.py [--out docs\\t20_check\\dev] [--match REGEX] [--force] [--kind as_printed]
    backend\\.venv\\Scripts\\python.exe tools\\t20_dev_build.py --changed-only engine\\x.py --out docs\\t21_check\\chg

No model call: both downloads are geometry only (`structure_result` with no
stored record reads the file itself, OCR for pages without a text layer, as the
route does for an old job). An existing workbook is not built again unless
--force. Writes <out>/<key>.regular.xlsx and <key>.as_printed.xlsx, <key> =
the file stem + 8 characters of its sha256, and <out>/index.json: key ->
source path.

RUN T21 Phase 0B: documents are built IN PARALLEL (tools/t21_pool.py), one
(document, download) per task in worker processes, workers = logical cores
- 2, memory capped per worker; a failed document is reported and the others
go on; a workbook is written to a .part file and renamed, so a dead worker
never leaves half a workbook. `--serial` keeps the one-process loop (the
identity reference). `--changed-only FILES`: build the fixed family-spread
sample (docs/t21_check/changed_sample.json, 40 documents) into --out and
print the checker's invariant counts for it; the FULL DEV set is rebuilt at
the end of each phase. `--log FILE`: the lines go there too."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from t21_pool import FLAG, default_workers, run_pool, worker_loop  # noqa: E402

SAMPLE = ROOT / "docs" / "t21_check" / "changed_sample.json"


def key_of(p: Path) -> str:
    return re.sub(r"[^\w\-]+", "_", p.stem)[:60] + "_" + hashlib.sha256(p.read_bytes()).hexdigest()[:8]


def resolve(rel: str) -> Path:
    p = Path(rel)
    return p if p.is_absolute() else ROOT / p


def family_sample(todo, n=40):
    """A fixed sample spread over every document family (its source folder):
    round-robin over the families, each in sha order, so it is the same on
    every run and every family is in it."""
    fam = {}
    for rel in todo:
        fam.setdefault(str(Path(rel).parent), []).append(rel)
    for k in fam:
        fam[k].sort(key=lambda r: key_of(resolve(r)).rsplit("_", 1)[1])
    out, i = [], 0
    while len(out) < min(n, len(todo)):
        for k in sorted(fam):
            if i < len(fam[k]) and len(out) < n:
                out.append(fam[k][i])
        i += 1
    return out


_engine = None


def _boot():
    global _engine
    if _engine is None:
        from tests.harness import bootstrap as bs
        with contextlib.redirect_stdout(io.StringIO()):
            bs.bootstrap()
        from app.services.excel_cells import _add_review_legend
        from app.services.excel_organized import structure_result
        try:
            from app.services import excel_ignore
        except ImportError:                      # P11: the baseline code has none
            excel_ignore = None
        _engine = (_add_review_legend, structure_result, excel_ignore)
        _apply_switches()
    return _engine


SET_ENV = "T21_BUILD_SET"


def _apply_switches():
    """RUN T21 7B (run 104): `--set module.NAME=True|False` (comma list in the
    environment, so every worker process sets the same switches); the engine
    files are not changed, so a build never runs on a half-flipped file."""
    import importlib
    for s in filter(None, os.environ.get(SET_ENV, "").split(",")):
        name, val = s.split("=", 1)
        mod, attr = name.strip().rsplit(".", 1)
        m = importlib.import_module(mod)
        if not hasattr(m, attr):
            raise SystemExit(f"no switch {name}")
        v = val.strip()
        # RUN T22 D2: a number sets a threshold (the 20 percent sensitivity check)
        setattr(m, attr, v == "True" if v in ("True", "False") else float(v))


def build_one(task):
    """One (document, download) -> {ok, error}; writes <out>/<key>.<rend>.xlsx."""
    add_legend, structure_result, excel_ignore = _boot()
    p, rend, x = resolve(task["rel"]), task["rend"], Path(task["xlsx"])
    with contextlib.redirect_stdout(io.StringIO()):
        wb, n, missed = structure_result([(p.name, None, str(p))], renderer=rend)
        if n:
            add_legend(wb, [])
    if not n:
        return {"ok": False, "error": f"not laid out {[m[2] for m in missed][:2]}"}
    tmp = x.with_name(x.name + ".part")
    with open(tmp, "wb") as fh:
        if excel_ignore:
            excel_ignore.save(wb, fh)            # as the route saves it (RUN T20 P5)
        else:
            wb.save(fh)
    tmp.replace(x)
    return {"ok": True}


def _serial(t):
    t0 = time.time()
    try:
        r = build_one(t)
    except Exception as e:                       # one document, never the run
        r = {"ok": False, "error": f"{type(e).__name__}: {str(e)[:120]}"}
    r["secs"] = round(time.time() - t0, 1)
    return r


def main():
    if FLAG in sys.argv:
        return worker_loop(build_one)
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "t20_check" / "dev"))
    ap.add_argument("--match", default="")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--kind", choices=["regular", "as_printed", ""], default="",
                    help="build only this download (RUN T20 P1: the phase touches one)")
    ap.add_argument("--list", default="",
                    help="RUN T20 P11: a JSON list of source paths instead of the DEV side")
    ap.add_argument("--serial", action="store_true", help="T21 0B: one process, the old loop")
    ap.add_argument("--workers", type=int, default=0, help="default: logical cores - 2")
    ap.add_argument("--mem-mb", type=int, default=0, help="memory cap per worker (default: RAM shared out, <= 4096)")
    ap.add_argument("--timeout", type=int, default=3600, help="seconds per (document, download)")
    ap.add_argument("--changed-only", default="",
                    help="comma list of changed engine files: build the fixed family sample, then check it")
    ap.add_argument("--first", type=int, default=0, help="only the first N documents of the list (timing)")
    ap.add_argument("--log", default="")
    ap.add_argument("--set", action="append", default=[],
                    help="RUN T21 7B: module.NAME=True|False, in every worker (engine files unchanged)")
    a = ap.parse_args()
    if a.set:
        os.environ[SET_ENV] = ",".join(a.set)
    sys.stdout.reconfigure(encoding="utf-8")
    logf = open(a.log, "a", encoding="utf-8") if a.log else None

    def say(s):
        print(s, flush=True)
        if logf:
            logf.write(s + "\n")
            logf.flush()
    if a.list:
        todo = json.loads(Path(a.list).read_text(encoding="utf-8"))
    else:
        todo = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))["dev"]
    if a.changed_only:
        if not SAMPLE.exists():
            SAMPLE.parent.mkdir(parents=True, exist_ok=True)
            SAMPLE.write_text(json.dumps(family_sample(todo), indent=1), encoding="utf-8")
        todo = json.loads(SAMPLE.read_text(encoding="utf-8"))
        say(f"changed-only ({a.changed_only}): the fixed family sample, {len(todo)} documents")
    if a.first:
        todo = todo[:a.first]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ix_path = out / "index.json"
    index = json.loads(ix_path.read_text(encoding="utf-8")) if ix_path.exists() else {}
    tasks = []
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
            tasks.append({"rel": rel, "rend": rend, "xlsx": str(x), "key": k, "size": p.stat().st_size})
    ix_path.write_text(json.dumps(index, indent=1), encoding="utf-8")
    tasks.sort(key=lambda t: -t["size"])         # the big ones first: a shorter tail
    t_all = time.time()
    done = fail = 0
    if a.serial:
        workers = 1
        results = ((t, _serial(t)) for t in tasks)
    else:
        workers = a.workers or default_workers()
        results = run_pool(tasks, Path(__file__), workers=workers, mem_mb=a.mem_mb, timeout=a.timeout)
    for t, r in results:
        if r.get("ok"):
            done += 1
        else:
            fail += 1
            say(f"{t['key']} {t['rend']}: FAILED {r.get('error')}")
        if r.get("secs", 0) > 60:
            say(f"{t['key']} {t['rend']}: {r['secs']:.0f} s")
    secs = time.time() - t_all
    say(f"built {done}, failed {fail}, index {len(index)}; {len(tasks)} builds in {secs:.0f} s "
        f"({60 * len(tasks) / max(secs, 1e-9):.1f}/min, {'serial' if a.serial else f'{workers} workers'})")
    if a.changed_only:
        cmd = [sys.executable, str(ROOT / "tools" / "fidelity_check.py"), "--set", "dev",
               "--index-dir", str(out), "--limits", "none"]
        if a.serial:
            cmd.append("--serial")
        chk = subprocess.run(cmd, capture_output=True)
        say(chk.stdout.decode("utf-8", "replace")[-3000:])
    return int(bool(fail))


if __name__ == "__main__":
    sys.exit(main())
