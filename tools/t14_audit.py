"""RUN T14 (AUD): every constant, threshold, word list, regex and special
case ADDED or CHANGED in engine code since b47e1ae (the T8 rollback point).

    backend\\.venv\\Scripts\\python.exe tools\\t14_audit.py OUT.json [--base b47e1ae]

Reads `git diff -U0 BASE..HEAD -- backend/engine backend/app` and classifies
each added line (comments skipped):
  constant   a module-level NAME = value (UPPER case)
  regex      re.compile / re.match / re.search / re.sub / RE2 patterns
  wordlist   a set/list/tuple/dict literal holding 2+ string literals
  threshold  a comparison against a numeric literal other than 0/1/2
  literal    a comparison or membership test against a string literal of
             3+ letters (a label or word decided in code)
Also flags any line naming a corpus document (file stems of the 140 + the
probes): those must not exist in engine code. Prints counts per file and
kind; OUT.json holds every hit (file, line, kind, text)."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

STR = r"""(?:'[^'\n]*'|"[^"\n]*")"""
KINDS = [
    ("regex", re.compile(r"\bre2?\.(compile|match|search|sub|fullmatch|findall|split|finditer)\(")),
    ("constant", re.compile(r"^[A-Z][A-Z0-9_]{2,}\s*(:\s*[^=]+)?=\s*[^=]")),
    ("wordlist", re.compile(r"[\[\({]\s*" + STR + r"\s*(,\s*" + STR + r"\s*){1,}")),
    ("threshold", re.compile(r"(<=|>=|<|>|==|!=)\s*-?(\d*\.\d+|[3-9]\d*|\d{2,})\b")),
    ("literal", re.compile(r"(==|!=|\bin\b|\bnot in\b)\s*" r"""(?:'[A-Za-z][^'\n]{2,}'|"[A-Za-z][^"\n]{2,}")""")),
]


def doc_names() -> set:
    import layout_snapshot as LS
    out = set()
    for _n, p in LS.documents():
        stem = p.stem.lower()
        out.add(stem)
        # distinctive pieces of a stem (`carson`, `bancofcal`, `mammoth`)
        for piece in re.split(r"[_\-\s.]+", stem):
            if len(piece) >= 6 and not piece.isdigit():
                out.add(piece)
    generic = {"statement", "invoice", "paystub", "sample", "closing", "disclosure",
               "estimate", "brokerage", "receipt", "checks", "report", "module",
               "balance", "income", "interim", "expense", "mileage", "payslip",
               "vendor", "paycheck", "digital", "how_to_read", "fixed", "monthly",
               "account", "business", "personal", "simple", "standard", "summary",
               "template", "employee", "earnings", "financial", "deposit", "credit",
               "transactions", "detail", "annual", "quarterly", "audited", "audit",
               "letter", "notice", "purchase", "order", "cheque", "remittance",
               "payroll", "property", "student", "general", "invoice_", "utility",
               "national", "american", "federal", "credit_union", "college",
               "university", "commercial", "retail", "services", "company"}
    return {n for n in out if n not in generic}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--base", default="b47e1ae")
    a = ap.parse_args()
    diff = subprocess.run(["git", "diff", "-U0", f"{a.base}..HEAD", "--",
                           "backend/engine", "backend/app"],
                          cwd=ROOT, capture_output=True).stdout.decode("utf-8", "replace")
    names = doc_names()
    name_re = re.compile(r"\b(" + "|".join(sorted(map(re.escape, names), key=len, reverse=True)) + r")\b",
                         re.I) if names else None
    hits, f, ln = [], None, 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            f = line[6:] if line.startswith("+++ b/") else None
            continue
        m = re.match(r"@@ -\S+ \+(\d+)", line)
        if m:
            ln = int(m.group(1))
            continue
        if not line.startswith("+") or f is None or not f.endswith(".py"):
            continue
        text = line[1:]
        code = text.split("#", 1)[0] if not re.search(r"""['"][^'"]*#""", text) else text
        s = code.strip()
        if s and not s.startswith(('"""', "'''")):
            for kind, rx in KINDS:
                if rx.search(s):
                    hits.append({"file": f, "line": ln, "kind": kind, "text": s[:200]})
        if name_re is not None:
            mm = name_re.search(text)
            if mm:
                hits.append({"file": f, "line": ln, "kind": "doc_name:" + mm.group(1).lower(),
                             "text": text.strip()[:200]})
        ln += 1
    Path(a.out).write_text(json.dumps(hits, indent=1), encoding="utf-8")
    by = {}
    for h in hits:
        k = h["kind"] if not h["kind"].startswith("doc_name") else "doc_name"
        by.setdefault(h["file"], {}).setdefault(k, 0)
        by[h["file"]][k] += 1
    tot = {}
    for f, ks in sorted(by.items()):
        print(f, ks)
        for k, v in ks.items():
            tot[k] = tot.get(k, 0) + v
    print("TOTAL", tot)


if __name__ == "__main__":
    main()
