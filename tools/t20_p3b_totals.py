"""RUN T20 P3 (resumed): totals per invariant of two checker jsons, and the
files where any invariant got WORSE.

    backend\\.venv\\Scripts\\python.exe tools\\t20_p3b_totals.py OLD.json NEW.json
"""
import json
import sys


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    old, new = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:3])
    for kind in ("as_printed", "organized"):
        a, b = old["totals"].get(kind, {}), new["totals"].get(kind, {})
        keys = sorted(set(a) | set(b), key=lambda k: int(k[1:]))
        print(kind, " ".join(f"{k} {a.get(k, 0)}->{b.get(k, 0)}" for k in keys))
    worse = 0
    for f, e in new["files"].items():
        o = old["files"].get(f)
        if o is None:
            continue
        d = [f"{k} {o.get(k, {}).get('breaches', 0)}->{v.get('breaches', 0)}"
             for k, v in e.items() if isinstance(v, dict)
             and v.get("breaches", 0) > o.get(k, {}).get("breaches", 0)]
        if d:
            worse += 1
            print("WORSE", f[-60:], ", ".join(d))
    print("files worse:", worse)


if __name__ == "__main__":
    main()
