"""RUN T10 stage 4: the flags on the REAL recorded answers, by cause.

    backend\\.venv\\Scripts\\python.exe tools\\t10_flags.py [MODE_TAG] [--out F.json] [--detail NAME]

Reads local_docs/t10/results/<probe>.<MODE_TAG>.json (default `record`) and
prints per probe: flagged values by reason code (with the label the user
sees), completeness items (attention), the unsettled count (DRAFT when > 0)
and the needs-review count. --detail lists every flag of one probe.
"""
from __future__ import annotations

import argparse
import io
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT):
    sys.path.insert(0, str(p))
RES = ROOT / "local_docs" / "t10" / "results"


def flags_of(ed):
    v = ed.get("validation") or {}
    return [f for f in v.get("flagged_fields") or [] if isinstance(f, dict)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tag", nargs="?", default="record")
    ap.add_argument("--out", default="")
    ap.add_argument("--detail", default="")
    a = ap.parse_args()
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    from app.core import review as RV
    out = {}
    for f in sorted(RES.glob(f"*.{a.tag}.json")):
        name = f.name[: -len(f".{a.tag}.json")]
        d = json.loads(f.read_text(encoding="utf-8"))
        recs = []
        for r in d.get("records") or []:
            ed = r.get("extracted_data") or {}
            fl = flags_of(ed)
            by = Counter(str(x.get("reason")).split(":")[0] for x in fl)
            att = [{"id": x.get("id"), "reason": x.get("reason") or x.get("code"),
                    "text": str(x.get("text") or x.get("message") or "")[:200]}
                   for x in RV.attention_open(ed)]
            try:
                uns = RV.unsettled(ed)
                nr = RV.summarise(RV.export_values(ed))["needs_review"]
            except Exception as e:           # a record the review code cannot read
                uns, nr = None, f"error {type(e).__name__}"
            recs.append({"success": r.get("success"), "flags": len(fl),
                         "by_reason": {k: [v, RV.reason_text(k)[0]] for k, v in by.most_common()},
                         "attention": att, "unsettled": uns, "needs_review": nr,
                         "draft": bool(uns), "detail": [
                             {"ref": x.get("ref"), "value": str(x.get("value"))[:60],
                              "reason": str(x.get("reason"))[:120]} for x in fl]})
        out[name] = {"wall": d.get("wall"), "error": d.get("error"), "records": recs}
        for i, r in enumerate(recs):
            print(f"{name}[{i}] flags {r['flags']} unsettled {r['unsettled']} "
                  f"needs_review {r['needs_review']} attention {len(r['attention'])} "
                  f"draft {r['draft']}")
            for k, (n, lab) in r["by_reason"].items():
                print(f"    {n:3d}  {k}  ({lab})")
            for x in r["attention"]:
                print(f"    attention: {x['reason']}: {x['text'][:150]}")
            if a.detail and a.detail in name:
                for x in r["detail"]:
                    print(f"      {x['ref']} | {x['value']} | {x['reason']}")
    if a.out:
        Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
