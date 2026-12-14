import sys, json
sys.stdout.reconfigure(encoding="utf-8")
a = json.load(open(sys.argv[1], encoding="utf-8"))
b = json.load(open(sys.argv[2], encoding="utf-8"))
K = ("structure", "moved", "other_column", "split", "joined", "type_format", "extra", "missing", "reading")
for k in a:
    for d in ("regular", "as_printed"):
        x, y = a[k][d], b[k][d]
        if x["structure"] != y["structure"] or x.get("reading") != y.get("reading"):
            print(k, d, " ".join(f"{c}:{x.get(c)}->{y.get(c)}" for c in K if x.get(c) != y.get(c)),
                  "| cols", x.get("same_columns"), "->", y.get("same_columns"))
