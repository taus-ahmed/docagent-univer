r"""RUN T21 phase 7 item 1: the template import's cell kinds (`Structure.kk`)
for source rows r1..r2 (1-based, as Excel shows them), with vocab() of each
word cell. One short line per row.

    backend\.venv\Scripts\python.exe tools\t21_p7_kinds.py <file.xlsx> r1 r2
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
    path = Path(sys.argv[1])
    r1, r2 = int(sys.argv[2]) - 1, int(sys.argv[3]) - 1
    orig = ts.Structure._try_table
    done = []

    def spy(self, r, seg):
        if not done:
            done.append(1)
            for x in range(r1, r2 + 1):
                cs = self.byrow.get(x, [])
                print(f"r{x + 1}: " + " | ".join(
                    f"c{c}:{self.kk(x, c)}{'*' if ts.vocab(self.v.get((x, c))) else ''}:{str(self.v.get((x, c), ''))[:14]}"
                    for c in cs[:8]))
        return orig(self, r, seg)

    ts.Structure._try_table = spy
    import_file(path.name, path.read_bytes())


if __name__ == "__main__":
    main()
