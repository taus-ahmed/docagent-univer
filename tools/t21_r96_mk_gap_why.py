r"""RUN T21 7B (run 96, one-off): write tools/t21_r96_gap_why.py = run 95's
gap_why plus the two later tests of `_gap_bands` (letters per side,
`named_across`) for every run that passes the pitch test."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
s = (ROOT / "tools" / "t21_r95_gap_why.py").read_text(encoding="utf-8")
s = s.replace("RUN T21 7B (run 95, one-off)", "RUN T21 7B (run 96, one-off; run 95 + the later tests)")
s = s.replace(
    '            runs.append(f"[{top:.0f}-{bot:.0f}] lines {len(la)}/{len(lb)} uneven L{u1} R{u2}")',
    '''            extra = ""
            if u1[0] and u2[0] and min(len(la), len(lb)) >= SE.GAP_PANEL_LINES:
                al = [sum(any(ch.isalpha() for ch in str(w["text"])) for w in ws) for ws in (left, right)]
                extra = f" alpha {al} named L->R {named(left, right, tol)} R->L {named(right, left, tol)}"
            runs.append(f"[{top:.0f}-{bot:.0f}] lines {len(la)}/{len(lb)} uneven L{u1} R{u2}{extra}")''')
s = s.replace("def why(page, furniture=()):", '''def named(p, q, tol):
    import printed_rows as PR

    def lines_of(ws):
        out = []
        for y in sorted(w["bottom"] for w in ws):
            if not out or y - out[-1] > 3:
                out.append(y)
        return out
    said = [w for w in q if any(ch.isalpha() for ch in str(w["text"]))]
    own = [w for w in p if any(ch.isalpha() for ch in str(w["text"]))]
    for y in lines_of(p):
        ln = [w for w in p if abs(w["bottom"] - y) <= 3]
        if any(ch.isdigit() for w in ln for ch in str(w["text"])) and not any(
                ch.isalpha() for w in ln for ch in str(w["text"])):
            beside = [w["text"] for w in said if PR.same_line(w, ln[0])]
            above = any(w["bottom"] <= ln[0]["top"] + tol for w in own)
            if beside or not above:
                return f"{[w['text'] for w in ln]} y{y:.0f} beside {beside[:3]} above {above}"
    return None


def why(page, furniture=()):''')
(ROOT / "tools" / "t21_r96_gap_why.py").write_text(s, encoding="utf-8")
print("written")
