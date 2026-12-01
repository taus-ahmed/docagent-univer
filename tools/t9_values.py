"""RUN T9: value identity - every printed text and figure each layout puts
in a cell, per corpus document, so two code versions can be compared.

    backend\\.venv\\Scripts\\python.exe tools\\t9_values.py dump OUT.json [--code DIR]
    backend\\.venv\\Scripts\\python.exe tools\\t9_values.py diff A.json B.json

dump: per document, As Printed and Regular, the sorted list of cell texts
(the printed characters, whitespace collapsed) and of figures (the digits of
every number-shaped token). Position, span, alignment, format and type are
NOT compared - only what is printed in the cells.
diff: documents whose texts or figures differ, with what was lost / gained.
"""
from __future__ import annotations

import io
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))
if "--code" in sys.argv:
    _code = Path(sys.argv[sys.argv.index("--code") + 1]).resolve()
    for p in (_code / "backend", _code / "backend" / "engine"):
        sys.path.insert(0, str(p))


def _norm(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def _figures(texts) -> list:
    out = []
    for t in texts:
        for tok in re.findall(r"\d[\d,.]*", t):
            out.append(re.sub(r"[^\d]", "", tok))
    return sorted(out)


def dump(out_path):
    import as_printed as AP
    import layout_snapshot as LS
    import structure_engine as S
    res = {}
    for name, perc, err in LS.perceptions():
        if err:
            res[name] = {"error": err}
            continue
        r = {}
        try:
            ld = AP.build(perc, "x")
            t = [_norm(c.get("text")) for sh in ld.get("sheets") or []
                 for b in sh.get("blocks") or [] for c in b.get("cells") or []]
            r["ap_text"] = sorted(x for x in t if x)
            r["ap_fig"] = _figures(t)
        except Exception as e:
            r["ap_error"] = type(e).__name__
        try:
            lay = S.layout_document(perc)
            t = [_norm(c.get("text") if c.get("text") is not None else c.get("value"))
                 for cs in lay.get("pages") or [] for c in cs]
            r["rg_text"] = sorted(x for x in t if x)
            r["rg_fig"] = _figures(t)
        except Exception as e:
            r["rg_error"] = type(e).__name__
        res[name] = r
    Path(out_path).write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    print(len(res), "documents dumped")


def diff(a_path, b_path):
    a = json.loads(Path(a_path).read_text(encoding="utf-8"))
    b = json.loads(Path(b_path).read_text(encoding="utf-8"))
    changed = 0
    for name in sorted(set(a) | set(b)):
        x, y = a.get(name, {}), b.get(name, {})
        for k in ("ap_fig", "rg_fig", "ap_text", "rg_text"):
            if x.get(k) == y.get(k):
                continue
            ca, cb = Counter(x.get(k) or []), Counter(y.get(k) or [])
            lost, gained = ca - cb, cb - ca
            # text: words regrouped into cells is not a lost value - compare
            # the WORDS too
            if k.endswith("text"):
                wa = Counter(w for t in x.get(k) or [] for w in t.split())
                wb = Counter(w for t in y.get(k) or [] for w in t.split())
                if wa == wb:
                    print(f"{name} {k}: same words, regrouped "
                          f"({sum(lost.values())} cell texts differ)")
                    continue
                lost, gained = wa - wb, wb - wa
            changed += 1
            print(f"{name} {k}: LOST {sorted(lost.elements())[:12]} "
                  f"GAINED {sorted(gained.elements())[:12]}")
    print("documents/layouts with a value difference:", changed)


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    if sys.argv[1] == "dump":
        dump(sys.argv[2])
    else:
        diff(sys.argv[2], sys.argv[3])
