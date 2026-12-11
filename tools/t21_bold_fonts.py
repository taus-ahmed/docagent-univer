r"""RUN T21: built documents holding a font whose name says bold in a short form
the reader did not know (`-Bd`, `-Blk`), and every font name NOT read as bold
(to see nothing else is missed).

    python tools\t21_bold_fonts.py docs\t21_check\dev9\index.json
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pdfplumber

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
SHORT = re.compile(r"(?:Bd|Blk|Hvy?|Dm)(?=[A-Z\-_]|$)")
plain = Counter()
for k, rel in sorted(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")).items()):
    if not rel.lower().endswith(".pdf"):
        continue
    fonts = set()
    try:
        with pdfplumber.open(ROOT / rel) as pdf:
            for p in pdf.pages[:4]:
                fonts |= {c["fontname"].split("+")[-1] for c in p.chars}
    except Exception as e:  # noqa: BLE001 - a listing
        print(k, type(e).__name__)
        continue
    hit = sorted(f for f in fonts if SHORT.search(f) and not re.search("bold|black|heavy", f, re.I))
    if hit:
        print(k[:50], hit)
    plain.update(f for f in fonts if f not in hit and not re.search("bold|black|heavy", f, re.I))
print("not bold:", ", ".join(sorted(plain)))
