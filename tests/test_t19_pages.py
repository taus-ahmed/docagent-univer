"""RUN T19 phase 1: a page the user did not tick is NOT READ.

Not by the text layer, not by OCR, not rendered, not stored for Organized /
As Printed, not named by the template-fit check. The engine's lists keep one
entry per FILE page (empty for an unticked page), so page numbers stay the
document's own. Real documents from disk (the committed acceptance set), the
model stubbed: what reaches the model is what the test reads.

The three cases the owner asked for: a table over several pages with the
middle pages unticked; a document whose heading page is unticked; a bundle of
several forms in one file with a subset of pages.
"""
from __future__ import annotations

import copy
import re
from types import SimpleNamespace

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import extractor  # noqa: E402
from core import preprocessor  # noqa: E402

SRC = bs.TESTS_DIR / "fixtures" / "acceptance" / "source_docs"
#: 26 pages, one list over all of them
LONG = SRC / "long_docs" / "long_digital_25pg.pdf"
#: a statement whose headings are on page 1 and whose rows go on to page 2
STATEMENT = SRC / "bank_statement" / "mammoth_2pg.pdf"
#: several forms in one file (a W-2's copies, three pages)
BUNDLE = SRC / "w2" / "pitt_sample_w2.pdf"

TEMPLATE = {"layout": {"cells": {"0,0": {"value": "Payee", "style": {}},
                                 "1,0": {"value": "Total", "style": {}}},
                       "colWidths": [120] * 26, "merges": {},
                       "repeatRows": [], "regions": []},
            "doc_type": "other", "mode": "layout"}

needs = pytest.mark.skipif(not (LONG.exists() and STATEMENT.exists() and BUNDLE.exists()),
                           reason="the acceptance source documents are not on disk")


def _texts(pdf):
    import pdfplumber
    with pdfplumber.open(str(pdf)) as p:
        return [pg.extract_text() or "" for pg in p.pages]


def _sentinels(texts, pattern=r"(?<![A-Za-z0-9])(?=[A-Za-z0-9.,/-]*\d)[A-Za-z0-9][A-Za-z0-9.,/-]{5,}(?![A-Za-z0-9])"):
    """{page: tokens printed on that page and no other} - figures, dates,
    references by default (tokens with a digit), so an instruction word of
    the prompt can never be mistaken for a page's own text."""
    where = {}
    for i, t in enumerate(texts, 1):
        for w in set(re.findall(pattern, t)):
            where.setdefault(w.strip(".,"), set()).add(i)
    out = {}
    for w, pages in where.items():
        if len(pages) == 1 and w:
            out.setdefault(next(iter(pages)), set()).add(w)
    return out


def _words(texts):
    """{page: WORDS (7+ letters) printed on that page and no other}."""
    return _sentinels(texts, pattern=r"(?<![A-Za-z])[A-Za-z]{7,}(?![A-Za-z])")


def _shows(tokens, shown):
    """Is one of the page's own figures on the sheet? A sheet holds a figure
    as a number (15,898.84 -> 15898.84), so the separators are not compared."""
    flat = shown.replace(",", "")
    return any(t in shown or t.replace(",", "") in flat for t in tokens)


def _run(pdf, selected, template=TEMPLATE):
    calls = []

    def extract(**kw):
        calls.append(kw)
        return SimpleNamespace(success=True, parsed_json={"fields": {}},
                               raw_text="{}", tokens_used=0, model_used="stub",
                               error="")

    results = extractor.run_extraction(
        SimpleNamespace(llm=SimpleNamespace(extract=extract)), str(pdf),
        copy.deepcopy(template), selected_pages=selected)
    sent = "\n".join(str(c.get("prompt", "")) + "\n" + str(c.get("text", ""))
                     for c in calls)
    return results, calls, sent


