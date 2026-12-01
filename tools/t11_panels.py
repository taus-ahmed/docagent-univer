"""RUN T11 R1: which corpus documents have boxes laid out SIDE BY SIDE
(cells marked `_panel` by structure_engine._place_with_panels), per page, and
how many boxes per band.

    backend\.venv\Scripts\python.exe tools\t11_panels.py OUT.json [--code DIR]

--code DIR measures another checkout's engine (a before/after run); the
documents and the perception cache are this checkout's."""
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))
if "--code" in sys.argv:
    _code = Path(sys.argv[sys.argv.index("--code") + 1]).resolve()
    for p in (_code / "backend", _code / "backend" / "engine"):
        sys.path.insert(0, str(p))


def main():
    import contextlib
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    import layout_snapshot as LS
    import structure_engine as S
    out = {}
    for name, perc, err in LS.perceptions():
        if err:
            continue
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                lay = S.layout_document(perc)
        except Exception as e:                      # one document, never the run
            out[name] = {"error": type(e).__name__}
            continue
        pages = sorted(lay.get("plan_source") or {})
        hit = {}
        for pi, cells in enumerate(lay["pages"]):
            n = sum(1 for c in cells if c.get("_panel"))
            if n:
                hit[str(pages[pi] if pi < len(pages) else pi)] = n
        if hit:
            out[name] = hit
    Path(sys.argv[1]).write_text(json.dumps(out, indent=1), encoding="utf-8")
    for k, v in out.items():
        print(k, v)
    print(len(out), "documents with boxes side by side")


if __name__ == "__main__":
    main()
