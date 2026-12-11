"""RUN T21: run every test file that names a layout module (As Printed,
Organized, the page reading, the checker, form fields), in one pytest run.

    backend\\.venv\\Scripts\\python.exe tools\\t21_layout_tests.py
"""
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = re.compile("as_printed|structure_engine|excel_organized|perception|structure_geometry|"
                   "fidelity_invariants|acroform|no_probe|generality")
files = [str(p.relative_to(ROOT)) for p in sorted((ROOT / "tests").rglob("test_*.py"))
         if NAMES.search(p.name + p.read_text(encoding="utf-8", errors="replace"))]
print(len(files), "files", flush=True)
sys.exit(subprocess.call([sys.executable, "-m", "pytest", "-q", "--tb=short", *files], cwd=ROOT, env=os.environ))
