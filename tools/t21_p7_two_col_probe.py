r"""RUN T21 phase 7 (run 71): for every TWO-cell heading segment the import
tries, print the parts of `_try_table`'s two-column test (template_structure,
"label | value rows have no heading"): body rows, kinds under the value
column, bold, the region beside, vocab of the value heading.

    backend\.venv\Scripts\python.exe tools\t21_p7_two_col_probe.py <file.xlsx>
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT):
    sys.path.insert(0, str(p))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    import app.services.paths  # noqa: F401
    from app.services import template_structure as ts
    from app.services.template_import import import_file
    orig = ts.Structure._try_table

    def probe(self, r, seg):
        if len(seg) == 2 and self._is_heading(r, seg):
            lo, hi = seg[0], seg[-1]
            rows, _st = self._body(r, lo, hi)
            body = [x for x in rows if len(self.cols(x, lo, hi)) > 1 and x not in self.group_lines]
            got = {self.kk(x, hi) for x in body} - {""}
            beside = [g for g in self.regions if g["r1"] == r and g["orientation"] == "rows"]
            print(f"r{r} seg{seg} {[self.v.get((r, c)) for c in seg]!r} body={body} got={got} "
                  f"bold={[self.bold(r, c) for c in seg]} beside={len(beside)} vocab={bool(ts.vocab(self.v.get((r, hi))))}")
        out = orig(self, r, seg)
        if len(seg) == 2:
            print(f"   -> {'TABLE' if out else 'none'} regions now {len(self.regions)}")
        return out

    ts.Structure._try_table = probe
    path = Path(sys.argv[1])
    import_file(path.name, path.read_bytes())


if __name__ == "__main__":
    main()
