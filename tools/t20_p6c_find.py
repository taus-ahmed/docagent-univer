"""RUN T20 P6 attempt 3: the lines of a document (checker's cached reading)
that hold a given text, with their page and words (a short list).

    backend\\.venv\\Scripts\\python.exe tools\\t20_p6c_find.py FILE TEXT [TEXT ...]"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    path, wants = Path(sys.argv[1]), [t.casefold() for t in sys.argv[2:]]
    n = 0
    for p in F.pages_of(path):
        words = sorted(p.get("words") or [], key=lambda w: (round(float(w["top"]) / 3), float(w["x0"])))
        rows = {}
        for w in words:
            rows.setdefault(round(float(w["top"]) / 3), []).append(w)
        for _k, ws in sorted(rows.items()):
            line = " ".join(str(w["text"]) for w in ws)
            if any(t in line.casefold() for t in wants):
                print(f"p{p['page']} top {ws[0]['top']:6.1f}: " + " | ".join(
                    f"{w['text']}@{float(w['x0']):.0f} c{w.get('conf', '')}" for w in ws)[:220])
                n += 1
                if n >= 25:
                    return


if __name__ == "__main__":
    main()
