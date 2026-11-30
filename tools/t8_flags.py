"""RUN T8 (stages 4 and 5): every corpus document through the WHOLE engine
with the dev STUB provider (no model call, no key): the review flags, the
completeness reasons, whether the file would say DRAFT, and the seconds
each stage took.

    backend\\.venv\\Scripts\\python.exe tools\\t8_flags.py OUT.json [--doc NAME] [--limit N]

Per document: flags [{ref, value, reason}], notes (validation_notes),
needs_review, draft (the export's DRAFT test, `review.needs_attention`
when importable), the result's `timings` (stage -> seconds, RUN T8) and the
wall time. The stub answers from the page text by rule: the flags here are
the ENGINE's checks run on stand-in answers, not a real model's answers.
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import io
import json
import re
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))


def reason_key(reason) -> str:
    """The flag's cause without its values (for grouping)."""
    r = str(reason or "")
    r = re.sub(r"`[^`]*`|'[^']*'|\"[^\"]*\"", "_", r)
    r = re.sub(r"\d[\d,.\-/()$]*", "N", r)
    return r[:90]


def run(pdf, orch):
    import extractor
    t = time.perf_counter()
    with contextlib.redirect_stdout(io.StringIO()):
        res = extractor.run_extraction(orch, str(pdf), {})
    wall = time.perf_counter() - t
    out = []
    for r in res:
        ed = r.extracted_data or {}
        v = ed.get("validation") or {}
        import hashlib
        same = {k: v for k, v in ed.items() if k != "timings"}
        digest = hashlib.sha256(json.dumps(same, sort_keys=True, default=str)
                                .encode("utf-8")).hexdigest()[:16]
        out.append({"success": bool(r.success), "digest": digest,
                    "flags": [{"ref": f.get("ref"), "value": str(f.get("value"))[:60],
                               "reason": str(f.get("reason"))[:300]}
                              for f in v.get("flagged_fields") or [] if isinstance(f, dict)],
                    "notes": [str(n)[:300] for n in ed.get("validation_notes") or []],
                    "needs_review": bool(ed.get("needs_review")),
                    "timings": ed.get("timings") or {}})
    return {"records": out, "wall": round(wall, 2)}


def main():
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    from connectors.llm_router import LLMRouter, settings
    import layout_snapshot as LS
    settings.PRIMARY_LLM = "stub"
    settings.LLM_FALLBACKS = ""
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--doc", default="")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    orch = SimpleNamespace(llm=LLMRouter())
    res = {}
    for name, pdf in LS.documents():
        if a.doc and a.doc not in name:
            continue
        if not pdf.exists():
            continue
        try:
            res[name] = run(pdf, orch)
        except Exception as e:                 # one document, never the run
            res[name] = {"error": f"{type(e).__name__}: {e}"[:200]}
        r = res[name]
        nf = sum(len(x["flags"]) for x in r.get("records") or [])
        print(f"{name}: {nf} flags, {r.get('wall')} s {r.get('error') or ''}", flush=True)
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
        if a.limit and len(res) >= a.limit:
            break
    groups = collections.Counter()
    for r in res.values():
        for rec in r.get("records") or []:
            for f in rec["flags"]:
                groups[reason_key(f["reason"])] += 1
    print("\nFLAGS BY CAUSE")
    for k, n in groups.most_common(40):
        print(f"{n:6d}  {k}")


if __name__ == "__main__":
    main()
