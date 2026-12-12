r"""RUN T21 7B (run 93, one-off): list a build folder's workbooks written in a
window of seconds before (and just after) a reference file's last write -
the builds that may have loaded an engine file while it was edited.

    python tools\t21_r93_mtimes.py docs\t21_check\dev123 backend\engine\as_printed.py --before 120 --after 30
"""
import argparse
import sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("folder")
ap.add_argument("ref")
ap.add_argument("--before", type=float, default=120)
ap.add_argument("--after", type=float, default=30)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ref = Path(a.ref).stat().st_mtime
hits = sorted((p.stat().st_mtime - ref, p.name) for p in Path(a.folder).glob("*.xlsx")
              if -a.before <= p.stat().st_mtime - ref <= a.after)
for d, n in hits:
    print(f"{d:+7.1f} s  {n}")
print(f"{len(hits)} workbooks in the window")
