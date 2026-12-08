"""RUN T17 phase 1-3: the scan reader cannot crash the app, keeps no page
picture in memory, and a figure nobody confirmed is never silent."""
import sys

import pytest
from PIL import Image, ImageDraw, ImageFont

from tests.harness import bootstrap as bs

bs.bootstrap()
import ocr_rapid as R  # noqa: E402
import ocr_source as O  # noqa: E402
import two_readers as T  # noqa: E402


@pytest.fixture
def broken(monkeypatch):
    """RapidOCR is installed and does not start."""
    monkeypatch.setenv("OCR_ENGINE", "auto")
    monkeypatch.setattr(R, "_AVAILABLE", [True])
    monkeypatch.setattr(R, "_ENGINE", [])
    monkeypatch.setitem(sys.modules, "rapidocr", None)          # the import fails
    R._CACHE.clear()


def _page():
    im = Image.new("RGB", (1700, 400), "white")
    ImageDraw.Draw(im).text((100, 120), "Invoice total 4,812.60", fill="black", font=ImageFont.load_default(size=64))
    return im


def test_auto_falls_back_to_tesseract_when_the_engine_does_not_start(broken):
    if not O.available()[0]:
        pytest.skip("no Tesseract here")
    src = O.OcrPageSource(_page(), page_number=1)
    assert src.engine == "tesseract"
    assert "4,812.60" in " ".join(w["text"] for w in src.words())
    assert not R.active() and O.reader_identity()["reader"] == "tesseract"


def test_an_engine_asked_for_by_name_is_not_replaced(broken, monkeypatch):
    monkeypatch.setenv("OCR_ENGINE", "rapidocr")
    with pytest.raises(R.EngineUnavailable):
        O.OcrPageSource(_page(), page_number=1)


def test_warm_never_raises(broken):
    assert R.warm() is False


def test_the_cache_keeps_no_picture(monkeypatch):
    monkeypatch.setattr(R, "installed", lambda: True)
    quad = lambda y: [(100, y), (900, y + 18), (900, y + 48), (100, y + 30)]
    lines = [(quad(60 * k), [("word", .9, quad(60 * k))]) for k in range(1, 9)]
    monkeypatch.setattr(R, "_run", lambda arr: lines)
    R._CACHE.clear()
    im = Image.new("RGB", (1700, 700), "white")
    a, da, ap = R.read(im)
    assert ap["deskewed"]                          # it was turned
    assert not any(isinstance(x, Image.Image) for v in R._CACHE.values() for x in v)
    b, db, bp = R.read(im)                         # from the cache: turned the same way
    assert a.tobytes() == b.tobytes() and da == db and ap == bp
    R._CACHE.clear()


def test_threads_follow_the_setting(monkeypatch):
    monkeypatch.setenv("OCR_THREADS", "3")
    assert R.threads() == 3
    monkeypatch.delenv("OCR_THREADS")
    assert 1 <= R.threads() <= 4


def test_an_outsize_page_is_drawn_smaller(tmp_path):
    from pypdf import PdfWriter
    w = PdfWriter()
    w.add_blank_page(612, 792)
    w.add_blank_page(1224, 1584)
    p = tmp_path / "x.pdf"
    w.write(str(p))
    assert O.page_dpi(p, 1) == 300
    assert O.page_dpi(p, 2) * 22 <= O.MAX_SIDE + 22


def _perc():
    words = [{"id": f"p1o{i}", "text": t, "origin": "ocr", "conf": 99, "x0": 50 + 90 * i, "x1": 120 + 90 * i,
              "top": 100, "bottom": 112} for i, t in enumerate(["Total", "512.40", "77.10"])]
    return {"pages": [{"page": 1, "width": 612, "height": 792, "words": words, "lines": []}]}


def test_a_page_without_a_second_reader_is_doubtful():
    perc = _perc()
    ed = {"validation": {"independent_readers": True}, "extracted_fields": {"B1": "77.10"}}
    got = T.reconcile_perception(perc, None, ed)            # no file to look at
    assert [d["text"] for d in got[1]] == ["512.40"]        # the model read the other one
    assert T.reconcile_perception(perc, None, None) == got  # kept on the page


def test_a_model_shown_the_ocr_words_is_no_second_reader():
    got = T.reconcile_perception(_perc(), None, {"extracted_fields": {"B1": "77.10"}})
    assert [d["text"] for d in got[1]] == ["512.40", "77.10"]


def test_no_credit_left_is_said_as_it_is():
    """HTTP 402 told the user to choose another template."""
    import llm_contract as C
    from connectors.gemini_client import classify_http
    assert classify_http(402, b'{"error": {"status": "RESOURCE_EXHAUSTED"}}') == C.QUOTA
    assert "Nothing is wrong with your document" in C.SERVICE_DOWN[C.QUOTA]


def test_a_document_without_credit_names_the_cause(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import extractor
    import llm_contract as C
    from connectors.base import LLMResponse
    from pypdf import PdfWriter
    src = bs.PDF_DIR / "CHQ-001847.pdf"
    llm = SimpleNamespace(extract=lambda **k: LLMResponse(raw_text="", success=False, error="x", error_kind=C.QUOTA))
    got = extractor.run_extraction(SimpleNamespace(llm=llm), str(src), None)
    assert not got[0].success and got[0].error == C.SERVICE_DOWN[C.QUOTA]
