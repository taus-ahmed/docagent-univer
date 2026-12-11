r"""RUN T21: render a page of a DEV document by its key.

    python tools\t21_render_key.py KEY-PREFIX PAGE OUT.png [--dpi 80]
"""
import argparse
import json
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("key")
ap.add_argument("page", type=int)
ap.add_argument("out")
ap.add_argument("--dpi", type=int, default=80)
ap.add_argument("--index", default="docs/t21_check/dev20/index.json")
a = ap.parse_args()
ix = json.loads((ROOT / a.index).read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.key))
with pdfplumber.open(Path(rel) if Path(rel).is_absolute() else ROOT / rel) as pdf:
    pdf.pages[a.page - 1].to_image(resolution=a.dpi).original.save(a.out)
print("wrote", a.out)
