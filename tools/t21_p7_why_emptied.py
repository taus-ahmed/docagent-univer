r"""RUN T21 phase 7 item 1: why does the template import take a text out?
Prints the line of template_structure.py that put the cell holding TEXT into
`emptied` or took it out of `kept`, for every Structure built from the file.

    backend\.venv\Scripts\python.exe tools\t21_p7_why_emptied.py <file.xlsx> <text>
"""
from __future__ import annotations

import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))

WANT = ""


def _where():
    for fr in reversed(traceback.extract_stack()[:-2]):
        if fr.filename.endswith("template_structure.py"):
            return f"line {fr.lineno} in {fr.name}: {fr.line[:90]}"
    return "?"


class _D(dict):
    def __setitem__(self, k, v):
        if WANT in " ".join(str(v).split()).casefold():
            print("EMPTIED", k, "<-", _where())
        super().__setitem__(k, v)


class _S(set):
    owner = None

    def discard(self, k):
        if k in self and self.owner is not None and WANT in " ".join(str(self.owner.v.get(k, "")).split()).casefold():
            print("UNKEPT", k, "<-", _where())
        super().discard(k)

    def add(self, k):
        if self.owner is not None and WANT in " ".join(str(self.owner.v.get(k, "")).split()).casefold():
            print("KEPT", k, "<-", _where())
        super().add(k)


def main():
    global WANT
    sys.stdout.reconfigure(encoding="utf-8")
    import app.services.paths  # noqa: F401
    from app.services import template_structure as ts
    from app.services.template_import import import_file
    WANT = sys.argv[2].casefold()
    orig = ts.Structure.__setattr__

    def setattr_(self, name, value):
        if name == "emptied" and type(value) is dict:
            value = _D(value)
        if name == "kept" and type(value) is set:
            value = _S(value)
            value.owner = self
        orig(self, name, value)

    ts.Structure.__setattr__ = setattr_
    if len(sys.argv) > 4 and sys.argv[3] == "--values":     # r,c: the line of _pairs where `values` / `labels` first hold it
        cell = tuple(map(int, sys.argv[4].split(",")))
        seen = {"values": False, "labels": False}
        prev = [0]

        def tracer(frame, event, arg):
            if frame.f_code.co_name != "_pairs":
                return None

            def local(fr, ev, a):
                for name in ("values", "labels"):
                    hold = fr.f_locals.get(name)
                    if hold is not None and cell in hold and not seen[name]:
                        seen[name] = True
                        print(f"{name} holds {cell} after line {prev[0]}")
                prev[0] = fr.f_lineno
                return local
            return local
        sys.settrace(tracer)
    path = Path(sys.argv[1])
    import_file(path.name, path.read_bytes())


if __name__ == "__main__":
    main()
