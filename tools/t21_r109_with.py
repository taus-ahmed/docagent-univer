r"""RUN T21 7B (run 109): run any checker tool with checker switches set, so a
switch that ships OFF can be traced without editing the file.

    python tools\t21_r109_with.py --cache docs\t21_check\cache26 C31_CORE_LEVEL=True -- tools\t21_r95_i5_trace.py ARGS...
"""
import os
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "backend"))
sys.stdout.reconfigure(encoding="utf-8")
argv = sys.argv[1:]
cut = argv.index("--")
mine, rest = argv[:cut], argv[cut + 1:]
sets = []
i = 0
while i < len(mine):
    if mine[i] == "--cache":
        os.environ["T21_PERC_CACHE"] = str(Path(mine[i + 1]).resolve())
        i += 2
        continue
    sets.append(mine[i])
    i += 1
import fidelity_check as F  # noqa: E402
F.boot()
import fidelity_invariants as FI  # noqa: E402
for s in sets:
    name, val = s.split("=", 1)
    setattr(FI, name, {"True": True, "False": False}.get(val, val))
    print(f"[with] {name} = {getattr(FI, name)}")
sys.argv = rest
runpy.run_path(rest[0], run_name="__main__")
