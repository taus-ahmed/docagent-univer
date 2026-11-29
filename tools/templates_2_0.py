"""RUN T7: the 20 "2.0" templates (create_templates_2_0.py) as grids, for
offline runs (no server, no model).

    from templates_2_0 import templates, grid_of
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def templates() -> list:
    src = (ROOT / "create_templates_2_0.py").read_text(encoding="utf-8")
    m = re.search(r"TEMPLATES = json.loads\(r'''(.*?)'''\)", src, re.S)
    return json.loads(m.group(1))


def grid_of(t) -> dict:
    return json.loads(t["description"])


def by_name(part) -> dict:
    return next(t for t in templates() if part.lower() in t["name"].lower())
