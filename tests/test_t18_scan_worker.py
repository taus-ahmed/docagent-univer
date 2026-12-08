"""RUN T18 phase 3: scans read in a process of their own, turns, what the job
says while it waits. The reading itself must be the same, word for word."""
import gc
import os
import threading
import time

import pytest

import job_progress as JP
import ocr_rapid
import scan_worker as SW

needs_rapid = pytest.mark.skipif(not ocr_rapid.installed(), reason="RapidOCR not installed")


@pytest.fixture
def fresh(monkeypatch):
    for k, v in (("_ALL", []), ("_FREE", []), ("_QUEUE", []), ("_JOBS", {})):
        monkeypatch.setattr(SW, k, v)
    for d in SW._SECS.values():
        d.clear()
    monkeypatch.setenv("OCR_ENGINE", "rapidocr")
    monkeypatch.setenv("SCAN_PROCESS", "1")
    monkeypatch.setenv("OCR_WORKERS", "1")
    yield
    for w in SW._ALL:
        w.stop()


@pytest.fixture
def job():
    import llm_contract as C

    def be(n):
        C.CALL_CONTEXT.set({"job_id": n})
    tok = C.CALL_CONTEXT.set({})
    yield be
    C.CALL_CONTEXT.reset(tok)


def _scan(path):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (1240, 800), "white")
    d = ImageDraw.Draw(im)
    f = ImageFont.load_default(size=34)
    for i, t in enumerate(("Invoice Number 48213", "Date 04/11/2026", "Total Due 1,254.00")):
        d.text((90, 120 + 90 * i), t, fill="black", font=f)
    im.save(path, "PDF", resolution=150)
    return str(path)


@needs_rapid
def test_a_page_is_read_the_same_in_the_reading_process(tmp_path, fresh, monkeypatch):
    import perception as P
    from core import preprocessor as PP
    pdf = _scan(tmp_path / "a.pdf")
    monkeypatch.setenv("SCAN_PROCESS", "0")
    here, read = P.ocr_words(pdf, 1, 595.0, 384.0), PP._ocr_read(pdf, 1)
    monkeypatch.setenv("SCAN_PROCESS", "1")
    assert SW.on()
    there, read2 = P.ocr_words(pdf, 1, 595.0, 384.0), PP._ocr_read(pdf, 1)
    assert there == here and here[0]
    assert read["image"].data == read2["image"].data
    assert {k: v for k, v in read.items() if k != "image"} == {k: v for k, v in read2.items() if k != "image"}


@needs_rapid
def test_the_process_dying_once_is_read_again_and_twice_fails_the_file(tmp_path, fresh, monkeypatch, job):
    pdf = _scan(tmp_path / "a.pdf")
    import perception as P
    words = P.ocr_words(pdf, 1, 595.0, 384.0)
    real, dead = SW._Worker.ask, []

    def dying(self, *a):
        if len(dead) < times:
            dead.append(1)
            self.p.kill()
            self.p.wait()
            self.p.poll = lambda: None            # the death is noticed in the pipe
        return real(self, *a)
    monkeypatch.setattr(SW._Worker, "ask", dying)
    times = 1
    assert P.ocr_words(pdf, 1, 595.0, 384.0) == words and len(dead) == 1

    def dies(self, *a):
        raise SW._Died("exit 137")
    monkeypatch.setattr(SW._Worker, "ask", dies)
    with pytest.raises(SW.ScanLostOutsideJob):
        P.ocr_words(pdf, 1, 595.0, 384.0)
    job(7)
    from core import preprocessor as PP
    with pytest.raises(SW.ScanLost):              # never a page quietly left out
        PP.preprocess_file(pdf)
    assert len(SW._FREE) == len(SW._ALL) == 1     # and its turn is given back


@needs_rapid
def test_over_the_memory_limit_the_process_ends_and_not_this_one(tmp_path, fresh, monkeypatch, job):
    monkeypatch.setenv("SCAN_MEMORY_LIMIT_MB", "60")
    job(3)
    with pytest.raises(SW.ScanLost) as e:
        SW.call("ocr_words", _scan(tmp_path / "a.pdf"), 1, 595.0, 384.0)
    assert "memory" in str(e.value)


