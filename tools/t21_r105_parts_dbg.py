r"""RUN T21 7B (run 105): one-off - run the checker on one DEV document and
print every `_panel_parts` call whose line holds TEXT, with its result and
each gutter test.

    backend\.venv\Scripts\python.exe tools\t21_r105_parts_dbg.py INDEX_DIR DOC TEXT
"""
import json
import subprocess  # noqa: F401
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from tests.harness import bootstrap  # noqa: E402,F401
sys.path.insert(0, str(ROOT / "backend" / "engine"))
import fidelity_invariants as FI  # noqa: E402

ix_dir, doc, find = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
ix = json.loads((ix_dir / "index.json").read_text(encoding="utf-8"))
key, rel = next((k, v) for k, v in sorted(ix.items()) if k.startswith(doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
book = next(ix_dir.glob(key.split(".")[0] + "*.regular.xlsx"), None) or next(ix_dir.glob(doc + "*.regular.xlsx"))
orig = FI._panel_parts


def parts(ws, placed, ln, page_lines):
    out = orig(ws, placed, ln, page_lines)
    if find in " ".join(w["text"] for w in ln["words"]):
        print("PARTS line:", " ".join(w["text"] for w in ln["words"])[:80])
        print("   cells:", [(c.coordinate, str(c.value)[:16], None if x is None else round(x)) for c, x in placed])
        print("   ->", [[c.coordinate for c in g] for g in out])
    return out


FI._panel_parts = parts
print("book", book.name, "src", src.name)
sys.argv = [str(ROOT / "tools" / "fidelity_check.py"), str(src), str(book)]
import runpy  # noqa: E402
runpy.run_path(str(ROOT / "tools" / "fidelity_check.py"), run_name="__main__")
