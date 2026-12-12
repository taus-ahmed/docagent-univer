"""RUN T21 P8: wait until a file exists (or a time limit), then print how many
.xlsx files a folder holds.

    backend\\.venv\\Scripts\\python.exe tools\\t21_wait_for.py <file> <folder> [seconds]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path


def main():
    target, folder = Path(sys.argv[1]), Path(sys.argv[2])
    limit = float(sys.argv[3]) if len(sys.argv) > 3 else 880
    start = time.time()
    while not target.exists() and time.time() - start < limit:
        time.sleep(15)
    n = len(list(folder.glob("*.xlsx"))) if folder.exists() else 0
    print(f"exists={target.exists()} waited={time.time() - start:.0f}s xlsx={n}")


if __name__ == "__main__":
    main()
