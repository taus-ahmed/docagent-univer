"""T20 P3 (resumed): list the I14 breaches (one-line text wrapped) of a checker json.

usage: t20_p3b_i14.py docs/t20_check/p10_dev.json
Prints the count per kind and every I14 example (there are few).
"""
import json
import sys


def main(path):
    d = json.load(open(path, encoding="utf-8"))
    files = d["files"]
    items = files.items() if isinstance(files, dict) else enumerate(files)
    n = 0
    for key, entry in items:
        name = entry.get("file") or entry.get("workbook") or key if isinstance(entry, dict) else key
        ex = []
        if isinstance(entry, dict):
            exs = entry.get("examples") or {}
            ex = exs.get("I14", []) if isinstance(exs, dict) else []
            cnt = (entry.get("counts") or entry.get("scores") or {}).get("I14", len(ex))
        else:
            cnt = 0
        if cnt:
            n += cnt
            print(cnt, name)
            for e in ex[:8]:
                print("   ", e)
    print("total I14", n)


if __name__ == "__main__":
    main(sys.argv[1])
