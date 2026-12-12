"""RUN T21 7B (run 87): second one-off edit of _stack_part_rows - per WORD
overlap, the LAST form row with a word level with the part."""
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "backend" / "engine" / "structure_engine.py"
s = p.read_text(encoding="utf-8")
rep = [
("""    # the printed height of every field's own words, per form row
    ink = [[(g, span(t[1] + t[2])) for g, t in enumerate(prow) if t[1] or t[2]]
           for prow in plans]
""", """    # the printed height of every word of every field, per form row
    ink = [[(g, span([w])) for g, t in enumerate(prow) for w in t[1] + t[2]]
           for prow in plans]
"""),
("""                best, j = 0.0, last
                for k in range(last, len(tops)):
                    if tops[k] >= bottom:
                        break
                    ov = max([min(pb, b) - max(pt, t) for g, (t, b) in ink[k]
                              if (k, g) != (ri, fi)] or [0.0])
                    if ov > best:
                        best, j = ov, k
""", """                j = last
                for k in range(last, len(tops)):
                    if tops[k] >= bottom:
                        break
                    if any(min(pb, b) - max(pt, t) >= 0.5 * min(pb - pt, b - t) > 0
                           for g, (t, b) in ink[k] if (k, g) != (ri, fi)):
                        j = k
"""),
("""    bottom) whose OWN printed words (labels and values of its other fields)
    overlap the part's height the most; a part overlapping no row's words
    stays on the row of the part before it (a form row that writes no cell
    is never chosen).
""", """    bottom) that is the LAST to hold a word of another field printed level
    with the part (overlapping at least half the shorter height); a part
    level with no row's words stays on the row of the part before it (a
    form row that writes no cell is never chosen).
"""),
]
for a, b in rep:
    assert s.count(a) == 1, a[:50]
    s = s.replace(a, b)
p.write_text(s, encoding="utf-8")
print("patched")
