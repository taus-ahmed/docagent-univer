"""RUN T21: read a DEV file again into a page cache, OVERWRITING its entries
there (a reading cached by a faulty call). By the file's absolute path.

    backend\\.venv\\Scripts\\python.exe tools\\t21_cache_redo.py CACHE_DIR SOURCE [SOURCE ...]"""
import hashlib
import os
import sys
from pathlib import Path

os.environ["T21_PERC_CACHE"] = sys.argv[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

F.boot()
import contextlib  # noqa: E402
import io  # noqa: E402
import perception as P  # noqa: E402

for s in sys.argv[2:]:
    src = Path(s).resolve()
    h = hashlib.sha256(src.read_bytes()).hexdigest()[:24]
    with contextlib.redirect_stdout(io.StringIO()):
        perc = P.read_document(src)
        P.ocr_pages(perc, src)
    F._keep(F.CACHE / f"{h}_v{P.PERCEPTION_VERSION}.pkl", perc)
    stale = list(F.CACHE.glob(f"{h}_v{P.PERCEPTION_VERSION}_r*.pkl"))
    print(src.name, len(perc["pages"]), "pages", [p["page"] for p in perc["pages"]],
          "stale second readings (overwritten on the next check):", [x.name for x in stale])
    for x in stale:                      # the second reading of the old first one is out of date
        import two_readers
        with contextlib.redirect_stdout(io.StringIO()):
            two_readers.reconcile_perception(perc, str(src), None)
        F._keep(x, perc)
