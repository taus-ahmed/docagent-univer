"""RUN T5 item 1: page furniture - lines repeated at the same place on many
pages are left out with a reason; top-of-page furniture is kept once.

Synthetic layouts only (none of them a vendor list): a German bank
statement over four pages, a French five-column ledger over three pages,
a two-page document and a page set whose repeats are too few, each through
the geometry fallback; and a stubbed model plan that glues the title lines
into one region and puts a title line among the table's group lines.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import perception as P        # noqa: E402
import structure_engine as S  # noqa: E402
from tests import t1_pdf      # noqa: E402


def _right(x_right, y, text, size=10):
    return {"x": x_right - 0.556 * size * len(text), "y": y, "text": text, "size": size}


def _t(x, y, text, size=10):
    return {"x": x, "y": y, "text": text, "size": size}


def _texts(lay):
    return [str(c.get("text")) for page in lay["pages"] for c in page]


def _bank_pages(n_pages=4, rows=6):
    """A statement: bank name (16pt), running account line (9pt), column
    heading, rows, a carried balance that DIFFERS on every page at the
    same place, and a footer whose only change is the page number."""
    pages = []
    bal = 1000.0
    for p in range(n_pages):
        it = [_t(40, 750, "Nordsee Sparkasse", 16),
              _t(40, 730, "Konto 4471 0092 Auszug 7", 9),
              _t(40, 700, "Datum"), _t(130, 700, "Buchungstext"), _t(420, 700, "Betrag"),
              _t(500, 700, "Saldo")]
        y = 684
        it += [_t(40, y, "Vortrag"), _right(540, y, f"{bal:,.2f}")]
        for r in range(rows):
            y -= 14
            amt = 10.0 + 3 * r + p
            bal += amt
            it += [_t(40, y, f"{r + 1:02d}.0{p + 1}.2025"), _t(130, y, f"Lastschrift {p}{r}"),
                   _right(460, y, f"{amt:,.2f}"), _right(540, y, f"{bal:,.2f}")]
        it.append(_t(40, 40, f"Kontoauszug Seite {p + 1}", 8))
        pages.append(it)
    return pages


def test_running_header_kept_once_footer_left_out_carried_balance_kept(tmp_path):
    doc = P.read_document(t1_pdf.make(tmp_path / "bank.pdf", _bank_pages()))
    lay = S.layout_document(doc)
    texts = _texts(lay)
    assert texts.count("Nordsee Sparkasse") == 1
    assert sum(1 for t in texts if "Konto 4471" in t) == 1
    assert sum(1 for t in texts if t == "Buchungstext") == 1          # header row once
    # RUN T9 (4.3, owner's rule): a footer is kept ONCE (T5 left it out everywhere)
    assert sum(1 for t in texts if "Kontoauszug" in t) == 1
    reasons = [e["reason"] for e in lay["excluded"] if "Kontoauszug" in e["text"]]
    assert len(reasons) == 3 and all("page footer" in r for r in reasons)  # RUN T9: kept on page 1
    # the carried balance differs on each page: content, on every page
    assert sum(1 for t in texts if t == "Vortrag") == 4
    # nothing left out as furniture holds an amount
    import structure_geometry as G
    for e in lay["excluded"]:
        if "repeated page header" in e["reason"] or "page footer" in e["reason"]:
            assert not any(G.is_amount(t) for t in e["text"].split()), e


def test_three_page_five_column_ledger_in_french(tmp_path):
    pages = []
    for p in range(3):
        it = [_t(40, 760, "Grand livre", 14), _t(40, 744, "Exercice clos", 11),
              _t(40, 716, "Pièce"), _t(110, 716, "Date"), _t(190, 716, "Libellé"),
              _t(380, 716, "Débit"), _t(470, 716, "Crédit")]
        y = 700
        for r in range(5):
            y -= 14
            it += [_t(40, y, f"P{p}{r}7"), _t(110, y, f"0{r + 1}/0{p + 2}/2024"),
                   _t(190, y, f"Écriture {p}-{r}"), _right(420, y, f"{50 + r}.00"),
                   _right(510, y, f"{20 + p}.50")]
        it.append(_t(260, 30, "Confidentiel", 7))
        pages.append(it)
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "gl.pdf", pages)))
    texts = _texts(lay)
    assert texts.count("Grand livre") == 1 and texts.count("Exercice clos") == 1
    assert texts.count("Libellé") == 1 and texts.count("Crédit") == 1
    assert texts.count("Confidentiel") <= 1          # RUN T9: a footer is kept once
    assert sum(1 for e in lay["excluded"] if e["text"] == "Confidentiel") == 2  # RUN T9: kept once, on its first page
    # every row of every page is there
    assert sum(1 for t in texts if t.startswith("Écriture")) == 15


def test_too_few_repeats_is_not_furniture(tmp_path):
    """Two pages, or a line repeated on only two of four pages, never trigger."""
    two = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "two.pdf",
                                                        _bank_pages(n_pages=2))))
    assert not any("page footer" in e["reason"] or "repeated page header" in e["reason"]
                   for e in two["excluded"])
    pages = _bank_pages(n_pages=4)
    pages[0].append(_t(300, 600, "Hinweis: Gebühren 2,50", 10))
    pages[2].append(_t(300, 600, "Hinweis: Gebühren 2,50", 10))
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "four.pdf", pages)))
    assert sum(1 for t in _texts(lay) if "Gebühren" in t) >= 2


def test_stubbed_model_plan_title_glue_and_title_as_group(tmp_path):
    """A model plan that puts two title lines of different sizes in one title
    region gets one cell per title; a large line the plan lists among the
    table's group lines never becomes a group."""
    pages = []
    for p in range(3):
        it = [_t(40, 760, "Harbour Freight Co-op", 15), _t(40, 742, "Members ledger", 11),
              _t(40, 716, "Ref"), _t(140, 716, "Day"), _t(400, 716, "Sum")]
        y = 700
        for g in range(2):
            y -= 16
            it += [_t(40, y, f"7{p}{g}1"), _t(90, y, f"MEMBER {chr(65 + g)}{p}")]
            for r in range(2):
                y -= 14
                it += [_t(40, y, f"R{p}{g}{r}"), _t(140, y, f"0{r + 1}/1{g}/2023"),
                       _right(440, y, f"{9 + r}.25")]
        pages.append(it)
    doc = P.read_document(t1_pdf.make(tmp_path / "m.pdf", pages))
    plans = {}
    for page in doc["pages"]:
        lines = page["lines"]
        big = [ln["id"] for ln in lines if (ln.get("size") or 0) > 10.5]
        rest = [ln["id"] for ln in lines if ln["id"] not in big]
        groups = [ln["id"] for ln in lines if ln["text"].startswith("7")]
        regions = []
        if page["page"] == 1:
            regions.append({"id": "r1", "kind": "title", "line_ids": big})
            tl, gl = rest, groups
        else:
            regions.append({"id": "r1", "kind": "title", "line_ids": big[:1]})
            tl, gl = big[1:] + rest, big[1:] + groups
        cols = [{"x0": 35, "x1": 130}, {"x0": 130, "x1": 300}, {"x0": 300, "x1": 460,
                                                                 "align": "right"}]
        regions.append({"id": "r2", "kind": "table", "line_ids": tl,
                        "header_line_ids": [rest[0]], "columns": cols,
                        "group_header_line_ids": gl, "continued": False})
        plans[page["page"]] = {"version": 1, "page": page["page"], "regions": regions,
                               "ignored": [], "contradictions": [
                                   {"region": "r2", "x": 130, "why": "stub"},
                                   {"region": "r2", "x": 300, "why": "stub"}]}
    lay = S.layout_document(doc, plans=plans)
    assert set(lay["plan_source"].values()) == {"model"}
    texts = _texts(lay)
    assert texts.count("Harbour Freight Co-op") == 1
    assert texts.count("Members ledger") == 1               # its own cell, once
    groups = [str(c.get("text")) for pg in lay["pages"] for c in pg if c.get("role") == "group"]
    assert not any("ledger" in g for g in groups)
    assert sum(1 for t in texts if t == "Ref") == 1         # header row once
