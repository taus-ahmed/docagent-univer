"""RUN T7: every 2.0 template run against its PDF with the dev STUB provider
(no model call): slots filled / total. NOT accuracy - the stub answers from
the page text by rule; this shows the pipeline completes and what it fills.

    backend\\.venv\\Scripts\\python.exe tools\\templates_stub_run.py OUT.txt

The template -> PDF pairs are the ones T6 used (local_docs/t6/templates_stub_run.txt).
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"


def pairs():
    import templates_2_0 as T
    t6 = (ROOT / "local_docs" / "t6" / "templates_stub_run.txt").read_text(encoding="utf-8")
    rows = [ln for ln in t6.splitlines()[1:] if ln.strip()]
    out = []
    for t in T.templates():
        name = t["name"]
        hit = next((ln for ln in rows if ln.startswith(name[:60].rstrip())), None)
        pdf = None
        if hit:
            part = hit[63:101].strip()
            cands = sorted(DOCS.rglob(Path(part).name + "*")) if part else []
            cands = [c for c in cands if c.as_posix().endswith(".pdf")
                     and Path(part).parent.name in c.as_posix()]
            pdf = cands[0] if cands else None
        out.append((t, pdf))
    return out


def main():
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    from connectors.llm_router import LLMRouter, settings
    import extractor
    import templates_2_0 as T
    settings.PRIMARY_LLM = "stub"
    settings.LLM_FALLBACKS = ""
    orch = SimpleNamespace(llm=LLMRouter())
    out = Path(sys.argv[1])
    lines = [f"{'template':62} {'pdf':40} slots filled/total  rows  flagged  status"]
    for t, pdf in pairs():
        if pdf is None:
            lines.append(f"{t['name'][:62]:62} {'(no pdf found)':40}")
            continue
        grid = T.grid_of(t)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                res = extractor.run_extraction(orch, str(pdf), {"layout": grid,
                                                                "doc_type": t["document_type"],
                                                                "mode": "layout"})
            r = res[0]
            ed = r.extracted_data or {}
            sm = ed.get("slot_map") or {}
            total = len(sm.get("fields") or [])
            filled = sum(1 for v in (ed.get("extracted_fields") or {}).values()
                         if str(v or "").strip())
            nrows = sum(len(v) for k, v in ed.items() if k.endswith("_rows") and isinstance(v, list))
            flagged = len((ed.get("validation") or {}).get("flagged_fields") or [])
            status = "ok" if r.success else f"failed: {r.error}"[:40]
        except Exception as e:            # one template, never the run
            total = filled = nrows = flagged = 0
            status = f"error {type(e).__name__}: {e}"[:60]
        lines.append(f"{t['name'][:62]:62} {pdf.relative_to(DOCS).as_posix()[:40]:40} "
                     f"{filled:5d}/{total:<5d}      {nrows:5d} {flagged:7d}  {status}")
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
