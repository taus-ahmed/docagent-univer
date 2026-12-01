"""RUN T10 stage 3: per-document table from a recording's call log
(local_docs/t10/calls_<mode><tag>.json): calls, seconds per call, tokens,
cost, and per call kind. Numbers only.

    backend\\.venv\\Scripts\\python.exe tools\\t10_calls_report.py [calls_record.json ...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def table(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    calls = [c for c in d.get("calls") or [] if c.get("live", True)]
    docs = {}
    for c in calls:
        docs.setdefault(c["doc"], []).append(c)
    print(f"## {Path(path).name}: {len(calls)} live calls, cost ${d.get('total_cost')}, "
          f"refused {d.get('refused')}")
    print("| doc | wall s | calls | kinds | s/call mean (max) | prompt tok | output tok | thinking tok | cost $ |")
    print("|---|---|---|---|---|---|---|---|---|")
    tot = {"p": 0, "o": 0, "t": 0, "c": 0.0}
    for name, cs in docs.items():
        kinds = {}
        for c in cs:
            kinds[c.get("kind", "?")] = kinds.get(c.get("kind", "?"), 0) + 1
        secs = [c["seconds"] for c in cs]
        p = sum(c["prompt_tokens"] for c in cs)
        o = sum(c["output_tokens"] for c in cs)
        t = sum(c["thinking_tokens"] for c in cs)
        cost = sum(c["cost"] for c in cs)
        tot["p"] += p
        tot["o"] += o
        tot["t"] += t
        tot["c"] += cost
        wall = (d.get("summary") or {}).get(name, {}).get("wall")
        print(f"| {name} | {wall} | {len(cs)} | "
              f"{', '.join(f'{k} {v}' for k, v in sorted(kinds.items()))} | "
              f"{sum(secs) / len(secs):.1f} ({max(secs):.1f}) | {p} | {o} | {t} | {cost:.4f} |")
    print(f"| TOTAL | | {len(calls)} | | | {tot['p']} | {tot['o']} | {tot['t']} | {tot['c']:.4f} |")
    by = {}
    for c in calls:
        by.setdefault(c.get("kind", "?"), []).append(c)
    print("\n| call kind | calls | s mean | s max | thinking tok mean | output tok mean |")
    print("|---|---|---|---|---|---|")
    for k, cs in sorted(by.items()):
        n = len(cs)
        print(f"| {k} | {n} | {sum(c['seconds'] for c in cs) / n:.1f} | "
              f"{max(c['seconds'] for c in cs):.1f} | "
              f"{sum(c['thinking_tokens'] for c in cs) / n:.0f} | "
              f"{sum(c['output_tokens'] for c in cs) / n:.0f} |")


if __name__ == "__main__":
    for p in sys.argv[1:] or [ROOT / "local_docs" / "t10" / "calls_record.json"]:
        table(p)
