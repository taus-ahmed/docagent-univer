"""RUN T21 7B (run 87): one-off edit of structure_engine._stack_part_rows -
a part goes to the form row whose printed words it overlaps most."""
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "backend" / "engine" / "structure_engine.py"
s = p.read_text(encoding="utf-8")
old_doc = """    TRIGGER: a field of >= 2 print parts and no value, with a box; a part
    goes to the LAST form row (from the box's own) whose top is at most the
    page's row tolerance below the part's top and above the box's bottom.
"""
new_doc = """    TRIGGER: a field of >= 2 print parts and no value, with a box; a part
    goes to the form row (from the box's own, its top above the box's
    bottom) whose OWN printed words (labels and values of its other fields)
    overlap the part's height the most; a part overlapping no row's words
    stays on the row of the part before it (a form row that writes no cell
    is never chosen).
"""
old_head = """    sizes = [w.get("size") or 8 for w in page["words"]]
    tol = 0.6 * (statistics.median(sizes) if sizes else 8)
    tops = [min(f["box"][1] for f in row) for row in rows]
"""
new_head = """    tops = [min(f["box"][1] for f in row) for row in rows]

    def span(ws):
        return (min(float(w.get("top", w["baseline"])) for w in ws),
                max(float(w.get("bottom", w["baseline"])) for w in ws))
    # the printed height of every field's own words, per form row
    ink = [[(g, span(t[1] + t[2])) for g, t in enumerate(prow) if t[1] or t[2]]
           for prow in plans]
"""
old_pick = """            for part in parts:
                ptop = min(float(w.get("top", w["baseline"])) for w in part)
                j = max((k for k in range(ri, len(tops))
                         if tops[k] <= ptop + tol and tops[k] < bottom), default=ri)
                j = max(j, last)
"""
new_pick = """            for part in parts:
                pt, pb = span(part)
                best, j = 0.0, last
                for k in range(last, len(tops)):
                    if tops[k] >= bottom:
                        break
                    ov = max([min(pb, b) - max(pt, t) for g, (t, b) in ink[k]
                              if (k, g) != (ri, fi)] or [0.0])
                    if ov > best:
                        best, j = ov, k
"""
for a, b in ((old_doc, new_doc), (old_head, new_head), (old_pick, new_pick)):
    assert s.count(a) == 1, a[:40]
    s = s.replace(a, b)
p.write_text(s, encoding="utf-8")
print("patched")
