"""RUN T9 stage 0 fallback: the flags the CURRENT code raises on REAL model
answers stored from earlier jobs (local_docs/raw/<job>/, older prompts).

    backend\\.venv\\Scripts\\python.exe tools\\t9_real_flags.py OUT.json

No live call was possible in RUN T9 (no key in the session). These stored
answers are real Gemini answers, but to the prompts of the code that ran
those jobs; tools/replay_raw.py serves them verbatim to the code on disk.
One job per probe (the latest stored job of that file). Probes with no
stored answer (bancofcal_xyz, flowparse_neobank, unm_paystub) are listed
as missing, never stood in for.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

JOBS = {"carson_bank_6pg": 95, "mobile_vendor_list_8pg": 131, "flowparse_bank_us": 99,
        "mammoth_2pg": 100, "utah_paystub_2": 127, "irs6744_1099NEC_1099K_garcia": 115,
        "irs_1098_joe_angela": 119, "pitt_sample_w2": 112, "saltlake_paycheck": 121}
MISSING = ["bancofcal_xyz", "flowparse_neobank", "unm_paystub"]


def main():
    OUTP = Path(sys.argv[1]).resolve()
    import replay_raw as R
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    out = {"missing": MISSING, "docs": {}}
    only = sys.argv[2] if len(sys.argv) > 2 else ""
    for name, job in JOBS.items():
        if only and only not in name:
            continue
        with contextlib.redirect_stdout(io.StringIO()):
            rep = R.replay_job(job)
        recs = []
        for meta, ed, missing in rep["docs"]:
            v = ed.get("validation") or {}
            recs.append({"file": meta.get("original_filename"),
                         "template": bool(rep.get("template")),
                         "missing_calls": missing,
                         "needs_review": bool(ed.get("needs_review")),
                         "flags": [{"ref": f.get("ref"), "value": str(f.get("value"))[:80],
                                    "reason": str(f.get("reason"))[:300]}
                                   for f in v.get("flagged_fields") or [] if isinstance(f, dict)],
                         "notes": [str(n)[:300] for n in ed.get("validation_notes") or []]})
        out["docs"][name] = {"job": job, "skipped": rep["skipped"], "records": recs}
        nf = sum(len(r["flags"]) for r in recs)
        print(f"{name} (job {job}): {len(recs)} rec, {nf} flags, "
              f"{sum(len(r['notes']) for r in recs)} notes", flush=True)
    Path(OUTP).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
