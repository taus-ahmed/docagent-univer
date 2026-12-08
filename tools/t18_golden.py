"""RUN T18: the golden snapshot. Every download of every document of v2 dev, v2
sealed, v2 scans and the owner's probe folder.

    backend\\.venv\\Scripts\\python.exe tools\\t18_golden.py --out docs\\t18_golden [--mode record|replay] [--match regex]
        [--only blindset,probe] [--limit 1.00] [--jobs 1/3]

<out>/<set>/<document>.<download>.xlsx, download = template | notemplate | regular
(Organized) | as_printed; the engine's answer as .json beside it. The model's
answers come from local_docs/blindset_cache: `replay` never calls it. A probe's
template is the one the program itself proposes (the inferred grid)."""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import sys
import time
import traceback
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t17_live import ROOT, live  # noqa: E402
import t17_realdocs as RD  # noqa: E402


def todo():
    v2 = ROOT / "local_docs" / "blindset_v2"
    for m in json.loads((v2 / "manifest.json").read_text(encoding="utf-8")):
        t = json.loads((v2 / f"{m['id']}.json").read_text(encoding="utf-8"))
        yield "v2", m["id"], v2 / f"{m['id']}.pdf", t["template"]["grid"]
    for n, p in RD.docs().items():
        yield "probe", n, p, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--mode", default="replay")
    ap.add_argument("--match", default="")
    ap.add_argument("--only", default="v2,probe")
    ap.add_argument("--limit", type=float, default=1.0)
    ap.add_argument("--part", default="0/1", help="k/n: every n-th document, from the k-th")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    import run as B
    k, n = map(int, a.part.split("/"))
    work = [w for i, w in enumerate(todo()) if w[0] in a.only.split(",") and re.search(a.match, w[1]) and i % n == k]
    with live("golden", mode=a.mode, limit=a.limit) as led:
        import extractor
        from connectors.llm_router import LLMRouter
        from tests.harness.llm_cache import CacheMiss
        orch = SimpleNamespace(llm=LLMRouter())
        for group, name, pdf, grid in work:
            out = Path(a.out) / group
            out.mkdir(parents=True, exist_ok=True)
            note, t0, eds = [], time.perf_counter(), {}
            for path in ("notemplate", "template"):
                js = out / f"{name}.{path}.json"
                if js.exists() and not a.force:
                    eds[path] = json.loads(js.read_text(encoding="utf-8"))["records"]
                    continue
                if path == "template" and grid is None:
                    grid = (eds["notemplate"] or [{}])[0].get("inferred_grid")
                    if not grid:
                        eds[path] = []
                        note.append("no template to propose")
                        continue
                led.purpose, buf, err, recs = f"golden {name} {path}", io.StringIO(), "", []
                try:
                    with contextlib.redirect_stdout(buf):
                        td = B.template_data(grid) if path == "template" else None
                        if td and td.get("sheets"):
                            from template_run import run_sheets
                            res = run_sheets(orch, str(pdf), td)
                        else:
                            res = extractor.run_extraction(orch, str(pdf), td)
                    recs = json.loads(json.dumps([dict(r.extracted_data or {}) for r in res if r.success], default=str))
                    err = "; ".join(str(r.error) for r in res if not r.success)
                except (Exception, CacheMiss) as e:
                    err = f"{type(e).__name__}: {e}"
                    buf.write(traceback.format_exc())
                eds[path] = recs
                if err:
                    note.append(f"{path}: {err[:110]}")
                    (out / f"{name}.{path}.log").write_text(buf.getvalue(), encoding="utf-8")
                if recs or not err:
                    js.write_text(json.dumps({"error": err, "records": recs}, ensure_ascii=False), encoding="utf-8")
            grid = grid or (eds["notemplate"] or [{}])[0].get("inferred_grid")
            R = {p: [B.Rec(pdf.name, e) for e in r] for p, r in eds.items()}
            base = R["notemplate"] or R["template"]
            for label, go, fn in (("notemplate", R["notemplate"], lambda x: B.write_notemplate(R["notemplate"], x)),
                                  ("template", R["template"], lambda x: B.write_template(R["template"], grid, x)),
                                  ("regular", True, lambda x: B.write_layout(base, pdf, "regular", x)),
                                  ("as_printed", True, lambda x: B.write_layout(base, pdf, "as_printed", x))):
                x = out / f"{name}.{label}.xlsx"
                if not go or (x.exists() and not a.force):
                    continue
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        missed = fn(x)
                    if missed:
                        note.append(f"{label}: not laid out")
                except Exception as e:
                    note.append(f"{label}: {type(e).__name__}: {e}"[:140])
            print(f"{group}/{name} {time.perf_counter() - t0:.0f}s ${led.spent:.4f} {' | '.join(note)}", flush=True)


if __name__ == "__main__":
    main()
