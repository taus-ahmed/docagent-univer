"""RUN T20 P4: run the checker on every workbook of a folder of DEV builds
(a subset rebuilt with --match) and print per-file breaches of the named
invariants, with up to N examples (the checker keeps 6 by default).
python tools/t20_p4_dircheck.py DIR [INV,INV] [N]"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as FC  # noqa: E402

d = Path(sys.argv[1])
invs = (sys.argv[2] if len(sys.argv) > 2 else "I6").split(",")
n = int(sys.argv[3]) if len(sys.argv) > 3 else 6
sys.stdout.reconfigure(encoding="utf-8")
FC.boot()
import fidelity_invariants as FI  # noqa: E402

_orig = FI._ex
FI._ex = lambda out, k, s, n_=6: _orig(out, k, s, n=max(n, 6))
ix = json.loads((FC.CHECK / "dev" / "index.json").read_text(encoding="utf-8"))
tot = {}
for x in sorted(d.glob("*.xlsx")):
    key, kind = x.name[:-5].rsplit(".", 1)
    rel = ix.get(key)
    if not rel:
        continue
    src = Path(rel) if Path(rel).is_absolute() else FC.ROOT / rel
    kind = "organized" if kind == "regular" else kind
    res, _wb = FC.check_file([src], x, kind)
    for k in invs:
        r = res.get(k) or {"breaches": 0, "examples": []}
        tot[(k, kind)] = tot.get((k, kind), 0) + r["breaches"]
        print(f"{x.name[:55]:55} {k} {r['breaches']}")
        for e in r["examples"][:n]:
            print("    ", e)
print({f"{k}/{kind}": v for (k, kind), v in sorted(tot.items())})
