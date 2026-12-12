"""RUN T21: wait (at most SECONDS) until a file is non-empty or a folder holds N files.

    python tools\\t21_wait_for.py --file PATH [--seconds 540]
    python tools\\t21_wait_for.py --dir FOLDER --count N [--seconds 540]

Prints what it saw when it stops; used while a background build runs."""
from __future__ import annotations

import argparse
import time
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="")
    ap.add_argument("--dir", default="")
    ap.add_argument("--count", type=int, default=0)
    ap.add_argument("--seconds", type=int, default=540)
    a = ap.parse_args()
    end = time.time() + a.seconds
    while True:
        done = False
        if a.file:
            p = Path(a.file)
            done = p.exists() and p.stat().st_size > 0
        if a.dir:
            n = len(list(Path(a.dir).glob("*"))) if Path(a.dir).exists() else 0
            done = done or (a.count and n >= a.count)
        if done or time.time() > end:
            break
        time.sleep(5)
    n = len(list(Path(a.dir).glob("*"))) if a.dir and Path(a.dir).exists() else -1
    print(f"done={bool(done)} files_in_dir={n}", flush=True)


if __name__ == "__main__":
    main()