def test_the_oldest_job_goes_first_and_the_others_are_told(fresh, job, monkeypatch):
    import contextvars
    import llm_contract as C
    order, go = [], threading.Event()
    monkeypatch.setattr(SW._Worker, "ask", lambda self, name, a, k: (order.append(JP.job_id()), go.wait(5)))

    def run(n):
        C.CALL_CONTEXT.set({"job_id": n})
        with SW.hold(f"f{n}", [1, 2]):
            SW.call("ocr_read", page=1)
    ts = []
    for n in (11, 14, 13, 12):
        t = threading.Thread(target=contextvars.Context().run, args=(run, n))
        t.start()
        ts.append(t)
        time.sleep(0.2)
    assert JP.text(11) == "Reading page 1 of 2"
    assert JP.text(12) == "Waiting (1 ahead of you)" and JP.text(14) == "Waiting (3 ahead of you)"
    go.set()
    for t in ts:
        t.join(10)
    assert order == [11, 12, 13, 14]
    assert JP.text(14) == ""


def test_a_job_that_waits_can_be_cancelled(fresh, monkeypatch):
    from cancellation import Cancelled, watching
    monkeypatch.setattr(SW, "_ALL", [SW._Worker()])          # one worker, taken
    with pytest.raises(Cancelled), watching(lambda: True), SW.hold("f", [1]):
        SW.call("ocr_read", page=1)
    assert SW._QUEUE == []


def test_time_left_is_said_once_pages_were_timed(fresh):
    SW._JOBS.update({1: {"read": 10, "check": 10}, 2: {"read": 5, "check": 5}})
    assert SW._waiting_text(2) == "Waiting (1 ahead of you)"
    SW._SECS["read"].extend([5, 5])
    SW._SECS["check"].extend([7])
    assert SW._waiting_text(2) == "Waiting (1 ahead of you), about 3 minutes left"


def test_how_many_processes_the_memory_holds(monkeypatch):
    monkeypatch.delenv("OCR_WORKERS", raising=False)
    monkeypatch.setattr(ocr_rapid, "threads", lambda: 4)
    for mb, n in ((None, 1), (512, 1), (1024, 1), (2048, 1), (4096, 2), (32768, 2)):
        monkeypatch.setattr(SW, "memory_total_mb", lambda: mb)
        assert SW.workers() == n, mb
        assert SW.ceiling_mb() >= 900
    monkeypatch.setenv("OCR_WORKERS", "3")
    assert SW.workers() == 3


def test_a_page_picture_kept_on_disk_is_the_same_and_goes_with_its_document():
    import pickle
    from PIL import Image
    from core.preprocessor import PackedImage
    im = Image.effect_noise((200, 100), 40)
    p = PackedImage(im)
    data = p.data
    p.to_disk()
    name = p._file
    assert p._bytes is None and os.path.exists(name) and p.data == data
    assert p.image().tobytes() == im.tobytes() and pickle.loads(pickle.dumps(p)).data == data
    del p
    gc.collect()
    assert not os.path.exists(name)


class _R:
    def __init__(self, ok, status=None):
        self.success, self.attempts = ok, [] if ok else [{"http_status": status, "error_kind": "transient"}]


def test_a_short_outage_is_waited_out_and_the_job_says_so(monkeypatch, job):
    from app.config import settings
    from connectors import llm_router as LR
    job(21)
    r, said, answers = LR.LLMRouter.__new__(LR.LLMRouter), [], [_R(False, 503), _R(False, 429), _R(True)]
    monkeypatch.setattr(LR.LLMRouter, "_extract", lambda self, *a, **k: answers.pop(0))
    monkeypatch.setattr(time, "sleep", lambda s: said.append((JP.text(21), s)))
    assert r._extract_limited(False, "", "", "P", "", None, 0.0).success
    assert [t for t, _s in said] == ["Waiting for the reader, retrying"] * 2 and JP.text(21) == ""
    monkeypatch.setattr(settings, "OUTAGE_TRIES", 3, raising=False)
    n = []
    monkeypatch.setattr(LR.LLMRouter, "_extract", lambda self, *a, **k: n.append(1) or _R(False, 503))
    said.clear()
    assert not r._extract_limited(False, "", "", "P", "", None, 0.0).success
    assert len(n) == 4 and [s for _t, s in said] == sorted(s for _t, s in said) and sum(s for _t, s in said) < 120
