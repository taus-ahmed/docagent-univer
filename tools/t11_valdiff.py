"""RUN T11: value identity between two runs of the probes (t11_record.py
results): every extracted field value and every table cell, per probe.

    backend\\.venv\\Scripts\\python.exe tools\\t11_valdiff.py TAG_A TAG_B [--fields-only]

TAG is the result file suffix after the probe name: `record`,
`record_f512`, `replay` ... Prints per probe: values compared, changed,
added, removed, and the first changes."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "local_docs" / "t11" / "results"


def values(path: Path, fields_only=False) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))
    out = {}
    for ri, rec in enumerate(d.get("records") or []):
        ed = rec.get("extracted_data") or {}
        for k, v in (ed.get("extracted_fields") or {}).items():
            out[f"r{ri}:field:{k}"] = str(v)
        if fields_only:
            continue
        for key, rows in ed.items():
            if not (key.endswith("_rows") or key == "table_rows") or not isinstance(rows, list):
                continue
            for i, row in enumerate(rows):
                if not isinstance(row, dict):
                    continue
                for col, v in row.items():
                    if not str(col).startswith("_"):
                        out[f"r{ri}:{key}[{i}].{col}"] = str(v)
    return out


def main():
    a_tag, b_tag = sys.argv[1], sys.argv[2]
    fo = "--fields-only" in sys.argv
    tot = {"compared": 0, "changed": 0, "added": 0, "removed": 0}
    for fa in sorted(RES.glob(f"*.{a_tag}.json")):
        name = fa.name[: -len(f".{a_tag}.json")]
        fb = RES / f"{name}.{b_tag}.json"
        if not fb.exists():
            continue
        a, b = values(fa, fo), values(fb, fo)
        ch = [k for k in a if k in b and a[k] != b[k]]
        add = [k for k in b if k not in a]
        rem = [k for k in a if k not in b]
        n = len(set(a) & set(b))
        for k, v in (("compared", n), ("changed", len(ch)), ("added", len(add)),
                     ("removed", len(rem))):
            tot[k] += v
        print(f"{name:32} compared {n:5} changed {len(ch):4} added {len(add):4} removed {len(rem):4}"
              + (f"  e.g. {ch[0]}: {a[ch[0]][:25]!r} -> {b[ch[0]][:25]!r}" if ch else ""))
    print("TOTAL", tot)


if __name__ == "__main__":
    main()
