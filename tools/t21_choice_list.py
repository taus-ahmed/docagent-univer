r"""RUN T21 P1: the choice questions a document's pages print
(`structure_geometry.choice_words`), line by line.

    backend\.venv\Scripts\python.exe tools\t21_choice_list.py --index-dir docs\t21_check\dev4 [--doc regex] [--max 12]
"""
import argparse, contextlib, io, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.harness import bootstrap as bs  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", default=".")
ap.add_argument("--max", type=int, default=12)
a = ap.parse_args()
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
sys.stdout.reconfigure(encoding="utf-8")
import structure_engine as S  # noqa: E402
import structure_geometry as G  # noqa: E402
from app.services.excel_organized import structure_result  # noqa: E402

real, pages = S.layout_document, []


def spy(perc, *x, **k):
    pages.extend(perc.get("pages") or [])
    return real(perc, *x, **k)


S.layout_document = spy
for key, rel in sorted(json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8")).items()):
    if not re.search(a.doc, key):
        continue
    pages.clear()
    src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
    with contextlib.redirect_stdout(io.StringIO()):
        structure_result([(src.name, None, str(src))], renderer="regular")
    n = 0
    for p in pages:
        ids = G.choice_words(p)
        for ln in p.get("lines") or []:
            if ids & set(ln["word_ids"]):
                n += 1
                if n <= a.max:
                    print(f"{key[:24]} p{p['page']} {ln['text'][:130]}")
    if n:
        print(f"{key[:40]}: {n} lines of choice questions")
