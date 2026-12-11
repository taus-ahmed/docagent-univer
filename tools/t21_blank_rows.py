"""RUN T21 Phase 4: As Printed's blank rows (AP4: a vertical gap over
BLANK_ROW_GAP x the line's size) on each scanned / photographed DEV page,
against the blank rows of the same page of its DIGITAL twin - the twin is
the truth of where the page leaves a gap.

An OCR line's `size` is its INK height (cap or ascender height to the
baseline); a text-layer line's size and box are its TYPE size (the em box).
The tried rule (`--try`) puts an OCR line in type terms first: em = ink /
CAP (cap height is about 0.7 of the type size, the fraction perception
already uses for a form field), its box widened by half the difference at
the top and at the bottom. Digital lines are never changed.

    backend\\.venv\\Scripts\\python.exe tools\\t21_blank_rows.py DOUBT_DIR CACHE_DIR [--show 20]
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

CAP = 0.7


def blanks(page, try_rule: bool, gap_k: float) -> list:
    """[line index after which As Printed leaves a blank row]."""
    import printed_rows as PR
    pw = {w["id"]: w for w in page.get("words") or []}
    lines = sorted(page.get("lines") or [], key=lambda ln: (ln["top"], ln["x0"]))
    if not lines:
        return []

    def body(ln):
        ws = [pw[i] for i in ln.get("word_ids") or [] if i in pw]
        if not ws:
            return ln
        return {"top": statistics.median(w["top"] for w in ws),
                "bottom": statistics.median(w["bottom"] for w in ws), "x0": ln["x0"]}

    def ocr(ln):
        ws = [pw[i] for i in ln.get("word_ids") or [] if i in pw]
        return bool(ws) and sum(w.get("origin") == "ocr" for w in ws) > len(ws) / 2

    out, last = [], None
    body_size = statistics.median(float(ln.get("size") or 0) for ln in lines) or 10.0
    for k, grp in enumerate(PR.group_rows([body(ln) for ln in lines])):
        top = min(lines[i]["top"] for i in grp)
        first = min(grp, key=lambda i: lines[i]["baseline"])
        size = float(lines[first].get("size") or body_size)
        bottom = max(lines[i]["bottom"] for i in grp)
        if try_rule and ocr(lines[first]):
            pad = (size / CAP - size) / 2
            top, bottom, size = top - pad, bottom + pad, size / CAP
        if last is not None and top - last > gap_k * size:
            out.append(k)
        last = bottom
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("doubt")
    ap.add_argument("cache")
    ap.add_argument("--show", type=int, default=20)
    a = ap.parse_args()
    os.environ["T21_PERC_CACHE"] = a.cache
    sys.stdout.reconfigure(encoding="utf-8")
    import fidelity_check as F
    import t21_spot_try as T
    T._boot()
    import as_printed as AP
    k = AP.BLANK_ROW_GAP
    tot = {"pages": 0, "twin": 0, "now": 0, "tried": 0, "now_off": 0, "tried_off": 0}
    rows = []
    for f in sorted(Path(a.doubt).glob("*.json")):
        rel = json.loads(f.read_text(encoding="utf-8"))["rel"]
        tw = T.twin(rel)
        if not tw:
            continue
        with contextlib.redirect_stdout(io.StringIO()):
            src = T.resolve(rel)
            sp = {p["page"]: p for p in F.pages_of(Path(src))}
            dp = {p["page"]: p for p in F.pages_of(Path(tw)) if T.digital_page(p)}
        for n, p in sp.items():
            if n not in dp or p.get("picture"):
                continue
            t, now, tried = len(blanks(dp[n], False, k)), len(blanks(p, False, k)), len(blanks(p, True, k))
            tot["pages"] += 1
            tot["twin"] += t
            tot["now"] += now
            tot["tried"] += tried
            tot["now_off"] += abs(now - t)
            tot["tried_off"] += abs(tried - t)
            rows.append((abs(tried - t), f.stem, n, t, now, tried))
    print("pages with a digital twin page", tot["pages"])
    print(f"blank rows: twin {tot['twin']}, scan now {tot['now']}, scan tried {tot['tried']}")
    print(f"sum |scan - twin| per page: now {tot['now_off']}, tried {tot['tried_off']}")
    print("worst pages (|tried - twin|, doc, page, twin, now, tried):")
    for r in sorted(rows, reverse=True)[:a.show]:
        print("  ", r)


if __name__ == "__main__":
    main()
