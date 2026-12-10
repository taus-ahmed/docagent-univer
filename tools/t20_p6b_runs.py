"""RUN T20 P6 attempt 2: the letter-spaced words `engine/letter_spacing`
finds on the pages of documents (cached checker reading). Prints counts per
file and the joined words.

    backend\.venv\Scripts\python.exe tools\t20_p6b_runs.py FILE [FILE ...]
    backend\.venv\Scripts\python.exe tools\t20_p6b_runs.py --dev     (every DEV document)"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "backend" / "engine"))
import fidelity_check as F  # noqa: E402
import letter_spacing as LS  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    if args == ["--dev"]:
        split = json.loads((ROOT / "docs/t20_check/split.json").read_text(encoding="utf-8"))
        args = split["dev"]
    hit = 0
    for f in args:
        p = Path(f) if Path(f).is_absolute() else ROOT / f
        try:
            pages = F.pages_of(p)
        except Exception as e:
            print(f"ERR {p.name}: {type(e).__name__}")
            continue
        found = []
        for pg in pages:
            for piece in LS.runs(pg.get("words") or []):
                if len(piece) > 1:
                    found.append(f"p{pg['page']}:{''.join(w['text'] for w in piece)}"
                                 f"@{piece[0]['top']:.0f},{piece[0]['x0']:.0f}")
        if found:
            hit += 1
            print(f"{len(found):3d} {p.name} | {' '.join(found[:10])[:160]}")
    print(f"files with letter-spaced words: {hit} of {len(args)}")


if __name__ == "__main__":
    main()
