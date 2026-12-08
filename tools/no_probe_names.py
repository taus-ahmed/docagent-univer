"""RUN T16 rule: no special case for a named document, company or form.

    backend\\.venv\\Scripts\\python.exe tools\\no_probe_names.py

Fails (exit 1) when product source - backend/app, backend/engine, frontend
app/components/lib - holds a probe document's name, or a literal copied from
one (tests/fixtures/forbidden_literals.json: names, identifiers; plus the
distinctive amounts of the owner's audit). Comments count too: an invented
example is always possible. Tests and tools are not product source.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAMES = re.compile(
    r"(?<![a-z])(salt ?lake|saltlake|mammoth|tcnj|garcia|banc ?of ?cal|bancofcal|cfpb|"
    r"neobank|flowparse|isu_?paycheck|unm_?paystub|carson|vendor_list_8pg|"
    r"idaho state univ\w*|university of new mexico|fiserv|irs6744|mcguire|acu_how|utah_?paystub|"
    r"ou_check_?stub|oregon_invoice|wsu_invoice|idaho_travel|sc_read_pay|joe_angela)(?![a-z])", re.I)
CASED = re.compile(r"\b(ISU|UNM)\b")
#: amounts printed on the probes that are distinctive enough to be copied
AMOUNTS = re.compile(r"(?<![\d.,])(2,?032\.15|52,?032\.15|341,?997|300,?370|41,?627|379,?949|"
                     r"296,?438|93,?479|14,?365\.21|18,?041\.50)(?![\d])")
SOURCES = (("backend/app", "*.py"), ("backend/engine", "*.py"),
           ("frontend/app", "*.ts*"), ("frontend/components", "*.ts*"), ("frontend/lib", "*.ts*"))


def _sequential(d: str) -> bool:
    return all((int(b) - int(a)) % 10 == 1 for a, b in zip(d, d[1:])) or len(set(d)) == 1


def hits(root: Path = ROOT) -> list:
    idents = set(json.loads((ROOT / "tests" / "fixtures" / "forbidden_literals.json")
                            .read_text(encoding="utf-8"))["identifiers"])
    out = []
    for folder, pat in SOURCES:
        for p in sorted((root / folder).rglob(pat)):
            if {"__pycache__", "node_modules"} & set(p.parts) or ".test." in p.name:
                continue
            for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace")
                                     .splitlines(), 1):
                found = [m.group(0) for rx in (NAMES, CASED, AMOUNTS) for m in rx.finditer(line)]
                found += [d for d in re.findall(r"(?<!\d)\d{6,}(?!\d)", line)
                          if d in idents and not _sequential(d)]
                out += [f"{p.relative_to(root).as_posix()}:{n}: {f!r}" for f in found]
    return out


if __name__ == "__main__":
    h = hits()
    print("\n".join(h) or "no probe names: clean")
    sys.exit(1 if h else 0)
