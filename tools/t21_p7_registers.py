"""RUN T21 P7 item 2: which gold templates are registers (one table, nothing
else). Prints one line per template. Reads templates only."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "engine"))

from app.services.excel_download import is_register  # noqa: E402

for p in sorted((ROOT / "tests" / "gold" / "templates").glob("*.json")):
    grid = json.loads(p.read_text(encoding="utf-8"))
    print(f"{p.stem}: register={is_register(grid)}")
