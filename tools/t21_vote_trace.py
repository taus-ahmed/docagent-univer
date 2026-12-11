"""RUN T21 P4: why one figure of a scan or a picture is or is not read again:
the page read in this process (SCAN_PROCESS=0), and for the given word text
its judgement, its spot readings and the vote.

    backend\\.venv\\Scripts\\python.exe tools\\t21_vote_trace.py SOURCE TEXT"""
import contextlib
import io
import os
import sys
from pathlib import Path

os.environ["SCAN_PROCESS"] = "0"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

F.boot()
import perception as P  # noqa: E402
import two_readers as R  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
src, want = str(Path(sys.argv[1]).resolve()), sys.argv[2]
with contextlib.redirect_stdout(io.StringIO()):
    perc = P.read_document(src)
    P.ocr_pages(perc, src)
ids = {w["id"] for p in perc["pages"] for w in p.get("words") or [] if str(w["text"]) == want}
print("words reading", want, ids)

old_judge, old_again, old_vote = R._judge_words, R._read_again, R._by_the_vote


def judge(ask, seen, lost, poor=False):
    bad, junk = old_judge(ask, seen, lost, poor)
    for w in ask:
        if w["id"] in ids:
            print("asked", w["id"], "first other reading:", repr(seen["at"](w)), "in bad:",
                  [b for b in bad if b["id"] == w["id"]], "lost:", w["id"] in lost, "poor:", poor)
    print("bad on the page:", len(bad), "figures among them:", sum(any(c.isdigit() for c in str(b["text"])) for b in bad))
    return bad, junk


def again(bad, ask, words, seen, lost=()):
    old_again(bad, ask, words, seen, lost)
    for b in bad:
        if b["id"] in ids:
            print("after the spot readings:", b)


def vote(bad, p, said):
    for b in bad:
        if b["id"] in ids:
            print("to the vote:", b.get("vote"), "says:", b.get("says"))
    return old_vote(bad, p, said)


R._judge_words, R._read_again, R._by_the_vote = judge, again, vote
R.reconcile_perception(perc, src, None)
for p in perc["pages"]:
    for d in p.get("doubt") or []:
        if d["id"] in ids:
            print("doubt", d)
