"""RUN T14 S3b: every value a smaller thinking budget changed, with the page
text beside it, classified for review.

    backend\\.venv\\Scripts\\python.exe tools\\t14_s3b_changes.py OUT_DIR [BASE_TAG]

Compares local_docs/t11/results/<probe>.<BASE_TAG>.json (default `record`,
the default budget) with the trial runs record_f512/f1024/f2048 (fields
calls) and record_p512/p1024/p2048 (page calls), all recorded by
tools/t11_record.py --trial at ONE code version. Rows are matched by their
page and source quote (never by index, so a removed row does not shift every
later row). Each change gets a class:

  format      - equal once case, spaces, $ and thousands commas are ignored
  lost        - the default value is printed, the trial cell is empty
  gained      - the trial value is printed, the default cell was empty
  trial_wrong - the default value is printed, the trial value is not
  trial_right - the trial value is printed, the default value is not
  both / neither printed - left for looking

`printed` = found in the row's own source line (rows) or anywhere in the
document's text layer (fields). Writes OUT_DIR/s3b_changes.json and prints
counts per trial and class."""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
RES = ROOT / "local_docs" / "t11" / "results"
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"
TRIALS = ["f512", "f1024", "f2048", "p512", "p1024", "p2048"]


def norm(v) -> str:
    s = str(v or "").casefold()
    s = re.sub(r"[\s$,]", "", s)
    return s.rstrip(".")


def doc_text(rel: str) -> str:
    try:
        import pdfplumber
        with pdfplumber.open(str(DOCS / f"{rel}.pdf")) as pdf:
            return "\n".join((p.extract_text() or "") for p in pdf.pages)
    except Exception:
        return ""


def load(path: Path):
    d = json.loads(path.read_text(encoding="utf-8"))
    fields, rows = {}, {}
    for ri, rec in enumerate(d.get("records") or []):
        ed = rec.get("extracted_data") or {}
        for k, v in (ed.get("extracted_fields") or {}).items():
            fields[f"r{ri}:{k}"] = str(v)
        for key, rs in ed.items():
            if not (key.endswith("_rows") or key == "table_rows") or not isinstance(rs, list):
                continue
            seen = Counter()
            for row in rs:
                if not isinstance(row, dict):
                    continue
                src = norm(row.get("_source"))
                ident = (f"r{ri}:{key}", row.get("_page"), src)
                seen[ident] += 1
                rows[ident + (seen[ident],)] = row
    return fields, rows


def _cells(row):
    return {norm(v) for k, v in row.items() if not str(k).startswith("_") and norm(v)}


def pair_rows(fa_rows, fb_rows):
    """(ident, default row, trial row) - matched by page and source quote
    first; a row left over is then paired with the leftover row of the same
    table and page sharing the most cell values (at least half), since the
    model may quote one printed line in two ways. Unpaired rows stay alone."""
    out = []
    a_left = [k for k in fa_rows if k not in fb_rows]
    b_left = [k for k in fb_rows if k not in fa_rows]
    for k in fa_rows:
        if k in fb_rows:
            out.append((k, fa_rows[k], fb_rows[k]))
    used = set()
    for ka in a_left:
        ca = _cells(fa_rows[ka])
        best, score = None, 0.0
        for kb in b_left:
            if kb in used or kb[:2] != ka[:2]:
                continue
            cb = _cells(fb_rows[kb])
            s = len(ca & cb) / max(1, len(ca | cb))
            if s > score:
                best, score = kb, s
        if best is not None and score >= 0.5:
            used.add(best)
            out.append((ka, fa_rows[ka], fb_rows[best]))
        else:
            out.append((ka, fa_rows[ka], None))
    for kb in b_left:
        if kb not in used:
            out.append((kb, None, fb_rows[kb]))
    return out


def classify(a, b, printed):
    if norm(a) == norm(b):
        return "format"
    pa, pb = bool(norm(a)) and printed(a), bool(norm(b)) and printed(b)
    if not norm(b) and pa:
        return "lost"
    if not norm(a) and pb:
        return "gained"
    if pa and not pb:
        return "trial_wrong"
    if pb and not pa:
        return "trial_right"
    return "both_printed" if pa and pb else "neither_printed"


def main():
    out_dir = Path(sys.argv[1])
    base = sys.argv[2] if len(sys.argv) > 2 else "record"
    out_dir.mkdir(parents=True, exist_ok=True)
    from t9_record import PROBES
    report, counts = [], {t: Counter() for t in TRIALS}
    for rel in PROBES:
        name = rel.split("/")[-1]
        fa = RES / f"{name}.{base}.json"
        if not fa.exists():
            continue
        text = norm(doc_text(rel))
        fa_fields, fa_rows = load(fa)
        for t in TRIALS:
            fb = RES / f"{name}.record_{t}.json"
            if not fb.exists():
                continue
            fb_fields, fb_rows = load(fb)
            for k in sorted(set(fa_fields) | set(fb_fields)):
                a, b = fa_fields.get(k, ""), fb_fields.get(k, "")
                if a == b:
                    continue
                c = classify(a, b, lambda v: norm(v) in text)
                counts[t][c] += 1
                report.append({"trial": t, "probe": name, "where": f"field {k}",
                               "default": a, "trial_value": b, "class": c})
            pairs = pair_rows(fa_rows, fb_rows)
            for ident, ra, rb in pairs:
                src = (ra or rb or {}).get("_source", "")
                if ra is None or rb is None:
                    c = "row_added" if ra is None else "row_removed"
                    counts[t][c] += 1
                    report.append({"trial": t, "probe": name, "where": f"{ident[0]} p{ident[1]}",
                                   "source": src, "class": c})
                    continue
                line = norm(src)
                for col in sorted(set(ra) | set(rb)):
                    if str(col).startswith("_"):
                        continue
                    a, b = str(ra.get(col, "")), str(rb.get(col, ""))
                    if a == b:
                        continue
                    c = classify(a, b, lambda v: norm(v) in line)
                    counts[t][c] += 1
                    report.append({"trial": t, "probe": name,
                                   "where": f"{ident[0]} p{ident[1]} .{col}",
                                   "source": src, "default": a, "trial_value": b,
                                   "class": c})
    (out_dir / "s3b_changes.json").write_text(json.dumps(report, indent=1, ensure_ascii=False),
                                              encoding="utf-8")
    for t in TRIALS:
        print(t, sum(counts[t].values()), dict(sorted(counts[t].items())))


if __name__ == "__main__":
    main()
