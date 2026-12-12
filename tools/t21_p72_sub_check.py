r"""RUN T21 run 72: the checker's invariant totals for the SAME documents in two
built folders. The document set is AFTER_DIR's index.json; BEFORE_DIR's
workbooks of those documents are copied into a scratch folder with that index.

    backend\.venv\Scripts\python.exe tools\t21_p72_sub_check.py BEFORE_DIR AFTER_DIR ORG_DIR CACHE_DIR OUT_DIR
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / "backend" / ".venv" / "Scripts" / "python.exe"


def check(folder, org, cache, md):
    out = subprocess.run([str(PY), str(ROOT / "tools" / "fidelity_check.py"), "--set", "dev",
                          "--index-dir", str(folder), "--ap-dir", str(folder), "--org-dir", str(org),
                          "--cache-dir", str(cache), "--md", str(md)], capture_output=True)
    if out.returncode:
        print(out.stdout.decode("utf-8", "replace")[-2000:], out.stderr.decode("utf-8", "replace")[-2000:])
    rows = {}
    for line in md.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^(I\d+) \| (\d+) \| (\d+)$", line)
        if m:
            rows[m.group(1)] = (int(m.group(2)), int(m.group(3)))
    return rows


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    before, after, org, cache, out = map(Path, sys.argv[1:6])
    sub = out / "before_sub"
    sub.mkdir(parents=True, exist_ok=True)
    shutil.copy(after / "index.json", sub / "index.json")
    for f in after.glob("*.xlsx"):
        shutil.copy(before / f.name, sub / f.name)
    a = check(sub, org, cache, out / "before_sub.md")
    b = check(after, org, cache, out / "after_sub.md")
    diff = 0
    for k in sorted(set(a) | set(b), key=lambda s: int(s[1:])):
        if a.get(k) != b.get(k):
            diff += 1
            print(f"{k}: {a.get(k)} -> {b.get(k)}  (as_printed, organized)")
    print(f"invariants that differ: {diff}")


main()
