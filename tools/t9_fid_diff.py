"""RUN T9: page-fidelity before/after per document (tools/page_fidelity.py outputs)."""
import json, sys
sys.stdout.reconfigure(encoding="utf-8")
a = json.load(open(sys.argv[1], encoding="utf-8"))
b = json.load(open(sys.argv[2], encoding="utf-8"))
K = ["pair_relation", "pair_align", "column_split", "separator", "text_cut", "fill_mismatch"]
better = worse = same = 0
items = []
for n in a:
    ta, tb = a[n].get("total", 0), b.get(n, {}).get("total", 0)
    better += tb < ta
    worse += tb > ta
    same += tb == ta
    for k in K:
        if b.get(n, {}).get(k, 0) > a[n].get(k, 0):
            items.append((n, k, a[n].get(k), b[n].get(k), b[n].get("examples", {}).get(k, [])[:3]))
print(f"documents better {better}, worse {worse}, same {same}; check items worse {len(items)}")
for it in items:
    print(it)
