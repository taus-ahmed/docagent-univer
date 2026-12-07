"""The backend suite, one process per test file, N at a time (RUN T16).

    backend\.venv\Scripts\python.exe tools\t16_suite.py --out C:\t16\suite --jobs 5
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=5)
    ap.add_argument("--match", default="")
    a = ap.parse_args()
    out = Path(a.out)
    (out / "tmp").mkdir(parents=True, exist_ok=True)
    files = [p for p in sorted((ROOT / "tests").rglob("test_*.py"),
                               key=lambda p: -p.stat().st_size)
             if "fixtures" not in p.parts and re.search(a.match, p.as_posix())]

    def one(p):
        rel = p.relative_to(ROOT).as_posix()
        log = out / (rel.replace("/", "__") + ".log")
        t = time.time()
        with log.open("wb") as f:
            try:
                rc = subprocess.run(
                    [sys.executable, "-m", "pytest", rel, "-q", "-p", "no:cacheprovider",
                     "--no-header", "-rfE", "--basetemp", str(out / "tmp" / log.stem)],
                    cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, timeout=5400,
                    env={**os.environ, "PYTHONIOENCODING": "utf-8"}).returncode
            except subprocess.TimeoutExpired:
                rc = -1
        txt = log.read_text(encoding="utf-8", errors="replace").strip().splitlines()
        last = txt[-1] if txt else ""
        with (out / "progress.txt").open("a", encoding="utf-8") as f:
            f.write(f"{rc} {time.time()-t:.0f}s {rel} | {last[:140]}\n")
        bad = [x for x in txt if x.startswith(("FAILED", "ERROR"))]
        return rc, rel, last, bad

    tot, bad = {}, []
    (out / "progress.txt").write_text("", encoding="utf-8")
    with ThreadPoolExecutor(a.jobs) as ex:
        for rc, rel, last, b in ex.map(one, files):
            for n, k in re.findall(r"(\d+) (passed|failed|skipped|xfailed|xpassed|errors?)", last):
                tot[k] = tot.get(k, 0) + int(n)
            bad += b if b else ([f"rc={rc} {rel}"] if rc not in (0, 5) else [])
    txt = f"{len(files)} files: {tot}\n" + "\n".join(bad) + "\nDONE\n"
    (out / "summary.txt").write_text(txt, encoding="utf-8")
    print(txt)
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
