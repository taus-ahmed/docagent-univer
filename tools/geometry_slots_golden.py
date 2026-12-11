"""Does a change to engine/geometry_slots.py change any output? (docs/CI_SPEED_MERGE_NOTES.md)

    backend\\.venv\\Scripts\\python.exe tools\\geometry_slots_golden.py --out OLD --rev 8bc17d0
    backend\\.venv\\Scripts\\python.exe tools\\geometry_slots_golden.py --out NEW
    backend\\.venv\\Scripts\\python.exe tools\\golden_diff.py OLD NEW

`--rev REV`: the engine of this checkout with geometry_slots.py AS IT IS IN
COMMIT REV; without it, the file on disk. Everything else is the same code, so
a difference between the two folders comes from geometry_slots.py alone.

Only committed files are used and no model is called:
  gold/      the 10 labelled documents, with and without a template, answered
             from tests/llm_cache in replay mode (a miss is an error)
  gold_all/  the same with GEOMETRY_SLOT_FILL=all: these documents are digital,
             so under the default (`scans`) geometry_slots reads none of them
  scans/     generated cheque scans (tests/fixtures/make_scan_variants.py) with
             the stub model of tests/test_multi_cheque.py: OCR pages, several
             records of one file on DOCUMENT_CONCURRENCY threads. Build them
             with --as-tests too: only then do the threads ask at once

Each document gives <name>.xlsx and the engine's records as <name>.json;
calls.json counts the readings of each file by `pages_of`."""
from __future__ import annotations

import argparse
import contextlib
import copy
import io
import json
import os
import subprocess
import sys
import threading
import time
import types
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "tools" / "blindset", ROOT / "tools", ROOT):
    sys.path.insert(0, str(p))

SCANS = ["scan_only_single", "mixed_digital_then_scan", "preocr_good", "scan_two_and_three_up",
         "scan_rotated_pages", "scan_batch_10pages"]


def use_revision(rev):
    """`import geometry_slots` gives the module as committed in `rev`."""
    src = subprocess.run(["git", "show", f"{rev}:backend/engine/geometry_slots.py"], cwd=ROOT,
                         capture_output=True, check=True).stdout.decode("utf-8")
    m = types.ModuleType("geometry_slots")
    m.__file__ = f"{rev}:geometry_slots.py"
    sys.modules["geometry_slots"] = m
    exec(compile(src, m.__file__, "exec"), m.__dict__)


def count_calls():
    """{file name: calls of pages_of / readings it caused}."""
    import geometry_slots as GS
    import perception as P
    calls, reads, inside, lock = Counter(), Counter(), threading.local(), threading.Lock()
    pages_of, read_document = GS.pages_of, P.read_document

    def counted_pages_of(file_path, wanted):
        with lock:
            calls[Path(file_path).name] += 1
        inside.on = True
        try:
            return pages_of(file_path, wanted)
        finally:
            inside.on = False

    def counted_read(path, *a, **k):
        if getattr(inside, "on", False):
            with lock:
                reads[Path(path).name] += 1
        return read_document(path, *a, **k)
    GS.pages_of, P.read_document = counted_pages_of, counted_read
    return calls, reads


def save(out, name, results, grid):
    import run as B
    failed = [str(r.error) for r in results if not r.success]
    if failed or not results:
        raise SystemExit(f"{name}: extraction failed: {failed}")
    eds = json.loads(json.dumps([dict(r.extracted_data or {}) for r in results], default=str))
    recs = [B.Rec(r.filename, e) for r, e in zip(results, eds)]
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.json").write_text(json.dumps(eds, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    with contextlib.redirect_stdout(io.StringIO()):
        if grid is None:
            B.write_notemplate(recs, out / f"{name}.xlsx")
        else:
            B.write_template(recs, grid, out / f"{name}.xlsx")
    return len(recs)


def gold(out):
    from tests.harness import bootstrap as bs
    from tests.harness import runner
    from tests.harness.llm_cache import LLMCache
    cache = LLMCache(mode="replay")
    cache.install()
    try:
        for f in sorted((bs.TESTS_DIR / "gold" / "labels").glob("*.json")):
            label = json.loads(f.read_text(encoding="utf-8"))
            for kind in ("template", "notemplate"):
                td, grid = None, None
                if kind == "template":
                    td, grid, _ = runner.build_template_data(label, "replay")
                t0 = time.perf_counter()
                results, _log = runner.run_pipeline(label, td)
                n = save(out, f"{f.stem}.{kind}", results, grid)
                print(f"{out.name}/{f.stem}.{kind}: {n} record(s), {time.perf_counter() - t0:.0f} s", flush=True)
    finally:
        cache.uninstall()
        print("cache", cache.stats, flush=True)


def scans(out, only):
    import extractor
    from tests import test_multi_cheque as MC
    made = out.parent / "scan_files"
    r = subprocess.run([sys.executable, str(MC.GENERATOR), "--out", str(made), "--repo", str(ROOT), "--verify"],
                       capture_output=True)
    if r.returncode:
        raise SystemExit(r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace"))
    entries = {v["file"][:-len(".pdf")]: v
               for v in json.loads((made / "manifest.json").read_text(encoding="utf-8"))["variants"]}
    for name in only:
        t0 = time.perf_counter()
        with contextlib.redirect_stdout(io.StringIO()):
            results = extractor.run_extraction(
                SimpleNamespace(llm=SimpleNamespace(extract=MC._honest_model(entries[name]))),
                made / f"{name}.pdf", copy.deepcopy(MC.TEMPLATE))
        n = save(out, name, results, MC.TEMPLATE["layout"])
        print(f"scans/{name}: {n} record(s), {time.perf_counter() - t0:.0f} s", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--rev", default="", help="commit whose geometry_slots.py is used (default: the file on disk)")
    ap.add_argument("--sets", default="gold,gold_all,scans")
    ap.add_argument("--scans", default=",".join(SCANS))
    ap.add_argument("--as-tests", action="store_true",
                    help="the readers as tests/conftest.py sets them (Tesseract, no independent readers): the records "
                         "of a scan then call pages_of from their threads, at once. With the default readers "
                         "(RapidOCR) only two_readers calls it, after the threads have ended")
    a = ap.parse_args()
    if a.as_tests:
        os.environ.update(OCR_ENGINE="tesseract", SCAN_INDEPENDENT_READERS="0")
    sys.stdout.reconfigure(encoding="utf-8")
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    if a.rev:
        use_revision(a.rev)
    import geometry_slots as GS
    from app.config import settings
    print("geometry_slots from", GS.__file__, flush=True)
    calls, reads = count_calls()
    out, sets = Path(a.out), a.sets.split(",")
    default = settings.GEOMETRY_SLOT_FILL
    if "gold" in sets:
        gold(out / "gold")
    if "gold_all" in sets:
        settings.GEOMETRY_SLOT_FILL = "all"
        try:
            gold(out / "gold_all")
        finally:
            settings.GEOMETRY_SLOT_FILL = default
    if "scans" in sets:
        scans(out / "scans", a.scans.split(","))
    table = {n: {"pages_of calls": calls[n], "file readings": reads[n]} for n in sorted(calls)}
    (out / "calls.json").write_text(json.dumps(table, indent=1), encoding="utf-8")
    print(json.dumps(table, indent=1), flush=True)


if __name__ == "__main__":
    main()
