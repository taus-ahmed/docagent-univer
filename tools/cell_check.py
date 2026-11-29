"""RUN T7b (stage 4): every cell of a document's Regular and As Printed sheets
against the PDF's own words, one difference per line.

    backend\\.venv\\Scripts\\python.exe tools\\cell_check.py OUT.md NAME [NAME ...]

NAME is a part of a corpus document name (layout_snapshot.documents()).
Scan pages are read by OCR first (as the download does). Per cell:

  text      the cell's text against its own words read in printed order
            (same tokens; a currency sign joined to its figure is the same)
  shown     the value as the sheet SHOWS it (number format applied) against
            the printed text: a number shown with decimals, separators or
            a sign the page does not print is a difference
  run       the cell's words are one run on the page: no word of another
            cell printed between them on their line
  page      every page word is in a cell or listed as left out with a
            reason; a word in neither is MISSING

Each difference is written with its reason; nothing is summarised as fine.
"""
from __future__ import annotations

import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))


def toks(s):
    t = re.sub(r"(^|\s)([$€£¥₹])\s+(?=[\d.,(-]*\d)", r"\1\2", str(s or ""))
    return t.replace("−", "-").split()


def flat(s):
    return re.sub(r"[\s$€£¥₹,]", "", str(s or "")).replace("−", "-").casefold()


def shown(cell_value, fmt):
    """The text the sheet shows for a value under its number format."""
    if hasattr(cell_value, "year"):
        v = cell_value

        def rep(m):
            return {"yyyy": f"{v.year:04d}", "yy": f"{v.year % 100:02d}",
                    "mmmm": v.strftime("%B"), "mmm": v.strftime("%b"),
                    "mm": f"{v.month:02d}", "dd": f"{v.day:02d}",
                    "d": str(v.day), "m": str(v.month)}[m.group(0)]
        return re.sub(r"yyyy|yy|mmmm|mmm|mm|dd|d|m", rep, (fmt or "mm/dd/yyyy").replace('"', ""))
    from app.services import excel_fit as F
    return F.shown_text(cell_value, fmt)


def check_cells(cells, words, layout):
    """[(page, where, cell text, reason)] for one layout's cells."""
    out = []
    in_cell = {}
    for c in cells:
        ids = c.get("word_ids") or []
        ws = [words[i] for i in ids if i in words]
        where = f"{layout} r{c['row'] + 1} c{c['col'] + 1}"
        pg = ws[0].get("page") if ws else c.get("page")
        for i in ids:
            in_cell.setdefault(i, []).append(c)
        if not ws:
            out.append((pg, where, c.get("text"), "a cell with no page words behind it"))
            continue
        order = sorted(ws, key=lambda w: (w.get("page") or 0, round(w["baseline"]), w["x0"]))
        if toks(" ".join(w["text"] for w in order)) != toks(c.get("text")):
            pr = " ".join(w["text"] for w in order)
            if flat(pr) == flat(c.get("text")):
                out.append((pg, where, c.get("text"),
                            f"same characters, other spacing or order than printed ({pr!r})"))
            else:
                out.append((pg, where, c.get("text"), f"text differs from its words ({pr!r})"))
        v, fmt = c.get("value"), c.get("number_format")
        if isinstance(v, (int, float)) and not isinstance(v, bool) or hasattr(v, "year"):
            s = shown(v, fmt)
            if flat(s) != flat(c.get("text")):
                why = "shown differently from the page"
                if hasattr(v, "year"):
                    why = "a date shown in another notation than printed"
                elif "." in s and "." not in str(c.get("text")):
                    why = "shown with decimals the page does not print"
                elif str(c.get("text")).strip().startswith("(") or str(c.get("text")).endswith("-"):
                    why = "negative shown in the page's own notation"
                out.append((pg, where, c.get("text"), f"{why}: sheet shows {s!r}"))
    return out, in_cell


def check_page_words(perc, in_cell, excluded, layout, skipped=()):
    out = []
    skipped_pages = {}
    for why in skipped or ():
        m = re.match(r"page (\d+): (.*)", str(why))
        if m:
            skipped_pages[int(m.group(1))] = m.group(2)
    left = {}
    for e in excluded or []:
        for i in e.get("word_ids") or ([e["word_id"]] if e.get("word_id") else []):
            left[i] = e.get("reason")
        if e.get("line_id"):
            left[("line", e.get("page"), e["line_id"])] = e.get("reason")
    for p in perc["pages"]:
        if p["page"] in skipped_pages:
            out.append((p["page"], layout, "", "page not laid out: " + skipped_pages[p["page"]]))
            continue
        if p.get("needs_ocr"):
            out.append((p["page"], layout, "", "page not read (needs OCR, not read)"))
            continue
        line_of = {}
        for ln in p.get("lines") or []:
            for i in ln["word_ids"]:
                line_of[i] = ln["id"]
        exc_text = {}
        for e in excluded or []:
            if e.get("page") == p["page"]:
                for t in str(e.get("text") or "").split():
                    exc_text[t] = exc_text.get(t, 0) + 1
        for w in p.get("words") or []:
            if w["id"] in in_cell:
                if len(in_cell[w["id"]]) > 1:
                    out.append((p["page"], layout, w["text"], "a word in two cells"))
                continue
            if w["id"] in left or ("line", p["page"], line_of.get(w["id"])) in left:
                continue
            if exc_text.get(w["text"]):
                exc_text[w["text"]] -= 1
                continue
            out.append((p["page"], layout, w["text"], "MISSING: in no cell and not listed as "
                                                      "left out"))
    return out


def run_doc(name, perc):
    import as_printed as AP
    import layout_doc as LD
    import structure_engine as S
    words = {w["id"]: w for p in perc["pages"] for w in p.get("words") or []}
    res = []
    lay = S.layout_document(perc)
    reg = [c for page in lay["pages"] for c in page]
    d, inc = check_cells(reg, words, "Regular")
    res += d
    res += check_page_words(perc, inc, lay["excluded"], "Regular", lay.get("skipped"))
    ld = AP.build(perc, name)
    apc = [c for _s, _b, c in LD.cells(ld)]
    d, inc = check_cells(apc, words, "As Printed")
    res += d
    res += check_page_words(perc, inc, ld.get("excluded"), "As Printed")
    return res, len(reg), len(apc)


def main():
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    import layout_snapshot as LS
    import lo_check as LC
    out, names = Path(sys.argv[1]), sys.argv[2:]
    md = ["# RUN T7b stage 4 - every cell against the PDF's words", "",
          "Generated by tools/cell_check.py. One line per difference: page, sheet and "
          "cell, the cell's text, the reason.", ""]
    done = set()
    for name, perc, err in LS.perceptions():
        hit = next((n for n in names if n in name), None)
        if hit is None or hit in done:
            continue
        done.add(hit)
        if perc is None:
            md.append(f"## {name}\n\nnot read: {err}\n")
            continue
        perc = LC.with_ocr(name, perc)
        diffs, nr, na = run_doc(name, perc)
        md.append(f"## {name}\n")
        md.append(f"Regular {nr} cells, As Printed {na} cells; {len(diffs)} difference(s).\n")
        for pg, where, text, why in diffs:
            md.append(f"- p{pg} {where}: `{str(text)[:70]}` - {why}")
        md.append("")
        print(name, nr, na, len(diffs), flush=True)
    out.write_text("\n".join(md) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
