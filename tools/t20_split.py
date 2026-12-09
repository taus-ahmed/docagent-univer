"""RUN T20 phase 0: the real documents on disk and their fixed DEV / HELD-OUT split.

    backend\\.venv\\Scripts\\python.exe tools\\t20_split.py            (writes docs/t20_check/split.json)

Real documents only (generator output - the blind sets - is never proof).
Duplicates (same bytes) count once. The rule, fixed:
  - the owner's documents and every document of the verification set are DEV;
  - a scan or photo goes with the document it was made from, and a layout
    family (the file stem's first token, after the scan/photo prefix and page
    or copy suffixes) stays on one side: the split is made over FAMILIES;
  - the other families are sorted by the sha256 of the family name; families
    are taken into DEV in that order while DEV holds at most 60% of the
    non-owner documents; the rest is HELD OUT.
Held-out documents are recorded by count and file hash only: their names are
not printed and nothing of them is opened until phase 11."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXT = {".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp"}
SOURCES = ["docs/t19_input/Tests3", "local_docs/t17_real", "local_docs/DocAgent_testdocs",
           "tests/fixtures/acceptance/source_docs", "tests/test_pdfs/round2"]
VERIFY = ["docs/t19_input/Tests3", "docs/t20_input/verify"]
OUT = ROOT / "docs" / "t20_check" / "split.json"


def roots():
    out = [ROOT / s for s in SOURCES]
    for e in (os.environ.get("DOCAGENT_TESTDOCS", ""), "F:/2.0 Testing"):
        if e and Path(e).exists():
            out.append(Path(e))
    return out


def stem_key(p: Path) -> str:
    s = p.stem.lower()
    s = re.sub(r"^(scan|photo|phone|scanned)_", "", s)
    s = re.sub(r"(_\d+pg|_p\d+|_copy|\s*\(\d+\))$", "", s)
    return s


def family(p: Path) -> str:
    return re.split(r"[_\-\s]", stem_key(p))[0] or stem_key(p)


def owner_stems() -> set:
    """Document file names the verification downloads name, and the files of the verification folders."""
    import openpyxl
    rx = re.compile(r"[\w .()\-]+\.(?:pdf|jpe?g|png|tiff?)", re.I)
    names = set()
    for v in VERIFY:
        for x in (ROOT / v).rglob("*"):
            if x.suffix.lower() in EXT:
                names.add(stem_key(x))
            elif x.suffix.lower() == ".xlsx":
                wb = openpyxl.load_workbook(x, read_only=True)
                for ws in wb.worksheets:
                    if ws.title not in ("Layout check", "Legend"):
                        continue
                    for row in ws.iter_rows(values_only=True, max_row=300):
                        for c in row:
                            if isinstance(c, str):
                                names.update(stem_key(Path(m.strip())) for m in rx.findall(c))
    return names


def collect():
    seen, docs = {}, []
    for r in roots():
        for p in sorted(r.rglob("*")):
            if p.suffix.lower() not in EXT or not p.is_file():
                continue
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            if h in seen:
                continue
            seen[h] = p
            docs.append((p, h))
    return docs


def split():
    owners = owner_stems()
    docs = collect()
    fam = {}
    for p, h in docs:
        fam.setdefault(family(p), []).append((p, h))
    owner_fams = {f for f, ds in fam.items() if any(stem_key(p) in owners for p, _h in ds)}
    rest = sorted((f for f in fam if f not in owner_fams), key=lambda f: hashlib.sha256(f.encode()).hexdigest())
    n_rest = sum(len(fam[f]) for f in rest)
    dev, held, taken = [], [], 0
    for f in owner_fams:
        dev += fam[f]
    for f in rest:
        if taken + len(fam[f]) <= 0.6 * n_rest:
            dev += fam[f]
            taken += len(fam[f])
        else:
            held += fam[f]
    rel = lambda p: p.relative_to(ROOT).as_posix() if ROOT in p.parents else p.as_posix()  # noqa: E731
    out = {"rule": __doc__.split("The rule, fixed:")[1].split("Held-out")[0].strip(),
           "owner_documents": sorted(rel(p) for f in owner_fams for p, _h in fam[f] if stem_key(p) in owners),
           "dev": sorted(rel(p) for p, _h in dev),
           "held_out_count": len(held), "held_out_sha256": sorted(h for _p, h in held),
           "owner_names_not_on_disk": sorted(owners - {stem_key(p) for p, _h in docs})}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"{len(docs)} distinct real documents in {len(fam)} families; owner families {len(owner_fams)} "
          f"({len(out['owner_documents'])} owner documents on disk); DEV {len(dev)}, HELD OUT {len(held)}")
    print("owner names not on disk:", out["owner_names_not_on_disk"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    split()
