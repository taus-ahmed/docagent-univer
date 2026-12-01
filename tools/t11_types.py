"""RUN T11 R4: cell TYPES on every corpus document, in both layouts.

    backend\\.venv\\Scripts\\python.exe tools\\t11_types.py OUT.json [--code DIR]

Per document, counts of:
  id_number    an identifier stored as a NUMBER: a digit run with a leading
               zero or of 9+ digits, or a figure whose label/heading names an
               identifier (invoice, P.O., account, routing, check, ZIP ...)
  date_text    a printed date (m/d/y, y-m-d, `Sep 1, 2026`) left as TEXT
  amount_text  a printed amount (decimals, separators or a currency sign,
               a sign or parentheses) left as TEXT
  sign_lost    a negative printed amount (leading/trailing minus, parentheses)
               stored as a POSITIVE number
  layouts_differ  the same printed words typed differently in Regular and
               As Printed (number / date / text)
--code DIR measures another checkout's engine (a before/after run)."""
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))
if "--code" in sys.argv:
    _code = Path(sys.argv[sys.argv.index("--code") + 1]).resolve()
    for p in (_code / "backend", _code / "backend" / "engine"):
        sys.path.insert(0, str(p))

_DATE = re.compile(r"(\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}|\d{4}-\d{2}-\d{2}|"
                   r"[A-Z][a-z]{2,8}\.? \d{1,2},? \d{4})")
_AMOUNT = re.compile(r"^[(\-]?[$€£¥₹]?\s?-?(\d{1,3}(,\d{3})+|\d+)\.\d{2}\)?-?$|"
                     r"^[(\-]?[$€£¥₹]\s?-?\d[\d,]*\)?-?$")
_NEG = re.compile(r"^\(.*\)$|^-|-$")
_ID_WORDS = re.compile(r"\b(invoice|inv|p\.?\s?o\.?|purchase order|account|acct|routing|"
                       r"aba|check|cheque|chk|zip|postal|ssn|ein|tin|id|number|no\.?|#)\b",
                       re.I)
_ID_DIGITS = re.compile(r"^0\d+$|^\d{9,}$")


def kind(v) -> str:
    if hasattr(v, "strftime"):
        return "date"
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return "number"
    return "text"


def measure(cells, labels) -> dict:
    out = {"id_number": 0, "date_text": 0, "amount_text": 0, "sign_lost": 0}
    ex = {k: [] for k in out}
    for c in cells:
        t = str(c.get("text") if c.get("text") is not None else c.get("value") or "").strip()
        v = c.get("value")
        k = kind(v)
        lab = labels.get(id(c)) or ""
        if k == "number" and (_ID_DIGITS.match(t.replace(" ", "")) or (
                lab and _ID_WORDS.search(lab) and re.fullmatch(r"\d[\d\-]*", t))):
            out["id_number"] += 1
            ex["id_number"].append(f"{lab[:20]}={t}")
        if k == "text" and _DATE.fullmatch(t):
            out["date_text"] += 1
            ex["date_text"].append(t)
        if k == "text" and _AMOUNT.match(t.replace(" ", "")):
            out["amount_text"] += 1
            ex["amount_text"].append(t)
        if k == "number" and _NEG.search(t.replace(" ", "")) and float(v) > 0:
            out["sign_lost"] += 1
            ex["sign_lost"].append(t)
    out["examples"] = {k: v[:4] for k, v in ex.items() if v}
    return out


def _labels(cells) -> dict:
    """The text to the LEFT on the cell's row and the header above it in its
    column (the nearest cell holding no digit)."""
    by_rc = {}
    for c in cells:
        by_rc[(c.get("page", 0), c["row"], c["col"])] = c
    out = {}
    for c in cells:
        p, r, k = c.get("page", 0), c["row"], c["col"]
        left = next((by_rc[(p, r, j)] for j in range(k - 1, -1, -1) if (p, r, j) in by_rc), None)
        up = next((by_rc[(p, i, k)] for i in range(r - 1, max(-1, r - 40), -1)
                   if (p, i, k) in by_rc and not re.search(r"\d", str(by_rc[(p, i, k)].get("text")))),
                  None)
        out[id(c)] = " ".join(str(x.get("text") or "") for x in (left, up) if x is not None)
    return out


def main():
    import contextlib
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    import as_printed as AP
    import layout_snapshot as LS
    import structure_engine as S
    res = {}
    for name, perc, err in LS.perceptions():
        if err:
            continue
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                lay = S.layout_document(perc)
                ld = AP.build(perc, "x")
        except Exception as e:                      # one document, never the run
            res[name] = {"error": type(e).__name__}
            continue
        reg = []
        for pi, cells in enumerate(lay["pages"]):
            for c in cells:
                c.setdefault("page", pi)
                reg.append(c)
        ap = [c for b in (ld.get("sheets") or [{}])[0].get("blocks") or [] for c in b.get("cells") or []]
        r = {"regular": measure(reg, _labels(reg)), "as_printed": measure(ap, _labels(ap))}
        kr = {frozenset(c.get("word_ids") or []): kind(c.get("value")) for c in reg if c.get("word_ids")}
        diff = [str(c.get("text"))[:20] for c in ap if c.get("word_ids")
                and frozenset(c["word_ids"]) in kr and kr[frozenset(c["word_ids"])] != kind(c.get("value"))]
        r["layouts_differ"] = len(diff)
        r["layouts_differ_examples"] = diff[:4]
        res[name] = r
    Path(sys.argv[1]).write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str),
                                 encoding="utf-8")
    keys = ("id_number", "date_text", "amount_text", "sign_lost")
    for lay_ in ("regular", "as_printed"):
        tot = {k: sum(v.get(lay_, {}).get(k, 0) for v in res.values()) for k in keys}
        print(lay_, tot)
    print("layouts_differ", sum(v.get("layouts_differ", 0) for v in res.values()),
          "documents", len(res))


if __name__ == "__main__":
    main()