def _pages_of(results):
    """Every FILE page number any record of `results` names."""
    pages = set()
    for r in results:
        ed = getattr(r, "extracted_data", None) or {}
        v = ed.get("validation") or {}
        pages |= {int(p) for p in (v.get("page_origins") or {})}
        for k, rows in ed.items():
            if isinstance(k, str) and k.endswith("_rows") and isinstance(rows, list):
                pages |= {int(row["_page"]) for row in rows
                          if isinstance(row, dict) and row.get("_page")}
        for p in (ed.get("field_provenance") or {}).values():
            if isinstance(p, dict) and p.get("page"):
                pages.add(int(p["page"]))
    return pages


# ── the preprocessor ─────────────────────────────────────────────────────────

class TestValidPages:
    def test_none_is_no_selection(self):
        assert preprocessor.valid_pages(None, 3) is None

    def test_junk_is_dropped_and_pages_kept_once(self):
        assert preprocessor.valid_pages([2, "x", 2.0, True, 99, 1, 2], 3) == {1, 2}

    def test_an_empty_selection_reads_nothing(self):
        assert preprocessor.valid_pages([], 3) == set()
        assert preprocessor.valid_pages([99], 3) == set()


@needs
class TestThePreprocessorReadsOnlyTheSelectedPages:

    @pytest.fixture(scope="class")
    def read(self):
        return preprocessor.preprocess_file(LONG, pages=[1, 4])

    def test_one_entry_per_file_page_and_the_unselected_ones_are_empty(self, read):
        assert read.total_pages == 26
        assert len(read.page_texts) == len(read.page_lines) == len(read.page_origins) == 26
        for n in range(1, 27):
            i = n - 1
            if n in (1, 4):
                assert read.page_texts[i].strip(), f"page {n} was selected and read"
                assert read.page_lines[i]
                assert read.page_origins[i] != preprocessor.SKIPPED
            else:
                assert read.page_texts[i] == "" and read.page_lines[i] == []
                assert read.page_origins[i] == preprocessor.SKIPPED

    def test_only_the_selected_pages_are_rendered(self, read):
        if not any(read.page_images_b64):
            pytest.skip("no page could be rendered here (poppler absent)")
        assert len(read.page_images_b64) == 26
        assert read.page_images_b64[0] and read.page_images_b64[3]
        assert all(im == "" for i, im in enumerate(read.page_images_b64) if i not in (0, 3))

    def test_a_selected_page_reads_exactly_as_without_a_selection(self, read):
        whole = preprocessor.preprocess_file(LONG)
        assert whole.page_texts[0] == read.page_texts[0]
        assert whole.page_texts[3] == read.page_texts[3]
        assert len(whole.page_texts) == 26 and all(t.strip() for t in whole.page_texts[:4])


# ── the engine: what reaches the model, what the result says ─────────────────

@needs
class TestATableOverPagesWithTheMiddleUnticked:
    """Pages 2 and 3 of a four-page span unticked: the model sees pages 1 and
    4 only, the result names them as pages 1 and 4, and says what was left
    out. (The list continues to page 26; those are left out too.)"""

    @pytest.fixture(scope="class")
    def run(self):
        return _run(LONG, [1, 4]), _sentinels(_texts(LONG))

    def test_only_the_selected_pages_reach_the_model(self, run):
        (_results, calls, sent), marks = run
        assert calls
        for n in (1, 4):
            assert any(m in sent for m in marks.get(n, ())), f"page {n} is missing from the prompt"
        for n, toks in marks.items():
            if n in (1, 4):
                continue
            leaked = [m for m in toks if m in sent]
            assert not leaked, f"page {n} reached the model: {leaked[:5]}"

    def test_the_result_names_file_pages_and_the_pages_left_out(self, run):
        (results, _calls, _sent), _marks = run
        assert results and all(r.success for r in results), [r.error for r in results]
        assert _pages_of(results) <= {1, 4}
        v = results[0].extracted_data["validation"]
        assert v["selected_pages"] == [1, 4]
        assert v["pages_not_selected"] == [2, 3] + list(range(5, 27))
        assert v["file_page_count"] == 26
        note = extractor.pages_not_selected_text([2, 3] + list(range(5, 27)), 26)
        assert note in results[0].extracted_data["validation_notes"]
        assert note.startswith("Pages 2, 3, 5, 6") and note.endswith("of 26 were not selected and were not read.")


