"""Run T5: snapshot the structure layout (geometry fallback, no model) of
every corpus document, and diff two snapshots document by document.

    backend\\.venv\\Scripts\\python.exe tools\\layout_snapshot.py snap  OUT.json
    backend\\.venv\\Scripts\\python.exe tools\\layout_snapshot.py diff  A.json B.json

The corpus is the 69 PDFs under tests/test_pdfs (top level and round2) plus
the 13 keyed documents named by tests/fixtures/answer_keys/*.key. Per
document the snapshot keeps every placed cell (page, row, col, text) and
every excluded line (page, text, reason); `diff` lists each document whose
output changed with its cell counts before and after, cells only in A,
cells only in B, and excluded lines gained or lost. No model, no key.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "tests" / "test_pdfs"
KEYS = ROOT / "tests" / "fixtures" / "answer_keys"
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"


def documents() -> list:
    out = [(f"corpus/{p.relative_to(CORPUS).as_posix()}", p)
           for p in sorted(CORPUS.rglob("*.pdf"))]
    for k in sorted(KEYS.glob("*.key")):
        first = k.read_text(encoding="utf-8").splitlines()[0]
        rel = first.split(":", 1)[1].strip()
        out.append((f"keyed/{k.stem}", DOCS / rel))
    # RUN T6: every PDF in DocAgent_testdocs not already keyed
    keyed = {p.resolve() for _n, p in out}
    for p in sorted(DOCS.rglob("*.pdf")):
        if p.resolve() not in keyed:
            out.append((f"testdocs/{p.relative_to(DOCS).as_posix()}", p))
    return out


CACHE = ROOT / "local_docs" / "t5" / "perception_cache"   # keyed by file bytes + perception version


def perceptions():
    """(name, perception or None, error) for every corpus document. The
    perception (perception.py, unchanged by the layout rules) is cached
    under local_docs/t5/perception_cache, keyed by the file's bytes."""
    import copy
    import hashlib
    import pickle
    sys.path.insert(0, str(ROOT))
    from tests.harness.bootstrap import bootstrap
    bootstrap()
    import perception as P
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, pdf in documents():
        if not pdf.exists():
            yield name, None, "missing"
            continue
        h = hashlib.sha256(pdf.read_bytes()).hexdigest()[:24] + f"_v{P.PERCEPTION_VERSION}"
        cp = CACHE / f"{h}.pkl"
        try:
            if cp.exists():
                perc = pickle.loads(cp.read_bytes())
            else:
                perc = P.read_document(pdf)
                cp.write_bytes(pickle.dumps(perc))
        except Exception as e:
            yield name, None, type(e).__name__
            continue
        yield name, copy.deepcopy(perc), None


def snap(path_out: Path) -> None:
    sys.path.insert(0, str(ROOT))
    from tests.harness.bootstrap import bootstrap
    bootstrap()
    import structure_engine as S
    res = {}
    for name, perc, err in perceptions():
        if err:
            res[name] = {"error": err}
            continue
        try:
            lay = S.layout_document(perc)
        except Exception as e:                      # one document, never the run
            res[name] = {"error": type(e).__name__}
            continue
        cells = [[pi, c["row"], c["col"], str(c.get("text") if c.get("text") is not None
                                                 else c.get("value"))]
                 for pi, page in enumerate(lay["pages"]) for c in page]
        exc = [[e.get("page"), str(e.get("text")), str(e.get("reason"))]
               for e in lay["excluded"]]
        res[name] = {"cells": cells, "excluded": exc, "flags": list(lay["flags"])}
        print(f"{name}: {len(cells)} cells, {len(exc)} excluded", flush=True)
    path_out.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")


def diff(a_path: Path, b_path: Path) -> None:
    a = json.loads(a_path.read_text(encoding="utf-8"))
    b = json.loads(b_path.read_text(encoding="utf-8"))
    changed = 0
    for name in sorted(set(a) | set(b)):
        da, db = a.get(name) or {}, b.get(name) or {}
        ca = {tuple(c) for c in da.get("cells") or []}
        cb = {tuple(c) for c in db.get("cells") or []}
        ta = sorted(c[3] for c in da.get("cells") or [])
        tb = sorted(c[3] for c in db.get("cells") or [])
        ea = {tuple(e) for e in da.get("excluded") or []}
        eb = {tuple(e) for e in db.get("excluded") or []}
        if ca == cb and ea == eb and da.get("error") == db.get("error"):
            continue
        changed += 1
        texts_same = ta == tb
        print(f"{name}: cells {len(ca)} -> {len(cb)}"
              f" (moved only: {texts_same}); only-before {len(ca - cb)}, only-after "
              f"{len(cb - ca)}; excluded {len(ea)} -> {len(eb)}"
              + (f"; error {da.get('error')} -> {db.get('error')}"
                 if da.get("error") != db.get("error") else ""))
    print(f"{changed} document(s) changed of {len(set(a) | set(b))}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snap")
    s.add_argument("out")
    d = sub.add_parser("diff")
    d.add_argument("a")
    d.add_argument("b")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    if a.cmd == "snap":
        snap(Path(a.out))
    else:
        diff(Path(a.a), Path(a.b))
    return 0


if __name__ == "__main__":
    sys.exit(main())
