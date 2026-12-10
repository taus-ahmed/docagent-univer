"""RUN T20 P5 attempt 2: printed_format and display for one token (debug).

usage: python tools/t20_p5b_fmt.py TOKEN [ORDER]
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend" / "engine"), str(ROOT)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    import as_printed as AP
    import organized_layout as OL
    import fidelity_invariants as FI
    t = sys.argv[1]
    order = sys.argv[2] if len(sys.argv) > 2 else None
    val, fmt = OL.typed(t, order, None)
    f2 = AP.printed_format(t, val, fmt, order) if fmt else fmt
    print(f"typed={val!r} fmt={fmt!r} printed_format={f2!r} shows={FI.display(val, f2)!r}")


if __name__ == "__main__":
    main()