@needs
class TestTheHeadingPageUnticked:
    """Only page 2 of a two-page statement: the table's headings are on page
    1, which is not read. The engine reads page 2 as a document that starts
    there; nothing of page 1 reaches the model and the page is still page 2."""

    def test_page_two_alone(self):
        (results, calls, sent) = _run(STATEMENT, [2])
        marks = _sentinels(_texts(STATEMENT))
        assert calls
        assert any(m in sent for m in marks.get(2, ()))
        assert not [m for m in marks.get(1, ()) if m in sent]
        assert results and all(r.success for r in results), [r.error for r in results]
        assert _pages_of(results) <= {2}
        v = results[0].extracted_data["validation"]
        assert (v["selected_pages"], v["pages_not_selected"], v["file_page_count"]) == ([2], [1], 2)
        assert extractor.pages_not_selected_text([1], 2) == "Page 1 of 2 was not selected and was not read."


@needs
class TestABundleWithASubsetOfPages:
    """Several forms in one file, the first and the last page ticked: every
    record the splitter makes names only those pages."""

    def test_first_and_last_page(self):
        texts = _texts(BUNDLE)
        n = len(texts)
        assert n >= 3, "the bundle fixture should have several pages"
        results, calls, sent = _run(BUNDLE, [1, n])
        marks = _sentinels(texts)
        assert calls
        for k, toks in marks.items():
            if k in (1, n):
                continue
            assert not [m for m in toks if m in sent], f"page {k} reached the model"
        assert results
        assert _pages_of(results) <= {1, n}
        for r in results:
            v = (r.extracted_data or {}).get("validation") or {}
            assert v.get("selected_pages") == [1, n]
            assert v.get("pages_not_selected") == list(range(2, n))


@needs
class TestEveryPageTickedIsNoChoice:
    """RULE A at the engine: a selection naming every page sends exactly the
    prompts no selection sends, and leaves no 'not selected' note."""

    def test_prompts_identical(self):
        _r1, calls1, _s1 = _run(STATEMENT, None)
        r2, calls2, _s2 = _run(STATEMENT, [1, 2])
        assert [c.get("prompt") for c in calls1] == [c.get("prompt") for c in calls2]
        assert [c.get("text") for c in calls1] == [c.get("text") for c in calls2]
        v = r2[0].extracted_data["validation"]
        assert v["pages_not_selected"] == [] and v["selected_pages"] == [1, 2]
        assert not [n for n in r2[0].extracted_data.get("validation_notes") or []
                    if "not selected" in n]


# ── what is stored for Organized / As Printed, and what they say ─────────────

