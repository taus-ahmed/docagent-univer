"""RUN T20 P5 attempt 2: DEV documents whose pages print a figure with a minus
after its currency sign (`$-1.00`) or a month-word date (`Sep 09, 2024`,
`9 Oct 2026`) - the two shapes this attempt's engine rules change.

usage: python tools/t20_p5b_docs.py   (prints counts per doc, then the keys)
"""
import json
import re
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fidelity_check as FC  # noqa: E402
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((ROOT / "docs/t20_check/dev/index.json").read_text(encoding="utf-8"))
sign = re.compile(r"^[$£€¥]-\d")
mon = re.compile(r"^[A-Za-z]{3,9}\.?$")
hits = []
for k, rel in sorted(ix.items()):
    p = Path(rel) if Path(rel).is_absolute() else ROOT / rel
    n = 0
    for pg in FC.pages_of(p):
        ws = [str(w.get("text") or "") for w in pg.get("words") or []]
        n += sum(1 for t in ws if sign.search(t))
        for i in range(len(ws) - 2):
            a, b, c = ws[i], ws[i + 1], ws[i + 2]
            if mon.match(a) and re.fullmatch(r"\d{1,2},", b) and re.fullmatch(r"\d{4}", c):
                n += 1
            elif re.fullmatch(r"\d{1,2}", a) and mon.match(b) and re.fullmatch(r"\d{4}", c):
                n += 1
    if n:
        hits.append(k)
        print(n, k)
print("docs:", len(hits))
(ROOT / "docs/t20_check/p5b_affected.json").write_text(json.dumps(hits, indent=1), encoding="utf-8")
