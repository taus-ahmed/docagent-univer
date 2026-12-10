"""RUN T20 Phase 10: correctness verification, counts only.

Part 1 - the correctness invariants over the DEV set: Phase 0 baseline vs a
checker JSON of the current outputs, plus coverage_check counts before/after.
Part 2 - the correctness verification examples of T20_FINDINGS.md. As Printed
and Organized: the owner's download (old code) against the current DEV build
of the SAME source files. Download Excel (no template): its cells are the
model's answer and T20 changed none of them (golden diffs 0 every phase), so
"now" = the owner's own workbook with this run's completeness note applied
(`excel_completeness.note`, as `build_results_workbook` runs it), saved under
--dl-out and checked. Properties only; no cell value is asserted.

    backend\\.venv\\Scripts\\python.exe tools\\t20_p10_correct.py --now docs\\t20_check\\p10_dev.json
        --cov-now docs\\t20_check\\p10_cov_now.json --ap-dir docs\\t20_check\\dev_p10
        --org-dir docs\\t20_check\\dev_p10org [--out docs\\t20_check\\p10_correct.md]
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECK = ROOT / "docs" / "t20_check"
sys.path.insert(0, str(ROOT / "tools"))

CORRECT = ["I1", "I2", "I3", "I7", "I8", "I9", "I10", "I15", "I19"]
WHAT = {"I1": "unread page not named", "I2": "shown != printed", "I3": "invented words",
        "I7": "junk on scans", "I8": "flag sanity", "I9": "silent page on Legend",
        "I10": "furniture as value", "I15": "quantity/date stored as text",
        "I19": "printed value absent / headings without rows"}
COV = ["printed", "in_cell", "listed", "silent", "unread_unnamed", "text_date",
       "numeric_text", "not_checked", "joined", "dash_text"]
EXAMPLES = ["238", "242", "247", "248", "252", "255", "258", "261", "269", "270", "271", "272", "274"]
SHOW = ["I1", "I3", "I7", "I8", "I9", "I10", "I15", "I19"]


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=str(CHECK / "baseline_dev.json"))
    ap.add_argument("--now", required=True)
    ap.add_argument("--cov-base", default=str(CHECK / "p10_cov_before.json"))
    ap.add_argument("--cov-now", required=True)
    ap.add_argument("--ap-dir", required=True)
    ap.add_argument("--org-dir", required=True)
    ap.add_argument("--vbase", default=str(CHECK / "p9_verify_before.json"))
    ap.add_argument("--dl-out", default=str(CHECK / "p10_dl"))
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    base, now = load(a.base), load(a.now)
    limits = load(CHECK / "limits_dev.json")
    L = ["# T20 Phase 10 - correctness verification", "",
         "## Part 1 - DEV set (153 documents), Phase 0 baseline -> now", "",
         "invariant | what | AP before | AP now | Org before | Org now | gate (0)"]
    for k in CORRECT:
        bv = [base["totals"].get(x, {}).get(k, "-") for x in ("as_printed", "organized")]
        nv = [now["totals"].get(x, {}).get(k, "-") for x in ("as_printed", "organized")]
        ok = all(v in (0, "-") for v in nv)
        L.append(f"{k} | {WHAT[k]} | {bv[0]} | {nv[0]} | {bv[1]} | {nv[1]} | {'met' if ok else 'NOT met'}")
    cb, cn = load(a.cov_base)["totals"], load(a.cov_now)["totals"]
    L += ["", "coverage_check | AP before | AP now | Org before | Org now"]
    for n in COV:
        L.append(f"{n} | {cb['as_printed'].get(n, 0)} | {cn['as_printed'].get(n, 0)} | "
                 f"{cb['regular'].get(n, 0)} | {cn['regular'].get(n, 0)}")
    L.append("")
    L.append("Above the Phase 0 limit now (limits never loosened): " + (", ".join(
        f"{x} {k} {now['totals'][x][k]}>{limits[x][k]}" for x in ("as_printed", "organized")
        for k in CORRECT if isinstance(limits.get(x, {}).get(k), int)
        and now["totals"].get(x, {}).get(k, 0) > limits[x][k]) or "none"))

    # ---- Part 2
    import fidelity_check as FC
    import coverage_check as CC
    import openpyxl
    FC.boot()
    from app.services import excel_completeness as XC
    groups = FC.verify_items()
    ix = load(CHECK / "dev" / "index.json")
    by_src = {str((Path(r) if Path(r).is_absolute() else ROOT / r).resolve()).lower(): k for k, r in ix.items()}
    vb = load(a.vbase)["files"]
    dl = Path(a.dl_out)
    dl.mkdir(parents=True, exist_ok=True)
    L += ["", "## Part 2 - verification examples (owner download, old code -> now)", "",
          "Cells: before->now. cov = printed amounts silent / listed (coverage_check).", "",
          "job | download | documents | " + " | ".join(SHOW) + " | cov silent | cov listed | "
          "text dates | not checked | joined ' | ' | lone dash text"]
    for job in EXAMPLES:
        d = groups.get(job, {})
        for kind in ("as_printed", "organized", "results"):
            if kind not in d:
                continue
            srcs, x = d[kind]
            if not srcs:
                L.append(f"{job} | {kind} | no source on disk | skipped")
                continue
            pages = []
            for i, s in enumerate(srcs):
                for p in FC.pages_of(s):
                    q = dict(p)
                    q["page"] = p["page"] if len(srcs) == 1 else f"{i + 1}.{p['page']}"
                    pages.append(q)
            c0 = CC.counts(pages, openpyxl.load_workbook(x))["counts"]
            keys = [by_src.get(str(Path(s).resolve()).lower()) for s in srcs]
            if kind == "results":
                wb = openpyxl.load_workbook(x)
                with contextlib.redirect_stdout(io.StringIO()):
                    XC.note(wb, [(s.name, FC.pages_of(s)) for s in srcs])
                y = dl / f"{job}.results.xlsx"
                wb.save(y)
                res, wb1 = FC.check_file(srcs, y, "results")
                inv1 = {k: r["breaches"] for k, r in res.items()}
                c1 = CC.counts(pages, wb1)["counts"]
                who = "owner file + note"
            else:
                rk = "as_printed" if kind == "as_printed" else "regular"
                inv1, c1 = {}, {}
                for k in keys:
                    if not k:
                        continue
                    for i, r in now["files"].get(f"{k}.{kind}", {}).items():
                        inv1[i] = inv1.get(i, 0) + r.get("breaches", 0)
                    p1 = Path(a.ap_dir if kind == "as_printed" else a.org_dir) / f"{k}.{rk}.xlsx"
                    if p1.exists():
                        for n, v in CC.counts(FC.pages_of(Path(ix[k]) if Path(ix[k]).is_absolute()
                                                         else ROOT / ix[k]),
                                              openpyxl.load_workbook(p1))["counts"].items():
                            c1[n] = c1.get(n, 0) + v
                who = ", ".join(k.rsplit("_", 1)[0] for k in keys if k) or "none"
            cells = [f"{vb.get(f'{job}.{kind}', {}).get(i, {}).get('breaches', '-')}->{inv1.get(i, '-')}"
                     for i in SHOW]
            cv = [f"{c0.get(n, 0)}->{c1.get(n, 0)}" for n in
                  ("silent", "listed", "text_date", "not_checked", "joined", "dash_text")]
            L.append(f"{job} | {kind} | {who} | " + " | ".join(cells + cv))
    out = "\n".join(L)
    print(out)
    if a.out:
        Path(a.out).write_text(out + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
