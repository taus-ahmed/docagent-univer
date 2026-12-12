"""The merge of ci/speed (docs/CI_SPEED_MERGE_NOTES.md): `pages_of` reads a file
once however many records ask at the same time, and tools/ci_split.py puts a
test file nobody has timed into exactly one shard. No OCR, no model."""
from __future__ import annotations

import json
import os
import statistics
import sys
import threading
import time
from collections import Counter

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()
sys.path.insert(0, str(bs.REPO_DIR / "tools"))

import ci_split  # noqa: E402
import geometry_slots as GS  # noqa: E402
import perception as P  # noqa: E402


@pytest.fixture
def reader(monkeypatch):
    """A slow stand-in for perception: counts the readings of each file."""
    reads = Counter()

    def read_document(path, ocr=False):
        reads[str(path)] += 1
        time.sleep(0.2)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        if text == "broken":
            raise ValueError("unreadable")
        return {"pages": [{"page": n, "text": text} for n in (1, 2, 3)]}
    monkeypatch.setattr(P, "read_document", read_document)
    monkeypatch.setattr(GS, "_CACHE", {})
    monkeypatch.setattr(GS, "_READING", {})
    return reads


def _together(path, n=3):
    """`pages_of` from n threads at once, each asking for its own page."""
    got, start = [None] * n, threading.Barrier(n)

    def ask(i):
        start.wait()
        try:
            got[i] = GS.pages_of(path, [i + 1])
        except ValueError as e:
            got[i] = e
    threads = [threading.Thread(target=ask, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert not any(t.is_alive() for t in threads)
    return got


def test_records_asking_at_once_share_one_reading(reader, tmp_path):
    f = tmp_path / "a.pdf"
    f.write_text("one", encoding="utf-8")
    assert _together(f) == [{n: {"page": n, "text": "one"}} for n in (1, 2, 3)]
    assert reads_of(reader, f) == 1 and GS._READING == {}


def test_another_file_under_the_same_name_is_read_again(reader, tmp_path):
    f = tmp_path / "a.pdf"
    f.write_text("one", encoding="utf-8")
    GS.pages_of(f, [1])
    f.write_text("two!", encoding="utf-8")
    os.utime(f, ns=(1, 1))
    assert GS.pages_of(f, [1])[1]["text"] == "two!"
    assert reads_of(reader, f) == 2


def test_a_failed_reading_is_raised_to_everybody_and_leaves_nothing(reader, tmp_path):
    f = tmp_path / "a.pdf"
    f.write_text("broken", encoding="utf-8")
    assert all(isinstance(x, ValueError) for x in _together(f))
    assert GS._READING == {} and GS._CACHE == {}


def reads_of(reader, f):
    return reader[str(f)]


def test_an_untimed_test_file_lands_in_exactly_one_shard(monkeypatch, tmp_path):
    table = {"tests/test_a.py": 50.0, "tests/test_b.py": 30.0, "tests/test_c.py": 10.0}
    weights = tmp_path / "d.json"
    weights.write_text(json.dumps(table), encoding="utf-8")
    files = [*table, "tests/test_new.py", "tests/test_zz_last.py"]
    monkeypatch.setattr(ci_split, "DURATIONS", weights)
    monkeypatch.setattr(ci_split, "collect", lambda args=None, extra=None: [f"{f}::test_x" for f in files])
    shards, load = ci_split.plan(2)
    assert sorted(f for s in shards for f in s) == sorted(files)
    assert sum(load) == sum(table.values()) + 2 * statistics.median(table.values())
    assert all(s[-1] == "tests/test_zz_last.py" for s in shards if "tests/test_zz_last.py" in s)
