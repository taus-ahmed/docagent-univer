"""RUN T20 P7: every invariant of the workbooks rebuilt in one folder against
the same documents in an earlier DEV folder (counts per file, then totals).

    backend\\.venv\\Scripts\\python.exe tools\\t20_p7_cmp.py NEW_DIR OLD_AP_DIR OLD_ORG_DIR

NEW_DIR holds `index.json` ({stem: source path}) from tools\\t20_dev_build.py."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fidelity_check as fc  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    new, old_ap, old_org = (Path(a) for a in sys.argv[1:4])
    idx = json.loads((new / "index.json").read_text(encoding="utf-8"))
    tot = {"before": Counter(), "after": Counter()}
    for stem, src in sorted(idx.items()):
        for suffix, od in (("as_printed", old_ap), ("regular", old_org)):
            nb, ob = new / f"{stem}.{suffix}.xlsx", od / f"{stem}.{suffix}.xlsx"
            if not (nb.exists() and ob.exists()):
                continue
            src_p = ROOT / src
            r_new, _ = fc.check_file([src_p], nb)
            r_old, _ = fc.check_file([src_p], ob)
            diff = []
            for k in sorted(set(r_new) | set(r_old)):
                a, b = r_old.get(k, {}).get("breaches", 0), r_new.get(k, {}).get("breaches", 0)
                tot["before"][k] += a
                tot["after"][k] += b
                if a != b:
                    diff.append(f"{k} {a}->{b}")
            print(f"{stem} {suffix}: {', '.join(diff) or 'no change'}")
            for k in ("I8",):
                for e in r_new.get(k, {}).get("examples", [])[:3]:
                    print("   ", k, e)
    keys = sorted(set(tot["before"]) | set(tot["after"]), key=lambda k: int(k[1:]))
    print("TOTAL", " ".join(f"{k} {tot['before'][k]}->{tot['after'][k]}" for k in keys))


if __name__ == "__main__":
    main()
