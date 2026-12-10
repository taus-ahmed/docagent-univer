"""RUN T21: every word run Organized takes off a line as a hidden margin tag
(`structure_engine._hidden_tags`), per document of a built set: the tag, the
rest of the line, the gap between them in characters, the ink and the fill.

    backend\\.venv\\Scripts\\python.exe tools\\t21_tag_list.py --index-dir docs\\t21_check\\dev0 [--match regex] [--max 6]
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--match", default="")
ap.add_argument("--max", type=int, default=6)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
import perception as P  # noqa: E402
import structure_engine as S  # noqa: E402

ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
for key, rel in sorted(ix.items()):
    src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
    if src.suffix.lower() != ".pdf" or (a.match and not re.search(a.match, key)):
        continue
    with contextlib.redirect_stdout(io.StringIO()):
        doc = P.read_document(str(src))
    n, shown = 0, []
    for page in doc.get("pages") or []:
        by = {w["id"]: w for w in page.get("words") or []}
        rest_of = {ln["id"]: ln for ln in S._hidden_tags(page)[0].get("lines") or []}
        for lid, ws in S._hidden_tags(page)[1]:
            n += 1
            rest = [by[i] for i in rest_of[lid]["word_ids"]]
            first = min(rest, key=lambda w: w["x0"])
            ch = max(0.1, (ws[-1]["x1"] - ws[-1]["x0"]) / max(1, len(ws[-1]["text"])))
            shown.append(f"   p{page['page']} gap {(first['x0'] - ws[-1]['x1']) / ch:5.1f}ch "
                         f"ink {ws[0].get('color')} then {first.get('color')} "
                         f"{' '.join(w['text'] for w in ws)[:24]!r} | {rest_of[lid]['text'][:50]!r}")
    if n:
        print(key, n)
        print("\n".join(shown[: a.max]))
