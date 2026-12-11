"""RUN T21: print the number of workbooks in a build folder every INTERVAL
seconds; stop when it reaches TARGET or stops growing for STALL seconds.

    backend\\.venv\\Scripts\\python.exe tools\\t21_wait_count.py DIR TARGET [INTERVAL] [STALL]"""
import sys
import time
from pathlib import Path

d, target = Path(sys.argv[1]), int(sys.argv[2])
step = int(sys.argv[3]) if len(sys.argv) > 3 else 180
stall = int(sys.argv[4]) if len(sys.argv) > 4 else 1800
last, since = -1, time.time()
while True:
    n = len(list(d.glob("*.xlsx"))) if d.exists() else 0
    if n != last:
        last, since = n, time.time()
        print(f"workbooks {n} / {target}", flush=True)
    if n >= target:
        break
    if time.time() - since > stall:
        print(f"STALLED at {n}", flush=True)
        break
    time.sleep(step)
