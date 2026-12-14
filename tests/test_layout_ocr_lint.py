"""RUN T22 step 1: scans and digital documents share ONE layout stage.

A layout rule may not ask where a page came from - `origin == "ocr"`,
`page["ocr"]` / `page.get("ocr")`, `style_unknown`. If a scan lacks an input
a rule needs, the READER provides it. The allowed places are the reading
modules (OCR, its readers, deskew, scan noise, scan lines), perception's OCR
functions, review marking of the reading, the slot path's confidence floors
and the fidelity checker (which measures, it does not lay out).

Today's layout sites are a RATCHET (tests/fixtures/layout_ocr_ratchet.json):
a site in a function not listed, or more sites in a listed function, fails.
Removing branches (T22 step 3/4) lowers the counts; lower the ratchet in the
same commit (`python -m tests.test_layout_ocr_lint --write`)."""
from __future__ import annotations

import ast
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RATCHET = ROOT / "tests" / "fixtures" / "layout_ocr_ratchet.json"
SCANNED = [ROOT / "backend" / "engine", ROOT / "backend" / "app" / "services"]

#: reading modules and non-layout modules: whole file allowed
ALLOWED_FILES = {
    "ocr_source.py", "ocr_rapid.py", "scan_noise.py", "two_readers.py", "third_reader.py",
    "scan_lines.py", "scan_worker.py", "ink_weight.py", "picture_text.py",
    "fidelity_invariants.py",          # the checker: measures, never lays out
    "timings.py",                      # stage timings, not a layout rule
    "extractor.py", "slot_extractor.py",   # the slot path's confidence floors
}
#: reading functions inside otherwise-layout files: (file, function)
ALLOWED_FUNCS = {
    ("perception.py", "read_document"), ("perception.py", "ocr_words"),
    ("perception.py", "_read_by_ocr"), ("perception.py", "ocr_pages"),
    ("perception.py", "_read_header_graphic"), ("perception.py", "_wrong_layer"),
    ("perception.py", "_bold_from_ink"), ("perception.py", "level_odd_boxes"),
    ("excel_organized.py", "_second_reading"),     # the second reading's doubts (review marks)
    ("excel_organized.py", "mark_review_cells"),   # review marks on what one reader alone saw
    ("excel_organized.py", "scan_rules"),          # review flags on figures read by OCR
}

PATTERN = re.compile(
    r"""origin["']?\)?\s*[!=]=\s*["']ocr["']|["']ocr["']\s*[!=]=|\.get\(["']ocr["']\)|\[["']ocr["']\]|style_unknown""")


def _funcs(tree):
    """[(first line, last line, qualified name)] of every function."""
    out = []

    def walk(node, prefix):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = f"{prefix}{ch.name}"
                if not isinstance(ch, ast.ClassDef):
                    out.append((ch.lineno, ch.end_lineno, name))
                walk(ch, name + ".")
            else:
                walk(ch, prefix)
    walk(tree, "")
    return out


def sites() -> Counter:
    """{"file::function": number of OCR-origin tests} outside the allowed places."""
    got = Counter()
    for d in SCANNED:
        for f in sorted(d.rglob("*.py")):
            if f.name in ALLOWED_FILES:
                continue
            src = f.read_text(encoding="utf-8")
            if not PATTERN.search(src):
                continue
            fns = _funcs(ast.parse(src))
            for i, line in enumerate(src.splitlines(), 1):
                code = line.split("#", 1)[0]
                n = len(PATTERN.findall(code))
                if not n:
                    continue
                inner = [x for x in fns if x[0] <= i <= x[1]]
                fn = max(inner, key=lambda x: x[0])[2] if inner else "<module>"
                if (f.name, fn.split(".")[-1]) in ALLOWED_FUNCS or (f.name, fn) in ALLOWED_FUNCS:
                    continue
                got[f"{f.relative_to(ROOT).as_posix()}::{fn}"] += n
    return got


def test_no_new_ocr_branch_in_a_layout_module():
    want = json.loads(RATCHET.read_text(encoding="utf-8"))["sites"]
    have = sites()
    worse = {k: (v, want.get(k, 0)) for k, v in have.items() if v > want.get(k, 0)}
    assert not worse, (
        "a layout rule asks where the page came from (origin == 'ocr' / page['ocr'] / style_unknown). "
        "Scans and digital share ONE layout stage: make the READER provide the input instead "
        f"(CLAUDE.md, Common Gotchas). New or grown sites (have, ratchet): {worse}")


def test_ratchet_only_goes_down():
    """A removed site must be removed from the ratchet too, so it cannot come back unseen."""
    want = json.loads(RATCHET.read_text(encoding="utf-8"))
    have = sites()
    stale = {k: (have.get(k, 0), v) for k, v in want["sites"].items() if have.get(k, 0) < v}
    assert not stale, f"sites removed: lower {RATCHET.name} (--write) in the same commit: {stale}"
    assert sum(want["sites"].values()) == want["total"]


def test_the_lint_sees_a_new_branch(tmp_path, monkeypatch):
    """Synthetic: a layout module that branches on the page's origin is caught;
    the same test in a reading module is not."""
    eng = tmp_path / "engine"
    eng.mkdir()
    (eng / "some_layout.py").write_text(
        "def cols(ws):\n    if any(w.get('origin') == 'ocr' for w in ws):\n        return 1\n"
        "    return 0 if page.get('ocr') else 2\n", encoding="utf-8")
    (eng / "scan_noise.py").write_text("def f(w):\n    return w.get('origin') == 'ocr'\n", encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "SCANNED", [eng])
    monkeypatch.setattr(sys.modules[__name__], "ROOT", tmp_path)
    assert sites() == Counter({"engine/some_layout.py::cols": 2})


if __name__ == "__main__":
    if "--write" in sys.argv:
        s = sites()
        RATCHET.parent.mkdir(parents=True, exist_ok=True)
        RATCHET.write_text(json.dumps({"note": "RUN T22: layout sites that branch on a page's origin. "
                                               "Only goes down (tests/test_layout_ocr_lint.py).",
                                       "total": sum(s.values()), "sites": dict(sorted(s.items()))},
                                      indent=1) + "\n", encoding="utf-8")
    for k, v in sorted(sites().items()):
        print(v, k)
    print("total", sum(sites().values()))
