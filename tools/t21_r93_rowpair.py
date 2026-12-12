r"""RUN T21 7B (run 93, one-off): the pairs of one-line As Printed cells on one
printed line but on different rows (tests/test_t20_p2_rows.py's property),
with their text and boxes.

    python tools\t21_r93_rowpair.py tests\test_pdfs\round2\SampleBill.pdf
"""
import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from tests.harness import bootstrap as bs  # noqa: E402

with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
    import as_printed as AP
    import perception as P
    import printed_rows as PR
    perc = P.read_document(Path(sys.argv[1]))
    words = {(p["page"], w["id"]): w for p in perc["pages"] for w in p.get("words") or []}
    ld = AP.build(perc, Path(sys.argv[1]).stem)
boxes = []
for b in ld["sheets"][0]["blocks"]:
    for c in b["cells"]:
        ws = [w for w in (words.get((c["page"], i)) for i in c.get("word_ids") or []) if w]
        if not ws or c.get("rowspan", 1) != 1 or "\n" in str(c.get("text") or ""):
            continue
        if any(not PR.same_line(a, b2) for a in ws for b2 in ws):
            continue
        boxes.append({"page": c["page"], "row": c["row"], "text": str(c.get("text"))[:40],
                      "top": min(w["top"] for w in ws), "bottom": max(w["bottom"] for w in ws)})
by_row = {}
for x in boxes:
    by_row.setdefault(x["row"], []).append(x)
for i, a in enumerate(boxes):
    for b2 in boxes[i + 1:]:
        if a["page"] != b2["page"] or a["row"] == b2["row"] or not PR.same_line(a, b2):
            continue
        if any(not PR.same_line(c, b2) for c in by_row[a["row"]]) or \
                any(not PR.same_line(c, a) for c in by_row[b2["row"]]):
            continue
        print(a["page"], a["row"], f"{a['top']:.1f}-{a['bottom']:.1f}", repr(a["text"]), "|",
              b2["row"], f"{b2['top']:.1f}-{b2['bottom']:.1f}", repr(b2["text"]))
        for r in (a["row"], b2["row"]):
            print("   row", r, [(x["text"], round(x["top"], 1), round(x["bottom"], 1)) for x in by_row[r]])
