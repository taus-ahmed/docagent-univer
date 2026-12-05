"""RUN T15 W1: the with-template path, offline (no live model call).

    backend\.venv\Scripts\python.exe tools\t15_w1.py [OUT_DIR]

Five probe families through a TEMPLATE, every answer recorded:
  - W-2, 1099-NEC, bank statement: the frozen Run A job records
    (tests/contract/run_a_driver.py, jobs 21 / 25 / 15), scored against
    tests/golden/<doc>.json - from the extraction AND from the workbook the
    download route builds, read back (runner.build_export + sheet_reader):
    a value that is right in memory but lands in another cell or column is
    "export wrong";
  - payslip, invoice and the other gold documents: the gold harness in replay
    mode (tests/harness/runner.py; its report goes to OUT_DIR, never
    tests/reports), extraction and export scored.
Prints one line per probe and every field that is not exact; OUT_DIR/w1.json.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.contract import run_a_driver as D  # noqa: E402  (bootstraps sys.path)
from tests.tools.score_runs import values_equal  # noqa: E402

GOLDEN = ROOT / "tests" / "golden"
RUN_A = {21: "irs_w2_mod11", 25: "irs_1099nec_ellis", 15: "flowparse_bank_us"}


def _labels(ed: dict, shown: bool = False) -> dict:
    out = {k: (v or {}).get("value") for k, v in (ed.get("extracted_data") or {}).items()}
    return {k: _shown(v) for k, v in out.items()} if shown else out


def _shown(v):
    """A value read back from the workbook as the reader sees it on screen: a
    date cell is a date (D8 typed, shown in the document's own order), a whole
    number in a General cell shows without '.0'."""
    import datetime as dt
    if isinstance(v, (dt.datetime, dt.date)):
        return v.strftime("%m/%d/%Y")
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return v


def _score(gold: dict, by_label: dict) -> tuple[int, list]:
    ok, wrong = 0, []
    for label, exp in gold["headers"].items():
        got = by_label.get(label)
        if values_equal(exp["value"], got, exp["type"]):
            ok += 1
        else:
            wrong.append({"field": label, "expected": exp["value"], "got": got})
    for label in gold.get("absent_slots", []):
        if str(by_label.get(label) or "").strip():
            wrong.append({"field": label, "expected": "", "got": by_label.get(label)})
    return ok, wrong


def _rows(ed: dict) -> list:
    out = []
    for k, v in ed.items():
        if k.endswith("_rows") and isinstance(v, list):
            out.extend(r for r in v if isinstance(r, dict))
    return out


def _tables(gold: dict, ed: dict) -> tuple[str, list]:
    rows, hit, n, wrong = _rows(ed), 0, 0, []
    for t in gold.get("tables") or []:
        for er in t.get("rows") or []:
            n += 1
            vals = [v for v in er.values() if v not in (None, "")]
            if any(all(any(values_equal(v, gv, "money" if isinstance(v, (int, float)) else "text")
                           for gk, gv in gr.items() if not gk.startswith("_"))
                       for v in vals) for gr in rows):
                hit += 1
            else:
                wrong.append({"row": er})
    return f"{hit}/{n}", wrong


def run_a(job: int) -> dict:
    from tests.harness.runner import build_export
    from tests.harness.sheet_reader import sheet_as_result

    name = RUN_A[job]
    sheet = D.CASES[job][1]
    with contextlib.redirect_stdout(io.StringIO()):
        rep = D.replay_job(job)
    ed = rep["extracted_data"]
    gold = json.loads((GOLDEN / f"{name}.json").read_text(encoding="utf-8"))
    ok, wrong = _score(gold, _labels(ed))
    t_hit, t_wrong = _tables(gold, ed)
    grid = D.template_grid(sheet)
    rep["result"].filename = Path(D.CASES[job][0]).name
    with contextlib.redirect_stdout(io.StringIO()):
        ws, shape = build_export([rep["result"]], grid, False)
    x_ok, x_wrong, x_tables = None, [], None
    if ws is not None and shape:
        back = sheet_as_result(ws, shape).extracted_data
        x_ok, x_wrong = _score(gold, _labels(back, shown=True))
        x_tables, _ = _tables(gold, back)
    return {"probe": name, "template": sheet, "n": len(gold["headers"]),
            "fields": ok, "tables": t_hit, "not_exact": wrong + t_wrong,
            "export_fields": x_ok, "export_tables": x_tables, "export_not_exact": x_wrong,
            "model_calls_replayed": len(rep["calls"])}


def harness(out_dir: Path) -> dict:
    from tests.harness import runner
    with contextlib.redirect_stdout(io.StringIO()) as buf:
        report = runner.run(mode="replay", report_dir=out_dir, do_diff=False)
    out = {}
    for doc_id, r in (report.get("documents") or {}).items():
        s, e = r.get("score") or {}, r.get("score_export") or {}
        bad = []
        ok_outcomes = ("correct", "empty_ok", "absent_ok")
        for f, fr in (s.get("fields") or {}).items():
            if fr.get("outcome") not in ok_outcomes:
                bad.append({"field": f, "outcome": fr.get("outcome"),
                            "expected": fr.get("expected"), "got": fr.get("actual")})
        tabs = s.get("tables") or []
        for t in (tabs.values() if isinstance(tabs, dict) else tabs):
            for c in t.get("cells") or []:
                if c.get("outcome") not in ok_outcomes:
                    bad.append({"table": t.get("table"), "row": c.get("row"),
                                "column": c.get("column"), "outcome": c.get("outcome"),
                                "expected": c.get("expected"), "got": c.get("actual")})
            for key in ("missed_rows", "hallucinated_rows"):
                if t.get(key):
                    bad.append({"table": t.get("table"), key: t.get(key)})
        out[doc_id] = {"type": r.get("document_type"), "template": r.get("template"),
                       "extraction": s.get("accuracy"), "export": e.get("accuracy"),
                       "counts": s.get("counts"), "not_exact": bad}
    out["_stats"] = {"cache": report.get("cache_stats"), "log_tail": buf.getvalue()[-800:]}
    return out


def main():
    out_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "t15_outputs/w1").resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    res = {"run_a": [run_a(j) for j in (21, 25, 15)], "harness": harness(out_dir)}
    (out_dir / "w1.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    for r in res["run_a"]:
        print(f"{r['probe']:<22} {r['template']:<15} fields {r['fields']}/{r['n']} tables {r['tables']} | "
              f"export fields {r['export_fields']}/{r['n']} tables {r['export_tables']}")
        for w in r["not_exact"]:
            print("   NOT EXACT", w)
        for w in r["export_not_exact"]:
            print("   EXPORT NOT EXACT", w)
    for d, r in res["harness"].items():
        if d.startswith("_"):
            continue
        print(f"{d:<28} {r['type']:<18} extraction {r['extraction']} export {r['export']}")
        for w in r["not_exact"]:
            print("   NOT EXACT", w)
    print("cache", res["harness"]["_stats"]["cache"])


if __name__ == "__main__":
    main()
