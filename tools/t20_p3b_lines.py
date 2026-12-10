"""RUN T20 P3 (resumed) debug: for an Organized build of one source file, print
the word boxes of every cell `_mark_printed_lines` reads as printed on 2+ lines
and whose text matches PATTERN (top, bottom, baseline, x0 per word).

    backend\\.venv\\Scripts\\python.exe tools\\t20_p3b_lines.py SOURCE PATTERN
"""
from __future__ import annotations

import contextlib
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    src, pat = Path(sys.argv[1]), re.compile(sys.argv[2])
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    import structure_engine as SE
    from app.services.excel_organized import structure_result
    orig = SE._mark_printed_lines
    hits = []

    def spy(out, perc):
        orig(out, perc)
        words = {w["id"]: w for p in perc.get("pages") or [] for w in p.get("words") or [] if w.get("id")}
        for cells in out["pages"]:
            for c in cells:
                if c.get("printed_chars") and isinstance(c.get("value"), str) and pat.search(c["value"]):
                    ws = [words[i] for i in c.get("word_ids") or () if i in words]
                    hits.append((c["value"], c["printed_chars"],
                                 [(w["text"], round(w["top"], 1), round(w["bottom"], 1),
                                   round(w.get("baseline", -1), 1), round(w["x0"], 1)) for w in ws]))
    SE._mark_printed_lines = spy
    with contextlib.redirect_stdout(io.StringIO()):
        structure_result([(src.name, None, str(src))], renderer="regular")
    for v, pc, ws in hits[:12]:
        print(repr(v[:60]), "printed_chars", pc)
        for w in ws[:10]:
            print("    ", w)


if __name__ == "__main__":
    main()
