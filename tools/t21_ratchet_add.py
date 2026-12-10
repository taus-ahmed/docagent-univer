"""RUN T21: add a NEW invariant's first-run counts to the ratchet
(tests/fixtures/fidelity_ratchet.json). Existing keys are never changed, so
nothing already ratcheted can be loosened by this tool.

    backend\\.venv\\Scripts\\python.exe tools\\t21_ratchet_add.py I21 I22
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_fidelity_invariants import RATCHET, measure_subset  # noqa: E402


def main(keys) -> int:
    want = json.loads(RATCHET.read_text(encoding="utf-8"))
    got = measure_subset()
    added = 0
    for doc, row in got.items():
        for kind in ("organized", "as_printed"):
            for k in keys:
                if k in want[doc][kind]:
                    continue                    # never touch an existing limit
                want[doc][kind][k] = row[kind].get(k, 0)
                added += 1
                print(f"{doc} {kind} {k} = {want[doc][kind][k]}")
    RATCHET.write_text(json.dumps(want, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    print(f"added {added} entries")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
