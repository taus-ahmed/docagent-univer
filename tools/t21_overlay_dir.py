"""T21 7B: copy a built folder and overlay another folder's workbooks on it.

    python tools/t21_overlay_dir.py <base dir> <overlay dir> <new dir>

The new folder holds every file of <base> (index included), then every
workbook of <overlay> replaces or joins it. Neither input is changed.
"""
import shutil
import sys
from pathlib import Path


def main() -> int:
    base, over, new = (Path(a) for a in sys.argv[1:4])
    if new.exists():
        print(f"refused: {new} exists")
        return 1
    shutil.copytree(base, new)
    n = 0
    for f in sorted(over.glob("*.xlsx")):
        shutil.copy2(f, new / f.name)
        n += 1
    print(f"{new}: {sum(1 for _ in new.iterdir())} files, {n} overlaid from {over}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
