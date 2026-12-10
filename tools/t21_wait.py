r"""RUN T21: wait until a build folder holds N workbooks, or the time is up.

    python tools\t21_wait.py docs\t21_check\dev3 306 [--max 580]
"""
import argparse
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("folder")
ap.add_argument("count", type=int)
ap.add_argument("--max", type=float, default=580)
a = ap.parse_args()
t0 = time.time()
n = 0
while True:
    n = len(list(Path(a.folder).glob("*.xlsx")))
    if n >= a.count or time.time() - t0 > a.max:
        break
    time.sleep(3)
print(f"{n} of {a.count} workbooks after {time.time() - t0:.0f} s")
