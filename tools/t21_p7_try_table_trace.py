r"""RUN T21 phase 7 item 1: why does the template import declare no table under a
row of headings? Traces `Structure._try_table` and prints, per tried heading
segment of >= MIN cells, the line of template_structure.py it returned at.

    backend\.venv\Scripts\python.exe tools\t21_p7_try_table_trace.py <file.xlsx> [--min 3]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT):
    sys.path.insert(0, str(p))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--min", type=int, default=3)
    ap.add_argument("--rows", type=int, default=5, help="rows printed under a heading whose body is short")
    ap.add_argument("--heads-only", action="store_true")
    ap.add_argument("--body", action="store_true", help="print every body _body returns")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    import app.services.paths  # noqa: F401
    from app.services import template_structure as ts
    from app.services.template_import import import_file

    orig = ts.Structure._try_table
    code = orig.__code__

    def traced(self, r, seg):
        last = [None]

        def tr(frame, event, arg):
            if frame.f_code is code:
                if event == "line":
                    last[0] = frame.f_lineno
                return tr
            return None
        before = len(self.regions)
        sys.settrace(tr)
        try:
            orig(self, r, seg)
        finally:
            sys.settrace(None)
        if len(seg) >= a.min and not (a.heads_only and not self._is_heading(r, seg)):
            words = " | ".join(str(self.v.get((r, c), ""))[:14] for c in seg[:8])
            made = "TABLE" if len(self.regions) > before else ("block" if (r, seg[0]) in self.heads else f"returned at line {last[0]}")
            print(f"r{r + 1} [{len(seg)}] {words} -> {made}")

    body = ts.Structure._body
    bcode = body.__code__

    def traced_body(self, r, lo, hi):
        last = [None]

        def tr(frame, event, arg):
            if frame.f_code is bcode:
                if event == "line":
                    last[0] = frame.f_lineno
                return tr
            return None
        prev = sys.gettrace()                    # the _try_table trace goes on after
        sys.settrace(tr)
        try:
            out = body(self, r, lo, hi)
        finally:
            sys.settrace(prev)
        if a.body and hi - lo + 1 >= a.min:
            print(f"  _body r{r + 1} c{lo}-{hi}: rows {[x + 1 for x in out[0]]}, statement {out[1]}")
        elif hi - lo + 1 >= a.min and sum(len(self.cols(x, lo, hi)) > 1 for x in out[0]) < 2:
            print(f"  _body r{r + 1} c{lo}-{hi}: rows {[x + 1 for x in out[0]]}, stopped after line {last[0]}")
            for x in range(r + 1, min(r + 1 + a.rows, self.last + 1)):
                cs = self.byrow.get(x, [])
                print(f"    r{x + 1}: " + " | ".join(f"c{c}:{self.kk(x, c)}:{str(self.v.get((x, c), ''))[:12]}" for c in cs[:8]))
        return out

    ts.Structure._try_table = traced
    ts.Structure._body = traced_body
    path = Path(a.file)
    import_file(path.name, path.read_bytes())


if __name__ == "__main__":
    main()
