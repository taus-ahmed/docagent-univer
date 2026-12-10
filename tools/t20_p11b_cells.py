"""T20 P11b: As Printed cells of a test PDF whose text starts with any given
prefix (col, colspan, x0, x1, align, role). Usage: NAME.pdf PREFIX... [--old]"""
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()
if "--old" in sys.argv:
    spec = importlib.util.spec_from_file_location(
        "as_printed", ROOT / "docs" / "t20_check" / "p11b_old" / "as_printed.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["as_printed"] = mod
    spec.loader.exec_module(mod)
import as_printed as AP  # noqa: E402
import perception as P  # noqa: E402

args = [a for a in sys.argv[1:] if a != "--old"]
perc = P.read_document(ROOT / "tests" / "test_pdfs" / args[0])
ld = AP.build(perc, "x")
sh = ld["sheets"][0]
for b in sh["blocks"]:
    for c in b["cells"]:
        t = str(c.get("text") or "")
        if any(t.startswith(p) for p in args[1:]):
            print(c["page"], c["row"], c["col"], c.get("colspan", 1), round(c.get("x0", 0), 1),
                  round(c.get("x1", 0), 1), c.get("align"), c.get("role"), repr(t[:40]))
