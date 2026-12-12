r"""RUN T21 7B (run 86): which removed cells `_next_line_of` compares a cell
with, and why - for cells whose text matches CELLREGEX; or, with --hits,
every comparison that MATCHED (any cell).

    python tools\t21_next_line_debug.py --match DOCREGEX --cell CELLREGEX
    python tools\t21_next_line_debug.py --path FILE.pdf --hits
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import t20_dev_build as B  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--match", default="")
ap.add_argument("--path", default="")
ap.add_argument("--cell", default="$^")
ap.add_argument("--hits", action="store_true")
ap.add_argument("--out", default="docs/t21_check/r86_dbg")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
_print = print


def print(*x):                                   # the build swallows stdout
    _print(*x, file=sys.__stderr__, flush=True)


B._boot()
import structure_engine as S  # noqa: E402

rx = re.compile(a.cell)
orig_next, orig_prose = S._next_line_of, S._prose_out
seen = set()


def _words(o, by_word):
    return [by_word[i][1] for i in o.get("word_ids") or [] if i in by_word]


def spy_next(o, c, by_word, **kw):
    r = orig_next(o, c, by_word, **kw)
    t = str(c.get("text") or "")
    if (a.hits and r) or rx.search(t):
        key = (id(o), id(c))
        if key not in seen:
            seen.add(key)
            ot = o.get("text") or " ".join(w["text"] for w in _words(o, by_word))
            print(f"  {t[:50]!r} (r{c.get('row')} c{c.get('col')}) vs gone "
                  f"r{o.get('row')} c{o.get('col')} -> {r}: {str(ot)[:70]!r}")
            if not a.hits:
                for w in _words(o, by_word)[-12:]:
                    print(f"      x{w['x0']:.1f} top {w['top']:.1f} bot {w['bottom']:.1f} "
                          f"size {w.get('size')} {w.get('text')!r}")
            h = by_word.get((c.get("word_ids") or [None])[0])
            if h:
                print(f"    head x{h[1]['x0']:.1f} top {h[1]['top']:.1f} size {h[1].get('size')}")
    return r


def spy_prose(out, keep=frozenset(), perc=None):
    for cells in out["pages"]:
        for c in cells:
            if rx.search(str(c.get("text") or "")):
                print(f"CELL r{c['row']} c{c['col']} words {len(c.get('word_ids') or [])}: "
                      f"{str(c.get('text'))[:70]!r}")
    return orig_prose(out, keep, perc)


S._next_line_of, S._prose_out = spy_next, spy_prose
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
if a.path:
    rels = [a.path]
else:
    split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
    dev = split["dev"] if isinstance(split, dict) else split
    rels = [r for r in dev if re.search(a.match, r)]
for rel in rels:
    p = B.resolve(rel)
    x = out / f"{B.key_of(p)}.regular.xlsx"
    print(rel, B.build_one({"rel": rel, "rend": "regular", "xlsx": str(x)}))
