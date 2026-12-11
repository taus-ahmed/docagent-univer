"""RUN T21: copy from SRC into OUT the workbooks whose names are in LIKE
(a partial build), so a partial A/B can be compared folder against folder.

    backend\\.venv\\Scripts\\python.exe tools\\t21_pick.py SRC LIKE OUT"""
import shutil
import sys
from pathlib import Path

src, like, out = (Path(a) for a in sys.argv[1:4])
out.mkdir(parents=True, exist_ok=True)
n = 0
for f in like.glob("*.xlsx"):
    if (src / f.name).exists():
        shutil.copy2(src / f.name, out / f.name)
        n += 1
print("copied", n)
