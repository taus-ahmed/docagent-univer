"""RUN T21: per-invariant summary of t21_inv_delta between two checker JSONs.
    python tools\t21_inv_all.py A.json B.json I4 I5 I21 ..."""
import subprocess
import sys
from pathlib import Path
tool = str(Path(__file__).resolve().parent / "t21_inv_delta.py")
for inv in sys.argv[3:]:
    r = subprocess.run([sys.executable, tool, sys.argv[1], sys.argv[2], "--inv", inv, "--top", "3"],
                       capture_output=True)
    lines = r.stdout.decode("utf-8", "replace").splitlines()
    print(inv, "|", " / ".join(x.strip() for x in lines if "worse" in x.lower() or "better" in x)[:400])
