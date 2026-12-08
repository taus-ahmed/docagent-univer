"""Score a blind-set run (RUN T16).

    backend\\.venv\\Scripts\\python.exe tools\\blindset\\score.py --tag baseline [--md docs\\t16_scorecard_baseline.md]
        [--detail] [--doc S1-0]

Four outputs: `template` (engine answer against the template's cells),
`notemplate` (Download Excel without a template), `regular` (Organized),
`as_printed`. Per value: right / wrong / missing, flagged or not.
`--detail` lists the faults of DEV documents only; sealed ones are never
listed, only added into the per-shape totals."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT):
    sys.path.insert(0, str(p))
SET = ROOT / "local_docs" / "blindset"
FILLS = {"FFFFC7CE", "FFFFEB9C", "FFD9D9D9"}
SKIP = {"legend", "layout check", "not organized", "charts", "anomalies", "categories", "template check"}


def norm(s):
    return re.sub(r"[^0-9a-z]+", "", str(s).casefold())


def number(s):
    """A printed number as a float (percent as a fraction), or None."""
    if isinstance(s, bool) or s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    t = str(s).strip()
    pct = t.endswith("%") or t.endswith("%)")
    neg = (t.startswith("(") and t.endswith(")")) or t.rstrip().endswith("-") or t.lstrip().startswith(("-", "−")) or re.match(r"^[^\d\w]*-", t)
    t = re.sub(r"(?i)aed|usd|gbp|eur|[$£€()%\s−-]", "", t)
    if not re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?|\d+(\.\d+)?|\.\d+", t):
        return None
    v = float(t.replace(",", ""))
    v = v / 100 if pct else v
    return -v if neg else v


DATE_F = ["%m/%d/%Y", "%d %b %Y", "%B %d, %Y", "%Y-%m-%d", "%d-%b-%Y", "%d/%m/%Y", "%b %d, %Y", "%d %B %Y", "%Y-%m-%d %H:%M:%S"]


def iso(s):
    if isinstance(s, (dt.datetime, dt.date)):
        return s.strftime("%Y-%m-%d")
    for f in DATE_F:
        try:
            return dt.datetime.strptime(str(s).strip(), f).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return None


def same(e, got):
    """e: truth entry {text, value, kind}."""
    k = e["kind"]
    if got is None or str(got).strip() == "":
        return False
    if isinstance(got, str) and re.sub(r"\s", "", got) == re.sub(r"\s", "", e["text"]):
        return True                          # exactly as printed (`291.85 CR`, `8.464,93`)
    if k in ("money", "int", "num", "pct", "year"):
        g, w = number(got), e["value"] if isinstance(e["value"], (int, float)) else number(e["text"])
        return g is not None and w is not None and (abs(g - w) < .0051 if k != "pct" else (abs(g - w) < .0002))
    if k == "date":
        return norm(got) == norm(e["text"]) or iso(got) == str(e["value"])
    return norm(got) == norm(e["text"])


class Tally(Counter):
    pass


def printed(t):
    toks, words = set(), set()
    for s in t["strings"]:
        for m in re.findall(r"\d[\d,]*\.?\d*", s["text"]):
            toks.add(m.rstrip(".,").replace(",", ""))
        words |= {w.casefold() for w in re.findall(r"[A-Za-z]{2,}", s["text"])}
        words.add(norm(s["text"]))
    for f in t["fields"]:
        if f["kind"] == "date":
            toks |= set(str(f["value"]).split("-"))
    return toks, words | {"received"}


def on_page(v, toks, words):
    t = str(v)
    for m in re.findall(r"\d[\d,]*\.?\d*", t):
        m = m.rstrip(".,").replace(",", "")
        if m not in toks and m.lstrip("0") not in {x.lstrip("0") for x in toks}:
            f = float(m) if re.fullmatch(r"\d+(\.\d+)?", m) else None
            if f is None or not any(re.fullmatch(r"\d+(\.\d+)?", x) and abs(float(x) - f) < 1e-6 for x in toks):
                return False
    return all(w.casefold() in words for w in re.findall(r"[A-Za-z]{2,}", t))


def ticked(t, option) -> bool:
    """The truth page prints an X directly left of this option."""
    return any(s["text"] == option and any(x["text"] == "X" and x["page"] == s["page"] and 0 < s["box"][0] - x["box"][0] < 20
                                           and abs(s["box"][3] - x["box"][3]) < 4 for x in t["strings"])
               for s in t["strings"])


# -- template path -----------------------------------------------------------
def align(truth, got):
    """Monotone alignment of truth rows to answer rows, most equal cells."""
    n, m = len(truth), len(got)
    sc = [[sum(1 for e, g in zip(tr, gr) if e and same(e, g)) for gr in got] for tr in truth]
    D = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            D[i][j] = max(D[i + 1][j], D[i][j + 1], D[i + 1][j + 1] + sc[i][j] if sc[i][j] else 0)
    i = j = 0
    pairs = []
    while i < n and j < m:
        if sc[i][j] and D[i][j] == D[i + 1][j + 1] + sc[i][j]:
            pairs.append((i, j))
            i, j = i + 1, j + 1
        elif D[i][j] == D[i + 1][j]:
            i += 1
        else:
            j += 1
    # rows between two pairs, same count on both sides: the same rows, all wrong
    out, pi, pj = [], 0, 0
    for a, b in pairs + [(n, m)]:
        if a - pi == b - pj:
            out += [(pi + k, pj + k) for k in range(a - pi)]
        if a < n:
            out.append((a, b))
        pi, pj = a + 1, b + 1
    return out


def sheets_of(recs, grid=None):
    """{sheet name: ed}: the per-sheet results of a multi-sheet template."""
    ed = recs[0]
    if "sheets" in (grid or {}):            # read as one grid, shown per sheet (as the download does)
        from template_sheets import sheet_view
        return {s["name"]: sheet_view(ed, i) for i, s in enumerate(grid["sheets"])}
    if isinstance(ed.get("sheets"), dict):
        return ed["sheets"]
    return {"Sheet1": ed, None: ed}


def score_template(t, res, note):
    from app.core import review
    tp, c = t["template"], Tally()
    toks, words = printed(t)
    recs = res["records"]
    n_truth = sum(1 for f in tp["fields"].values() for e in f.values() if e) + \
        sum(1 for tb in tp["tables"] for row in tb["rows"] for e in row if e)
    c["truth"] = n_truth
    if not recs:
        c["missing"] += n_truth
        c["missing_flagged"] += n_truth            # a loud failure, never silent
        c["failed_docs"] += 1
        note("FAILED", res.get("error"), "")
        return c
    sh = sheets_of(recs, tp.get("grid"))
    if len(recs) > 1:
        note("SPLIT", len(recs), "records")
    any_att = False
    for name, want in tp["fields"].items():
        ed = sh.get(name)
        if ed is None:
            n = sum(1 for e in want.values() if e)
            c["missing"] += n
            c["missing_unflagged"] += n
            continue
        any_att = any_att or bool(review.attention_open(ed))
        got = ed.get("extracted_fields") or {}
        lab = {str(f.get("ref")): f.get("row_label") for f in ((ed.get("slot_map") or {}).get("fields") or [])}
        for r, e in want.items():
            st = review.field_status(ed, r, label=lab.get(r))
            fl, g = not st["resolved"], got.get(r)
            empty = g is None or str(g).strip() == ""
            if e is None:
                if not empty:
                    c["wrong_flagged" if fl else "wrong_unflagged"] += 1
                    note("INVENTED" + ("" if fl else " UNFLAGGED"), r, g)
                elif fl:
                    c["false_flag"] += 1
                    note("ABSENT FLAGGED", r, st["reasons"])
                continue
            judge(c, e, g, fl, st, toks, words, note, r)
    taken = set()                            # (sheet, band): two tables with the same headings are two
    for tb in tp["tables"]:
        ed = sh.get(tb["sheet"]) or {}
        axis = tb.get("rows_axis")
        best = None
        for band in (ed.get("slot_map") or {}).get("tables") or []:
            keyof = {}
            for col in band.get("columns") or []:
                keyof[col.get("row", col.get("col")) if axis else col.get("col")] = col.get("key")
            ks = [keyof.get(x) for x in (axis or tb["cols"])]
            if axis and band.get("orientation") == "columns":
                ks = list(tb["columns"])          # one record per sheet column: keyed by heading
            # two tables over the same sheet columns: the one whose headings these are
            heads = {col.get("col"): norm(col.get("header") or col.get("key")) for col in band.get("columns") or []}
            hit = sum(k is not None for k in ks) and (
                sum(heads.get(x) == norm(h) for x, h in zip(tb["cols"], tb["columns"])),
                sum(k is not None for k in ks), (tb["sheet"], band["name"]) not in taken)
            if hit and (best is None or hit > best[0]):
                best = (hit, band, ks)
        rows = (ed.get(f"{best[1]['name']}_rows") or []) if best else []
        if best:
            taken.add((tb["sheet"], best[1]["name"]))
        if len(recs) > 1 and best:           # one file, several records: the download stacks them
            rows = [r for x in recs for r in x.get(f"{best[1]['name']}_rows") or []]
        ks = best[2] if best else []
        val = lambda row, k: None if k is None else (row.get(k)["value"] if isinstance(row.get(k), dict) else row.get(k))
        got = [[val(row, k) for k in ks] for row in rows]
        pairs = dict(align(tb["rows"], got)) if best else {}
        used = set(pairs.values())
        for i, tr in enumerate(tb["rows"]):
            j = pairs.get(i)
            for q, e in enumerate(tr):
                if j is None:
                    if e:
                        c["missing"] += 1
                        fl = any_att or not review.summarise(review.document_values(ed)).get("resolved", True) \
                            if False else any_att or bool((ed.get("validation") or {}).get("flagged_fields"))
                        c["missing_flagged" if fl else "missing_unflagged"] += 1
                        if q == 0:
                            note("ROW MISSING", i, [x and x["text"] for x in tr])
                    continue
                st = review.row_cell_status(ed, rows[j], ks[q]) if ks[q] else {"resolved": True, "reasons": []}
                g, fl = got[j][q], not st["resolved"]
                if e is None:
                    if g not in (None, "") and str(g).strip() not in ("", "-", "0", "0.00"):
                        c["wrong_flagged" if fl else "wrong_unflagged"] += 1
                        note("INVENTED" + ("" if fl else " UNFLAGGED"), f"row {i} {tb['columns'][q]}", g)
                    continue
                judge(c, e, g, fl, st, toks, words, note, f"row {i} {tb['columns'][q]}")
        for j, gr in enumerate(got):
            if j in used:
                continue
            fl = bool(rows[j].get("_review_required")) or rows[j].get("_confidence") in ("low", "unverified")
            n = sum(1 for g in gr if g not in (None, ""))
            if n == 1 and on_page(next(g for g in gr if g not in (None, "")), toks, words):
                c["heading_rows"] += 1            # a heading the page prints between the rows
                continue
            c["wrong_flagged" if fl else "wrong_unflagged"] += n
            c["extra_rows"] += 1
            note("EXTRA ROW" + ("" if fl else " UNFLAGGED"), j, gr)
    return c


def judge(c, e, g, fl, st, toks, words, note, where):
    if g is None or str(g).strip() == "":
        c["missing"] += 1
        c["missing_flagged" if fl else "missing_unflagged"] += 1
        note("MISSING" + ("" if fl else " UNFLAGGED"), where, e["text"])
    elif same(e, g):
        c["right"] += 1
        if fl:
            why = set(st.get("reasons") or [])
            from app.core import review
            if review.document_only(st):          # RUN T18: a note about the document, never a colour
                c["document_note"] += 1
            elif why and why <= {"date_ambiguous"}:
                c["ambiguous_date_flag"] += 1
            else:
                c["false_flag"] += 1
                note("FALSE FLAG", where, (g, sorted(why)))
    else:
        c["wrong"] += 1
        c["wrong_flagged" if fl else "wrong_unflagged"] += 1
        if not on_page(g, toks, words):
            c["garbage"] += 1
            if not fl:
                c["garbage_unflagged"] += 1
        note("WRONG" + ("" if fl else " UNFLAGGED"), where, (g, "want " + e["text"]))


# -- workbooks ---------------------------------------------------------------
def score_book(t, path, output, note):
    import openpyxl
    c = Tally()
    toks, words = printed(t)
    ent = [e for f in t["fields"] for e in [f] if not (f.get("prose") and output == "regular")]
    c["truth"] = len(ent) + sum(1 for tb in t["tables"] for r in tb["rows"] for e in r if e)
    if not path.exists():
        c["missing"] = c["missing_flagged"] = c["truth"]
        c["failed_docs"] += 1
        note("NO WORKBOOK", path.name, "")
        return c
    wb = openpyxl.load_workbook(path)
    grid = {}                                         # (sheet, row) -> {col: cell}
    for ws in wb.worksheets:
        if ws.title.casefold() in SKIP:
            continue
        for row in ws.iter_rows():
            for x in row:
                if x.value is not None and str(x.value).strip():
                    grid.setdefault((ws.title, x.row), {})[x.column] = x
    flagged = lambda x: x.fill is not None and x.fill.fill_type == "solid" and x.fill.fgColor.rgb in FILLS
    bold_texts = {norm(s["text"]) for s in t["strings"] if s["bold"]}

    def hit(e, x):
        v = x.value
        if same(e, v):
            return True
        if e["kind"] in ("text", "id", "date", "year") or e.get("prose"):
            n = norm(e["text"])
            return len(n) >= 3 and n in norm(v) and isinstance(v, str)
        return False
    used_cells = set()
    # table rows: the sheet row holding most of the truth row's cells
    for tb in t["tables"]:
        for i, tr in enumerate(tb["rows"]):
            cells = [e for e in tr if e]
            best = (0, None)
            for key, row in grid.items():
                h = sum(any(hit(e, x) for x in row.values()) for e in cells)
                if h > best[0]:
                    best = (h, key)
            c["right"] += best[0]
            for e in cells:
                xs = [x for x in grid.get(best[1], {}).values() if hit(e, x)] if best[1] else []
                if xs:
                    typed(c, e, xs[0], note)
                    continue
                where = [x for row in grid.values() for x in row.values() if hit(e, x)]
                c["misplaced" if where else "missing"] += 1
                note("MISPLACED" if where else "MISSING", f"{tb['name']} row {i}", e["text"])
    for e in ent:
        xs = [(k, x) for k, row in grid.items() for x in row.values() if hit(e, x)]
        if not xs:
            c["missing"] += 1
            note("MISSING", e["label"], e["text"])
            continue
        lab, ok = norm(e["label"]), False
        for (s, r), x in xs:
            for rr in (r, r - 1, r - 2):
                if any(lab in norm(y.value) for y in grid.get((s, rr), {}).values()):
                    ok = True
            below = grid.get((s, r + 1), {}).get(x.column)          # a form that prints its labels under the values
            ok = ok or (below is not None and norm(below.value) == lab)
        # a value printed with no label beside it (a letterhead name) is right anywhere
        free = not any(norm(x["text"]).startswith(lab) or lab in norm(x["text"]) for x in t["strings"])
        c["right" if ok or free else "misplaced"] += 1
        if not (ok or free):
            note("MISPLACED", e["label"], e["text"])
        typed(c, e, xs[0][1], note)
    n_cells = 0
    # `1.777,64` is the number 1777.64
    euro = {float(x.replace(".", "").replace(",", ".")) for st in t["strings"]
            for x in re.findall(r"\b\d{1,3}(?:\.\d{3})*,\d{2}\b", st["text"])}
    for (s, r), row in grid.items():
        for x in row.values():
            n_cells += 1
            v = x.value
            good = True
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                good = round(abs(v), 2) in euro or on_page(f"{abs(v):.10g}", toks, words) or on_page(f"{abs(v)*100:.10g}", toks, words)
            elif isinstance(v, str) and output in ("regular", "as_printed"):
                # `Option: checked` is how a tick is said; the state is checked below
                marks = re.findall(r"([^;:]+): (not checked|checked)\b", v)
                good = on_page(re.sub(r": (?:not checked|checked)\b", "", v), toks, words) and all(
                    ticked(t, o.strip()) == (st == "checked") for o, st in marks)
                if not good and norm(v) in norm(t["id"] + ".pdf"):
                    good = True
            if not good and output == "notemplate" and not flagged(x):
                good = False
            if not good:
                c["garbage"] += 1
                c["wrong_flagged" if flagged(x) else "wrong_unflagged"] += 1
                note("GARBAGE" + ("" if flagged(x) else " UNFLAGGED"), x.coordinate, v)
            elif flagged(x):
                amb = x.comment and "day-first" in x.comment.text
                c["ambiguous_date_flag" if amb else "false_flag"] += 1
                note("FALSE FLAG", x.coordinate, (v, (x.comment.text[:70] if x.comment else "")))
            if x.font is not None and x.font.u:
                c["fmt_underline"] += 1
            if output in ("regular", "as_printed") and isinstance(v, str) and norm(v) in bold_texts:
                c["bold_seen"] += 1
                c["bold_kept"] += bool(x.font and x.font.b)
            if isinstance(v, str) and number(v) is not None and ("," in v or "." in v or "%" in v or "(" in v):
                c["fmt_number_as_text"] += 1
                note("NUMBER AS TEXT", x.coordinate, v)
    c["cells"] = n_cells
    return c


def typed(c, e, x, note):
    v, fm = x.value, x.number_format or ""
    if e["kind"] == "year" and isinstance(v, (int, float)) and "," in fm:
        c["fmt_year_comma"] += 1
        note("YEAR COMMA", x.coordinate, v)
    if e["kind"] == "pct" and isinstance(v, str):
        c["fmt_pct_text"] += 1
    if e["kind"] == "date" and isinstance(v, str) and norm(v) == norm(e["text"]):
        d = str(e["value"])
        m = re.match(r"(\d\d)/(\d\d)/", e["text"])
        if not (m and int(m.group(1)) <= 12 and int(m.group(2)) <= 12):
            c["fmt_date_text"] += 1
    if e["kind"] == "id" and isinstance(v, (int, float)):
        c["fmt_id_number"] += 1
        note("ID AS NUMBER", x.coordinate, v)


OUTPUTS = ("template", "notemplate", "regular", "as_printed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--md", default="")
    ap.add_argument("--detail", action="store_true")
    ap.add_argument("--doc", default="")
    ap.add_argument("--output", default="")
    ap.add_argument("--kinds", default="")
    ap.add_argument("--lines", type=int, default=14)
    ap.add_argument("--set", default="blindset")
    a = ap.parse_args()
    SET = ROOT / "local_docs" / a.set
    sys.stdout.reconfigure(encoding="utf-8")
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    from app.services import paths  # noqa: F401
    OUT = ROOT / "local_docs" / "blindset_out" / a.tag
    man = json.loads((SET / "manifest.json").read_text(encoding="utf-8"))
    agg = defaultdict(Tally)
    for m in man:
        if a.doc and not any(m["id"] == x or m["shape"] == x for x in a.doc.split(",")):
            continue
        t = json.loads((SET / f"{m['id']}.json").read_text(encoding="utf-8"))
        for o in OUTPUTS:
            if a.output and o not in a.output.split(","):
                continue
            notes = []
            note = lambda k, w, d: notes.append(f"  {k}: {w}: {d}")
            js = OUT / f"{m['id']}.{o}.json"
            if o in ("template", "notemplate") and not js.exists():
                continue
            c = score_template(t, json.loads(js.read_text(encoding="utf-8")), note) if o == "template" \
                else score_book(t, OUT / f"{m['id']}.{o}.xlsx", o, note)
            c["docs"], c["pages"] = 1, m["pages"]
            if js.exists():
                r = json.loads(js.read_text(encoding="utf-8"))
                c["seconds"], c["cost_micro"] = r["seconds"], int(r["cost"] * 1e6)
            elif (OUT / f"{m['id']}.{o}.time").exists():
                c["seconds"] = float((OUT / f"{m['id']}.{o}.time").read_text())
            scan = "scan" if m["variant"] != "native" else "native"
            for key in ((m["split"], o, m["shape"]), (m["split"], o, "ALL"), (m["split"], o, "ALL " + scan)):
                agg[key].update(c)
            if a.detail and (m["split"] == "dev" or a.set in ("blindset", "blindset_v2")):   # both sealed halves are burned
                ks = [k for k in a.kinds.split("|") if k]
                notes = [x for x in notes if not ks or any(x.strip().startswith(k) for k in ks)]
                print(f"{m['id']} {o} [{t['template']['kind'] if o == 'template' else ''}] "
                      f"{c['right']}/{c['truth']} wrongU={c['wrong_unflagged']} wrongF={c['wrong_flagged']} "
                      f"miss={c['missing']} ff={c['false_flag']}")
                print("\n".join(x[:200] for x in notes[:a.lines]) + ("" if len(notes) <= a.lines else f"\n  ... {len(notes)-a.lines} more"))
    head = "| split | output | shape | docs | values | accuracy | WRONG-UNFLAGGED | WRONG-FLAGGED | MISSING (unflagged) | GARBAGE | misplaced | FALSE-FLAG | amb. date flags | formatting | s/page |"
    L = [head, "|" + "---|" * (head.count("|") - 1)]
    for k in sorted(agg):
        c = agg[k]
        fmt = ", ".join(f"{f[4:]} {c[f]}" for f in sorted(c) if f.startswith("fmt_") and c[f])
        if c["bold_seen"]:
            fmt += f"; bold {c['bold_kept']}/{c['bold_seen']}"
        L.append(f"| {k[0]} | {k[1]} | {k[2]} | {c['docs']} | {c['truth']} | {100*c['right']/max(c['truth'],1):.1f}% | {c['wrong_unflagged']} | "
                 f"{c['wrong_flagged']} | {c['missing']} ({c['missing_unflagged']}) | {c['garbage']} | {c['misplaced']} | {c['false_flag']} | "
                 f"{c['ambiguous_date_flag']} | {fmt} | {c['seconds']/max(c['pages'],1):.1f} |")
    print("\n".join(L) if not a.detail else "\n".join(x for x in L if "ALL" in x))
    (OUT / "score.json").write_text(json.dumps({"|".join(k): dict(v) for k, v in agg.items()}, indent=1), encoding="utf-8")
    if a.md:
        Path(a.md).write_text(f"# Blind set scorecard: {a.tag}\n\n" + "\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
