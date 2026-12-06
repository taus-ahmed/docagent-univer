"""RUN T15 (G1): every corpus PDF in BOTH layouts, rendered with the code under
CODE_ROOT (a checkout of an older commit extracted with `git archive`, or `.`),
so a before/after audit runs the same documents through two engines.

    backend\.venv\Scripts\python.exe tools\t15_corpus_render.py CODE_ROOT OUT_DIR

Writes OUT_DIR/<stem>_as_printed.xlsx and <stem>_organized.xlsx for every PDF
under local_docs/DocAgent_testdocs (scans_made and long_docs included; images
are not laid out by either layout) and OUT_DIR/render_errors.json. A workbook
already in OUT_DIR is kept (re-run to resume). Then:
    backend\.venv\Scripts\python.exe tools\t15_audit.py OUT_DIR OUT.json [--compare BASE.json]
No model call.
"""
import json
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    code, out = Path(argv[0]).resolve(), Path(argv[1]).resolve()
    sys.path.insert(0, str(code))
    from tests.harness.bootstrap import bootstrap
    bootstrap()
    from app.services.excel_organized import structure_result
    out.mkdir(parents=True, exist_ok=True)
    errors = {}
    for pdf in sorted(DOCS.rglob("*.pdf")):
        t = time.perf_counter()
        for r in ("as_printed", "regular"):
            suffix = "as_printed" if r == "as_printed" else "organized"
            dest = out / (pdf.stem + "_" + suffix + ".xlsx")
            if dest.exists():
                continue
            try:
                wb, _laid, _missed = structure_result([(pdf.name, None, pdf)], renderer=r)
                wb.save(dest)
            except Exception as e:  # a render failure is reported, never hidden
                errors[pdf.stem + ":" + suffix] = repr(e)[:300]
                traceback.print_exc()
        print("%-45s %.1f s" % (pdf.stem, time.perf_counter() - t), flush=True)
    (out / "render_errors.json").write_text(json.dumps(errors, indent=1), encoding="utf-8")
    print("errors", len(errors))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
