"""RUN T20 P2: the ratchet subset measured with the CURRENT checker on the
PREVIOUS engine (the HEAD copies of as_printed.py, structure_engine.py and
excel_organized.py in a folder), to re-base an invariant whose checker
definition changed. Prints per document and invariant; writes nothing.

    backend\\.venv\\Scripts\\python.exe tools\\t20_base_measure.py docs\\t20_check\\p2_base_src"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)


def main():
    src = Path(sys.argv[1])
    sys.stdout.reconfigure(encoding="utf-8")
    from tests.test_fidelity_invariants import _boot, measure_subset
    _boot()
    _load("structure_engine", src / "structure_engine.py")
    _load("as_printed", src / "as_printed.py")
    _load("app.services.excel_organized", src / "excel_organized.py")
    m = measure_subset()
    print(json.dumps({Path(d).name: {k: v for k, v in r.items()} for d, r in m.items()}))


if __name__ == "__main__":
    main()
