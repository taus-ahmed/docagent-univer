"""RUN T20 P4 (attempt 2): run the checker on the workbooks of one or more
DEV build folders whose name contains MATCH (comma list; empty = all) and
print per-file breaches of the named invariants with up to N examples.
python tools/t20_p4b_check.py DIR[,DIR] INV[,INV] MATCH[,MATCH] [N]"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as FC  # noqa: E402

dirs = [Path(p) for p in sys.argv[1].split(",")]
invs = sys.argv[2].split(",")
match = [m for m in sys.argv[3].split(",") if m] if len(sys.argv) > 3 else []
n = int(sys.argv[4]) if len(sys.argv) > 4 else 6
sys.stdout.reconfigure(encoding="utf-8")
FC.boot()
import fidelity_invariants as FI  # noqa: E402

_orig = FI._ex
FI._ex = lambda out, k, s, n_=6: _orig(out, k, s, n=max(n, 6))
ix = json.loads((FC.CHECK / "dev" / "index.json").read_text(encoding="utf-8"))
tot = {}
for d in dirs:
    for x in sorted(d.glob("*.xlsx")):
        if match and not any(m in x.name for m in match):
            continue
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
            if r["breaches"]:
                print(f"{x.name[:55]:55} {k} {r['breaches']}")
            for e in r["examples"][:n]:
                print("    ", e)
print({f"{k}/{kind}": v for (k, kind), v in sorted(tot.items())})
