r"""RUN T21 (run 100): wait until DIR holds at least N files (poll every 20 s),
then print the count. A helper for background builds.

    backend\.venv\Scripts\python.exe tools\t21_wait_count.py DIR N
"""
import sys
import time
from pathlib import Path

d, n = Path(sys.argv[1]), int(sys.argv[2])
while not d.exists() or sum(1 for _ in d.iterdir()) < n:
    time.sleep(20)
print("count", sum(1 for _ in d.iterdir()))
