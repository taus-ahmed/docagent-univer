"""RUN T21 Phase 4, step 2: the re-reading ladder measured STEP BY STEP on the
stored readings of tools/t21_spot_try.py, judged against the digital twins
(the same truth and the same decision rule as `t21_spot_try --judge`).

    backend\\.venv\\Scripts\\python.exe tools\\t21_spot_steps.py DOUBT_DIR OUT_DIR

Steps, cumulative (each adds to the one before):
  0  no re-reading: the first reading and the page's own other readings
  a  + the spot enlarged 2x and 3x, grey, by each engine
  b  + stretched contrast, two black-and-white versions, the levelled spot
  c  + the vote per character position (a reading composed from the others)
  d  + the column's shape and sign (what the figures over and under it print)
  e  the decision rule (`overrules` / `settled`) runs in EVERY step: it is how
     a step's candidate is chosen, so it cannot be switched off on its own.
Arithmetic (a column summing to its printed total) is NOT in the engine's
spot reading, so it is no step here.

Which picture a stored reading came from: RapidOCR reads the variants in
order (2x, 2x stretched, 3x, 3x stretched, Otsu, adaptive, [levelled]) and
Tesseract the sheets (2x, 3x stretched, Otsu, adaptive). A spot whose list is
short (an engine read nothing on some picture) cannot be told apart; its
readings of that engine count as step b."""
from __future__ import annotations

import collections
import contextlib
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import t21_spot_try as T  # noqa: E402

RAPID_A = {0, 2}
TESS_A = {0}


def step_of(reads):
    """[(reading, 'a' | 'b')] for the stored readings of one spot."""
    n = collections.Counter(r[2] for r in reads)
    out, k = [], collections.Counter()
    for r in reads:
        e = r[2]
        i = k[e]
        k[e] += 1
        if e == "rapid":
            s = "a" if n[e] >= 6 and i in RAPID_A else "b"
        elif e == "tesseract":
            s = "a" if n[e] == 4 and i in TESS_A else "b"
        else:
            s = "b"
        out.append((r, s))
    return out


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    sys.stdout.reconfigure(encoding="utf-8")
    T._boot()
    import perception as P
    import spot_readings as SR
    items = []
    for f in sorted(out.glob("*.json")):
        d = json.loads((src / f.name).read_text(encoding="utf-8"))
        got = {q["page"]: q["spots"] for q in json.loads(f.read_text(encoding="utf-8"))}
        tw = T.twin(d["rel"])
        with contextlib.redirect_stdout(io.StringIO()):
            digital = P.read_document(str(tw)) if tw else None
        for p in d["pages"]:
            real = T.truth(p, digital) if digital else {}
            by = {w["id"]: w for w in p["words"]}
            for b in p["doubt"]:
                w = by.get(b["id"])
                if w is None or not T.is_fig(b["text"]) or str(b["id"]) not in got.get(p["page"], {}):
                    continue
                page = [(r, 0.6, "tesseract-page") for r in (b.get("readings") or [b.get("other")]) if r]
                items.append((f.stem, p, w, b, step_of(got[p["page"]][str(b["id"])]), page, real.get(b["id"])))

    real_vote, real_kind, real_sign = SR.vote, SR.column_kind, SR.column_sign

    def whole_vote(readings, first="", kind=""):
        # the vote without the reading composed per position
        heard = []
        for t, w, *_e in readings:
            t = SR._clean(t)
            s = SR.shape(t)
            if not t or not re.search(r"\d", t):
                continue
            w = max(0.05, min(1.0, float(w)))
            if not s:
                w *= 0.5
            elif kind and s != kind and not (kind == "figure" and s == "cents"):
                w *= 0.4
            heard.append((t, w))
        if not heard:
            return str(first or ""), 0.0, 0
        total = sum(w for _t, w in heard)
        whole = collections.Counter()
        for t, w in heard:
            whole[t] += w
        best = whole.most_common(1)[0][0]
        return best, whole[best] / total, sum(1 for t, _w in heard if t == best)

    steps = [("0", set(), False, False), ("a", {"a"}, False, False), ("b", {"a", "b"}, False, False),
             ("c", {"a", "b"}, True, False), ("d", {"a", "b"}, True, True)]
    prev = None
    print(f"spots asked {len(items)}, with a digital truth {sum(1 for *_x, r in items if r is not None and T.is_fig(r))}")
    print("step  right  settled  settled-wrong  made-wrong  gained-vs-step-before  lost-vs-step-before")
    for name, use, compose, column in steps:
        SR.vote = real_vote if compose else whole_vote
        SR.column_kind = real_kind if column else (lambda *a, **k: "")
        SR.column_sign = real_sign if column else (lambda *a, **k: "")
        c, now = collections.Counter(), {}
        for idx, (stem, p, w, b, tagged, page, r) in enumerate(items):
            reads = [tuple(x) for x, s in tagged if s in use] + page
            t, share, n, eng = SR.settle(w, p["words"], reads)
            new = t if SR.overrules(w["text"], w["conf"], t, share, n, eng) else w["text"]
            sure = SR.settled(share, n, eng) and new == t
            c["settled"] += sure
            if r is not None and T.is_fig(r):
                ok = T.same(new, r)
                now[idx] = ok
                c["right"] += ok
                c["settled wrong"] += sure and not ok
                c["made wrong"] += T.same(w["text"], r) and not ok
        gain = sum(1 for i, ok in now.items() if ok and prev is not None and not prev[i])
        lost = sum(1 for i, ok in now.items() if not ok and prev is not None and prev[i])
        print(f"{name:5} {c['right']:6} {c['settled']:8} {c['settled wrong']:14} {c['made wrong']:11} "
              f"{gain:22} {lost:20}")
        prev = now
    SR.vote, SR.column_kind, SR.column_sign = real_vote, real_kind, real_sign


if __name__ == "__main__":
    main()
