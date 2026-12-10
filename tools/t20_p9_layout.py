"""RUN T20 Phase 9: layout verification, counts only.

Part 1 - every layout invariant over the DEV set: Phase 0 baseline vs the
current outputs (a checker JSON). Part 2 - the verification examples of
T20_FINDINGS.md: the owner's download (verify set, old code) against the
current build of the SAME source documents on the DEV side. Properties only;
no cell value is asserted.

    backend\\.venv\\Scripts\\python.exe tools\\t20_p9_layout.py --now docs\\t20_check\\p6_dev.json
        --ap-dir docs\\t20_check\\dev_p6 --org-dir docs\\t20_check\\dev_p6org [--out docs\\t20_check\\p9_layout.md]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECK = ROOT / "docs" / "t20_check"
sys.path.insert(0, str(ROOT / "tools"))

LAYOUT = ["I4", "I5", "I6", "I11", "I12", "I13", "I14", "I16", "I17", "I18"]
EXAMPLES = ["253", "254", "255", "256", "257", "270", "272", "273", "274"]
WHAT = {"I4": "columns vs page edges", "I5": "same line same row / order",
        "I6": "style vs page", "I11": "merged numbers", "I12": "alignment per column",
        "I13": "shallowest label indented", "I14": "one-line text wrapped",
        "I16": "widths / cut text", "I17": "Organized vs As Printed", "I18": "column ceiling"}


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def sheet_stats(p: Path):
    """columns per content sheet, merged ranges holding a figure, sheets without widths."""
    import datetime as dt
    import openpyxl
    wb = openpyxl.load_workbook(p)
    cols, mfig, nowidth = [], 0, 0
    for ws in wb.worksheets:
        used = ws.max_column if ws.max_row > 1 or ws.max_column > 1 else 0
        if ws.title not in ("Legend", "Layout check"):
            cols.append(used)
        for m in ws.merged_cells.ranges:
            v = ws.cell(m.min_row, m.min_col).value
            if isinstance(v, (int, float, dt.date)) and not isinstance(v, bool):
                mfig += 1
        from openpyxl.utils import get_column_letter
        if used and not any(ws.column_dimensions[get_column_letter(c)].width
                            for c in range(1, used + 1)
                            if get_column_letter(c) in ws.column_dimensions):
            nowidth += 1
    return cols, mfig, nowidth


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=str(CHECK / "baseline_dev.json"))
    ap.add_argument("--now", required=True)
    ap.add_argument("--ap-dir", required=True)
    ap.add_argument("--org-dir", required=True)
    ap.add_argument("--out", default="")
    ap.add_argument("--vbase", default=str(CHECK / "p9_verify_before.json"),
                    help="the CURRENT checker on the owner's downloads (same checker both sides)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    base, now = load(a.base), load(a.now)
    limits = load(CHECK / "limits_dev.json")
    L = ["# T20 Phase 9 - layout verification", "",
         "## Part 1 - DEV set (153 documents), Phase 0 baseline -> now", "",
         "invariant | what | AP before | AP now | Org before | Org now | gate (0)"]
    for k in LAYOUT:
        bv = [base["totals"].get(x, {}).get(k, "-") for x in ("as_printed", "organized")]
        nv = [now["totals"].get(x, {}).get(k, "-") for x in ("as_printed", "organized")]
        if k == "I17":
            bv, nv = [base["totals"]["as_printed"].get(k, "-"), "-"], [now["totals"]["as_printed"].get(k, "-"), "-"]
        ok = all(v in (0, "-") for v in nv)
        L.append(f"{k} | {WHAT[k]} | {bv[0]} | {nv[0]} | {bv[1]} | {nv[1]} | {'met' if ok else 'NOT met'}")

    # columns / merged figures / sheets without widths, DEV baseline dir vs now
    agg = {}
    for kind, d0, d1 in (("as_printed", CHECK / "dev", Path(a.ap_dir)),
                         ("regular", CHECK / "dev", Path(a.org_dir))):
        t = {"docs": 0, "cols0": 0, "cols1": 0, "mf0": 0, "mf1": 0, "nw0": 0, "nw1": 0, "more": []}
        for p1 in sorted(d1.glob(f"*.{kind}.xlsx")):
            p0 = d0 / p1.name
            if not p0.exists():
                continue
            (c0, m0, n0), (c1, m1, n1) = sheet_stats(p0), sheet_stats(p1)
            t["docs"] += 1
            t["cols0"] += sum(c0); t["cols1"] += sum(c1)
            t["mf0"] += m0; t["mf1"] += m1; t["nw0"] += n0; t["nw1"] += n1
            if sum(c1) > sum(c0):
                t["more"].append(f"{p1.name.split('.')[0]} {sum(c0)}->{sum(c1)}")
        agg[kind] = t
    L += ["", "property | AP before | AP now | Org before | Org now"]
    ap_, og = agg["as_printed"], agg["regular"]
    L.append(f"documents | {ap_['docs']} | | {og['docs']} |")
    L.append(f"columns used (all sheets) | {ap_['cols0']} | {ap_['cols1']} | {og['cols0']} | {og['cols1']}")
    L.append(f"merged ranges holding a figure | {ap_['mf0']} | {ap_['mf1']} | {og['mf0']} | {og['mf1']}")
    L.append(f"sheets without any column width | {ap_['nw0']} | {ap_['nw1']} | {og['nw0']} | {og['nw1']}")
    for kind, t in (("AP", ap_), ("Org", og)):
        L.append(f"{kind} documents with MORE columns than Phase 0: {len(t['more'])}"
                 + (": " + ", ".join(t["more"]) if t["more"] else ""))
    L.append("")
    L.append("Above the Phase 0 limit now (limits never loosened): " + ", ".join(
        f"{x} {k} {now['totals'][x][k]}>{limits[x][k]}" for x in ("as_printed", "organized")
        for k in LAYOUT if isinstance(limits.get(x, {}).get(k), int)
        and now["totals"].get(x, {}).get(k, 0) > limits[x][k]) or "none")

    # ---- Part 2: verification examples
    import fidelity_check as FC
    groups = FC.verify_items()
    ix = load(CHECK / "dev" / "index.json")
    by_src = {}
    for key, rel in ix.items():
        p = Path(rel) if Path(rel).is_absolute() else ROOT / rel
        by_src[str(p.resolve()).lower()] = key
    vb = load(a.vbase)["files"]
    L += ["", "## Part 2 - verification examples (owner download, old code -> current build of the same sources)", "",
          "job | download | DEV documents | widest sheet (cols) | merged figures | " + " | ".join(LAYOUT[:-1])]
    for job in EXAMPLES:
        d = groups.get(job, {})
        for kind, rk in (("as_printed", "as_printed"), ("organized", "regular")):
            if kind not in d:
                continue
            srcs, x = d[kind]
            keys = [by_src.get(str(Path(s).resolve()).lower()) for s in srcs]
            keys = [k for k in keys if k]
            c0, m0, _ = sheet_stats(x)
            cols1, mf1 = 0, 0
            for k in keys:
                p1 = Path(a.ap_dir if kind == "as_printed" else a.org_dir) / f"{k}.{rk}.xlsx"
                if p1.exists():
                    c, m, _ = sheet_stats(p1)
                    cols1 = max([cols1] + c); mf1 += m
            cells = []
            for inv in LAYOUT[:-1]:
                b = vb.get(f"{job}.{kind}", {}).get(inv, {}).get("breaches", "-")
                n = sum(now["files"].get(f"{k}.{kind}", {}).get(inv, {}).get("breaches", 0) for k in keys)
                cells.append(f"{b}->{n}")
            L.append(f"{job} | {kind} | {', '.join(k.rsplit('_', 1)[0] for k in keys) or 'none'} | "
                     f"{max(c0 or [0])}->{cols1} | {m0}->{mf1} | " + " | ".join(cells))
        b = vb.get(f"{job}.I17", {}).get("breaches", "-")
        srcs = (d.get("as_printed") or d.get("organized") or ([], None))[0]
        keys = [by_src.get(str(Path(s).resolve()).lower()) for s in srcs]
        n = sum(now["files"].get(f"{k}.I17", {}).get("breaches", 0) for k in keys if k)
        L.append(f"{job} | I17 pair | | | | {b}->{n}")
    out = "\n".join(L)
    print(out)
    if a.out:
        Path(a.out).write_text(out + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
