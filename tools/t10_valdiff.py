"""RUN T10: value identity between two runs of the probes on REAL answers -
every extracted field and every table cell, per probe.

    backend\\.venv\\Scripts\\python.exe tools\\t10_valdiff.py TAG_A TAG_B [--show N]

Reads local_docs/t10/results/<probe>.<TAG>.json. Prints per probe: fields
and cells compared, and every value that differs (ref, A, B).
"""
from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

RES = Path(__file__).resolve().parent.parent / "local_docs" / "t10" / "results"


def values(ed) -> dict:
    out = {}
    for k, v in (ed.get("extracted_fields") or {}).items():
        out[f"F:{k}"] = str(v)
    for k, rows in ed.items():
        if not k.endswith("_rows") or not isinstance(rows, list):
            continue
        for i, r in enumerate(rows):
            for h, v in (r or {}).items():
                if not str(h).startswith("_"):
                    out[f"{k}[{i}].{h}"] = str(v)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--show", type=int, default=8)
    a = ap.parse_args()
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    tot = diff = 0
    for fa in sorted(RES.glob(f"*.{a.a}.json")):
        name = fa.name[: -len(f".{a.a}.json")]
        fb = RES / f"{name}.{a.b}.json"
        if not fb.exists():
            continue
        ra = json.loads(fa.read_text(encoding="utf-8")).get("records") or []
        rb = json.loads(fb.read_text(encoding="utf-8")).get("records") or []
        va = {f"{i}|{k}": v for i, r in enumerate(ra) for k, v in values(r.get("extracted_data") or {}).items()}
        vb = {f"{i}|{k}": v for i, r in enumerate(rb) for k, v in values(r.get("extracted_data") or {}).items()}
        keys = sorted(set(va) | set(vb))
        bad = [(k, va.get(k), vb.get(k)) for k in keys if va.get(k) != vb.get(k)]
        tot += len(keys)
        diff += len(bad)
        print(f"{name}: {len(keys)} values, {len(bad)} differ"
              + ("" if len(ra) == len(rb) else f" (records {len(ra)} vs {len(rb)})"))
        for k, x, y in bad[: a.show]:
            print(f"    {k}: {x!r} -> {y!r}")
    print(f"TOTAL {tot} values, {diff} differ")


if __name__ == "__main__":
    main()
