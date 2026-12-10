"""RUN T20 P5: for cells of a workbook, what Excel shows and what the page prints
for the same value (I2 debugging).

usage: python tools/t20_p5_probe.py SOURCE WORKBOOK REF [REF ...]   (REF "A1" on the first sheet or "Sheet!A1")
"""
import contextlib
import datetime as dt
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend" / "engine"), str(ROOT)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    import openpyxl
    import perception as P
    import fidelity_invariants as FI
    with contextlib.redirect_stdout(io.StringIO()):
        pages = P.read_document(sys.argv[1])["pages"]
    wb = openpyxl.load_workbook(sys.argv[2])
    for ref in sys.argv[3:]:
        s, c = ref.rsplit("!", 1) if "!" in ref else (wb.worksheets[0].title, ref)
        ws = wb[s]
        x = ws[c]
        v = x.value
        print(f"{ref}: {v!r} fmt={x.number_format!r} shows={FI.display(v, x.number_format)!r}")
        hits = 0
        for p in pages:
            for ln in FI.page_lines(p.get("words") or []):
                ws_ = ln["words"]
                for i, w in enumerate(ws_):
                    t = str(w["text"])
                    ok = False
                    if isinstance(v, (int, float)):
                        a = FI.amount_value(t)
                        ok = a is not None and abs(abs(a) - abs(v)) < 0.005
                    elif isinstance(v, (dt.date, dt.datetime)):
                        ok = str(v.day) in t and (str(v.year) in t or str(v.year)[2:] in t)
                    if ok and hits < 4:
                        hits += 1
                        ctx = " ".join(str(z["text"]) for z in ws_[max(0, i - 2):i + 3])
                        print(f"   p{p.get('page')}: {t!r}   ctx: {ctx[:80]!r}")
        if not hits and isinstance(v, (int, float)) and v:
            key = str(int(abs(v)))
            for p in pages:
                for w in p.get("words") or []:
                    if key in str(w["text"]) and hits < 4:
                        hits += 1
                        print(f"   (substring) p{p.get('page')}: {w['text']!r} origin={w.get('origin')}")


if __name__ == "__main__":
    main()
