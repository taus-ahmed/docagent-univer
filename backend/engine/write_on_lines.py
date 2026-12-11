"""RUN T21 Phase 4: a line to write on that is typed as underscores.

`VIN ________ PLATE ________` prints two labels and two places for an answer
nobody has written yet. The underscores are a drawn line, not a value: they
are dropped, as dot leaders are (engine/leaders.py), and what stands behind
one begins a cell of its own (`cell_start`). A line of nothing else leaves
the page: the name printed under a signature's line stays, the line does not.

`drop(perc)` returns a copy (the stored reading is never changed), the same
object when the page has no such line; line ids are kept. `blank` on a line
says it had one: the rule for a worksheet of blanks (`structure_geometry.
fill_in_lines`) still asks for it."""
from __future__ import annotations

import re

#: this many underscores are a line to write on (`a__b` is a name)
RUN = re.compile(r"_{3,}")
_ONLY = re.compile(r"[_/\\|.\s]*_{3,}[_/\\|.\s]*")


def _pieces(w) -> list:
    """The printed parts of one word round its drawn lines (`Name:____`,
    `______/______`: none of the second), each where it stands."""
    t = w["text"]
    if _ONLY.fullmatch(t):
        return []
    each = (w["x1"] - w["x0"]) / max(len(t), 1)
    out, at = [], 0
    for m in list(RUN.finditer(t)) + [None]:
        a, b = at, m.start() if m else len(t)
        s = t[a:b]
        if s.strip(" /|\\"):
            x0 = w["x0"] + a * each
            out.append(dict(w, id=w["id"] if not out else f"{w['id']}.w{len(out)}", text=s,
                            x0=round(x0, 2), x1=round(x0 + len(s) * each, 2), **({"cell_start": True} if a else {})))
        at = m.end() if m else b
    return out


def _in_a_sentence(texts) -> bool:
    """`call the office at ____ with questions`: what stands behind the line
    goes on in lower case, so the line is a place inside one sentence; taking
    it out would join or cut the sentence."""
    return any(RUN.fullmatch(t) and t is not texts[0] and texts[k - 1][-1:].islower() and texts[k + 1][:1].islower()
               for k, t in enumerate(texts[:-1]) if k)


def plan_without(plan, ids) -> dict:
    """A stored plan that names lines which held nothing but a line to write
    on, without them (a plan naming a line the page has not is refused)."""
    if not isinstance(plan, dict) or not isinstance(plan.get("regions"), list):
        return plan
    ids, regions = set(ids), []
    for r in plan["regions"]:
        if isinstance(r, dict) and ids & set(r.get("line_ids") or ()):
            r = dict(r, **{k: [i for i in r[k] if i not in ids] for k in
                           ("line_ids", "header_line_ids", "group_header_line_ids", "carried_line_ids") if r.get(k)})
            if not r["line_ids"]:
                continue
        regions.append(r)
    return dict(plan, regions=regions, ignored=[i for i in plan.get("ignored") or []
                                                if (i or {}).get("line_id") not in ids])


def drop(perc: dict) -> dict:
    out = None
    for pi, src in enumerate(perc.get("pages") or []):
        by = {w["id"]: w for w in src.get("words") or []}
        hit = {w["id"] for w in by.values() if RUN.search(str(w.get("text") or ""))}
        if not hit:
            continue
        made, lines, gone = {i: _pieces(by[i]) for i in hit}, [], set()
        for ln in src["lines"]:
            ids = [i for i in ln["word_ids"] if i in by]
            if not hit & set(ids) or _in_a_sentence([by[i]["text"] for i in ids]):
                lines.append(ln)
                continue
            ws, behind = [], False
            for i in ids:
                new = made[i] if i in hit else [by[i]]
                if new and behind:
                    new = [dict(new[0], cell_start=True)] + new[1:]
                behind = not new or (i in hit and RUN.search(by[i]["text"][-3:]) is not None)
                # the bar or stroke between two lines to write on is none of the answers
                if new and len(new) == 1 and new[0]["text"] in ("|", "/", "\\") and new[0].get("cell_start"):
                    new, behind = [], True
                ws += new
                made[i] = new
            if ws:
                lines.append(dict(ln, word_ids=[w["id"] for w in ws], text=" ".join(w["text"] for w in ws),
                                  x0=min(w["x0"] for w in ws), x1=max(w["x1"] for w in ws), blank=True))
            gone |= set(ids)
        kept = {ln["id"] for ln in lines}
        page = dict(src, lines=lines, blank_lines=[ln["id"] for ln in src["lines"] if ln["id"] not in kept])
        page["words"] = [x for w in src["words"] for x in (made.get(w["id"], [w]) if w["id"] in gone else [w])]
        if out is None:
            out = dict(perc, pages=list(perc["pages"]))
        out["pages"][pi] = page
    return out if out is not None else perc
