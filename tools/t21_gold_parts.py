"""RUN T21: the golden replay of the documents a regex file lists, in N parts at once.

    backend\\.venv\\Scripts\\python.exe tools\\t21_gold_parts.py <regex file> <out folder> [parts]

Each part logs to <out folder>_<k>.log; replay only (no model call). Waits for
every part and prints each part's exit code."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    rx = Path(sys.argv[1]).read_text(encoding="utf-8").strip()
    out = sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    procs = []
    for k in range(n):
        log = open(f"{out}_{k}.log", "wb")
        procs.append((k, log, subprocess.Popen(
            [sys.executable, str(ROOT / "tools" / "t18_golden.py"), "--out", out, "--mode", "replay",
             "--only", "v2", "--match", rx, "--part", f"{k}/{n}"],
            cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT)))
    for k, log, p in procs:
        rc = p.wait()
        log.close()
        print(f"part {k}: exit {rc}", flush=True)


if __name__ == "__main__":
    main()