@needs
class TestThePerceptionStoreReadsOnlyTheSelectedPages:

    def test_pages(self):
        from app.services import perception_store as PS
        assert [p["page"] for p in PS.read(STATEMENT, {}, pages=[2])["pages"]] == [2]
        assert [p["page"] for p in PS.read(STATEMENT, {}, pages=None)["pages"]] == [1, 2]
        assert PS.read(STATEMENT, {}, pages=[]) is None

    def test_the_layout_downloads_hold_the_selected_page_and_name_the_other(self):
        import openpyxl  # noqa: F401
        from app.services import perception_store as PS
        from app.services.excel_organized import structure_result
        texts = _texts(STATEMENT)
        words, figures = _words(texts), _sentinels(texts)
        ed = {"document_type": "bank_statement", "extracted_data": {},
              "extracted_fields": {}, "slot_map": {"fields": [], "tables": []},
              "validation": {"flagged_fields": [], "confidence_map": {},
                             "selected_pages": [2], "pages_not_selected": [1],
                             "file_page_count": 2},
              "validation_notes": [extractor.pages_not_selected_text([1], 2)]}
        rec = SimpleNamespace(filename=STATEMENT.name, original_filename=STATEMENT.name,
                              id=1, s3_key=None, status="completed",
                              get_extracted_data=lambda: ed,
                              perception_json=PS.packed_for(STATEMENT, ed, {}, None, pages=[2]))
        for renderer in ("as_printed", "regular"):
            wb, n, missed = structure_result([(STATEMENT.name, rec, str(STATEMENT))],
                                             renderer=renderer)
            assert n == 1, missed
            doc_sheets = [ws for ws in wb.worksheets
                          if ws.title not in ("Layout check", "Not organized", "Legend")]
            assert doc_sheets
            shown = " ".join(str(c.value) for ws in doc_sheets for row in ws.iter_rows()
                             for c in row if c.value is not None)
            leaked = [w for w in words.get(1, ()) if w in shown]
            assert not leaked, f"{renderer}: page 1 is in the download: {leaked[:5]}"
            assert not _shows(figures.get(1, ()), shown), f"{renderer}: a page 1 figure is in the download"
            assert _shows(figures.get(2, ()), shown), f"{renderer}: page 2 is missing"
            check = wb["Layout check"]
            lines = [str(c.value) for row in check.iter_rows() for c in row if c.value]
            assert any(l == "Page 1 of 2 was not selected and was not read." for l in lines), lines


# ── the words and the forms the server uses ──────────────────────────────────

class TestTheServersWords:

    def test_pages_for_file(self):
        from app.services.uploads import pages_for_file
        assert pages_for_file(None, 0) is None
        assert pages_for_file([1, 2], 3) == [1, 2]            # one list, every file
        assert pages_for_file([[1, 2], None], 0) == [1, 2]
        assert pages_for_file([[1, 2], None], 1) is None
        assert pages_for_file([[1, 2], None], 5) is None

    def test_page_choice_text(self):
        from app.services.uploads import page_choice_text
        assert page_choice_text([]) is None
        assert page_choice_text([{"name": "a.pdf", "pages": [1, 2, 5], "of": 6}]) == "pages 1, 2, 5 of 6"
        assert page_choice_text([{"name": "a.pdf", "pages": [1], "of": 6},
                                 {"name": "b.pdf", "pages": [2, 3], "of": 3}]) == \
            "a.pdf: pages 1 of 6; b.pdf: pages 2, 3 of 3"

    def test_page_choice_mark_and_payload(self):
        from app.services.uploads import page_choice_mark, page_choice_payload, pages_chosen_for
        mark = page_choice_mark(["a.pdf", "b.pdf"], [("a.pdf", 6), ("b.pdf", 3)], [[1, 2, 5], None])
        assert mark == [{"name": "a.pdf", "pages": [1, 2, 5], "of": 6}]
        job = SimpleNamespace(marks=lambda: {"page_choice": mark})
        assert pages_chosen_for(job, "a.pdf") == [1, 2, 5]
        assert pages_chosen_for(job, "b.pdf") is None
        import json
        assert json.loads(page_choice_payload(job, ["a.pdf", "b.pdf"])) == \
            [{"name": "a.pdf", "pages": [1, 2, 5]}, None]
        assert page_choice_payload(SimpleNamespace(marks=lambda: {}), ["a.pdf"]) is None

    def test_the_note(self):
        from app.services.uploads import pages_not_selected_note
        assert pages_not_selected_note({}) is None
        assert pages_not_selected_note({"validation": {"pages_not_selected": [], "file_page_count": 3}}) is None
        assert pages_not_selected_note({"validation": {"pages_not_selected": [3, 4, 6],
                                                       "file_page_count": 6}}) == \
            "Pages 3, 4, 6 of 6 were not selected and were not read."
