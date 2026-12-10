"""RUN T20 P10: the typographic-minus format, as the checker displays it."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "engine"))
sys.path.insert(0, str(ROOT / "backend"))
import as_printed as AP
import fidelity_invariants as FI
import organized_layout as OL
sys.stdout.reconfigure(encoding="utf-8")
for t in ["−£4.60", "−£24.00", "-£4.60", "£4.60", "–1,250.00", "1,250.00−", "(12.00)", "+5.00"]:
    v, f = OL.typed(t, "mdy", None)
    f2 = AP.printed_format(t, v, f, "mdy") if f else f
    print(repr(t), v, repr(f2), "shows", repr(FI.display(v, f2)) if f2 else "-")
