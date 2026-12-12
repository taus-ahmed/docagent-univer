"""RUN T21 7B (run 87): undo t21_r87_patch2 (back to the per-field overlap)."""
import importlib.util
from pathlib import Path

here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("p2", here / "t21_r87_patch2.py")
src = (here / "t21_r87_patch2.py").read_text(encoding="utf-8")
ns = {"__file__": str(here / "t21_r87_patch2.py")}
exec(src.split("for a, b in rep:")[0].replace("p.write_text", "#"), ns)
p = ns["p"]
s = p.read_text(encoding="utf-8")
for a, b in ns["rep"]:
    assert s.count(b) == 1, b[:50]
    s = s.replace(b, a)
p.write_text(s, encoding="utf-8")
print("unpatched")
