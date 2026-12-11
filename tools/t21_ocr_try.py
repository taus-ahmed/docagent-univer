"""RUN T21: read one page of a file by OCR as the checker does (the scan worker
when it is on) and say what happens.

    backend\\.venv\\Scripts\\python.exe tools\\t21_ocr_try.py SOURCE PAGE"""
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

F.boot()
import pdfplumber  # noqa: E402
import perception as P  # noqa: E402
import scan_worker as SW  # noqa: E402

src, n = sys.argv[1], int(sys.argv[2])
with pdfplumber.open(src) as pdf:
    w, h = float(pdf.pages[n - 1].width), float(pdf.pages[n - 1].height)
print("scan worker on:", SW.on())
try:
    ws, rec = P.ocr_words(src, n, w, h)
    print(len(ws), "words", {k: v for k, v in rec.items() if not k.startswith("_")})
except Exception as e:
    traceback.print_exc()
    print("ERROR", type(e).__name__, str(e)[:300])
