"""PDFium is not thread-safe; every render in backend/ holds PDFIUM_LOCK.

CI run #85 died natively (exit 139 / Fatal Python error: Aborted) when two
`perception.not_drawn` renders overlapped on job_worker threads
(DOCUMENT_CONCURRENCY 3). See backend/engine/pdfium_lock.py and
docs/DEPLOY_NOTES.md.
"""
from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
BACKEND = REPO / "backend"
STRESS = REPO / "tests" / "pdfium_stress.py"
PDF = REPO / "tests/fixtures/acceptance/source_docs/bank_statement/mammoth_2pg.pdf"


@pytest.mark.parametrize("run", range(5))
def test_threaded_renders_do_not_crash(run):
    """4 threads x 5 rounds of the real not_drawn / _inks_at renders, in a
    SUBPROCESS: a native abort would otherwise kill pytest. Without the lock
    this crashed 4 of 10 runs on Windows and 3 of 10 on Linux."""
    proc = subprocess.run(
        [sys.executable, str(STRESS), str(PDF), "--threads", "4", "--rounds", "5"],
        capture_output=True, timeout=300, cwd=str(REPO))
    assert proc.returncode == 0, (
        f"exit {proc.returncode}\n" + proc.stderr.decode("utf-8", "replace")[-2000:])


def _guarded(node, parents) -> bool:
    for p in parents:
        if isinstance(p, ast.With) and any(
                "PDFIUM_LOCK" in ast.unparse(item.context_expr) for item in p.items):
            return True
    return False


def _walk(node, parents=()):
    yield node, parents
    for child in ast.iter_child_nodes(node):
        yield from _walk(child, parents + (node,))


def _backend_sources():
    for path in BACKEND.rglob("*.py"):
        if ".venv" in path.parts or "site-packages" in path.parts:
            continue
        yield path


#: modules that call PDFium directly -> the calls that must hold the lock (the
#: document is opened, every object read, and the document closed)
DIRECT_USE = {"backend/engine/hidden_text.py": ("PdfDocument", "_Page", "close")}


def test_every_to_image_call_holds_the_lock():
    unguarded, direct = [], []
    for path in _backend_sources():
        tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
        rel = path.relative_to(REPO).as_posix()
        for node, parents in _walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "to_image" and not _guarded(node, parents)):
                unguarded.append(f"{rel}:{node.lineno}")
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [a.name for a in node.names] + [getattr(node, "module", None) or ""]
                if any(n.split(".")[0] == "pypdfium2" for n in names) and rel not in DIRECT_USE:
                    direct.append(f"{rel}:{node.lineno}")
            # RUN T21 P1: the one module that asks PDFium itself opens the
            # document and reads its objects inside the lock
            if rel in DIRECT_USE and isinstance(node, ast.Call) \
                    and getattr(node.func, "attr", getattr(node.func, "id", "")) in DIRECT_USE[rel] \
                    and not _guarded(node, parents):
                unguarded.append(f"{rel}:{node.lineno}")
    assert not unguarded, f"to_image( outside `with PDFIUM_LOCK:`: {unguarded}"
    assert not direct, (f"pypdfium2 used directly - guard its calls with PDFIUM_LOCK "
                        f"and extend this test: {direct}")


def test_static_check_sees_the_current_call_sites():
    """The check is not vacuous: perception.py's renders are found guarded."""
    src = (BACKEND / "engine" / "perception.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    calls = [(n, p) for n, p in _walk(tree)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and n.func.attr == "to_image"]
    assert len(calls) == 3 and all(_guarded(n, p) for n, p in calls)
