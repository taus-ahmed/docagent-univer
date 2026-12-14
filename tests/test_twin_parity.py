"""RUN T22 step 1: TWIN PARITY as a permanent check.

A digital document and a scan or photo of the same document must give the
same workbook. docs/twins.json pairs each scan member with its digital member;
tests/fixtures/twins/ holds the FROZEN READING of every member (what the
reading stage handed the layout stage: tests/harness/twin_frozen.py). Both
members are laid out LIVE from those readings - Organized and As Printed,
through `structure_result` as the route calls it - and compared cell by cell
(tools/t22_scan_parity.py: equal / reading / structure).

The test fails when a pair's STRUCTURE differences rise above the ratchet
(tests/fixtures/twins/ratchet.json, today's counts). The ratchet only goes
down: when a change lowers a count, lower the ratchet in the same commit
(`python -m tests.test_twin_parity --write`). Reading differences are
reported, not ratcheted (they are the reader's, not the layout's).

No OCR, no rendering, no source file, no model call: it runs on CI."""
from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
RATCHET = ROOT / "tests" / "fixtures" / "twins" / "ratchet.json"
TWINS = ROOT / "docs" / "twins.json"


def _boot():
    from tests.harness import bootstrap as bs
    with contextlib.redirect_stdout(io.StringIO()):
        bs.bootstrap()


def _names():
    if not TWINS.exists():
        return []
    return [Path(p["scan"]).name.replace(".pdf", "") for p in json.loads(TWINS.read_text(encoding="utf-8"))["pairs"]]


@pytest.fixture(scope="module")
def counts():
    _boot()
    import t22_scan_parity as T
    return T.frozen_counts()


def test_every_pair_has_its_frozen_readings():
    from tests.harness import twin_frozen as TF
    man = json.loads(TWINS.read_text(encoding="utf-8"))
    assert man["pairs"], "docs/twins.json lists no pair"
    for p in man["pairs"]:
        for r in ("scan", "digital"):
            assert (TF.FROZEN / f"{p[r + '_key']}.pkl.gz").exists(), f"no frozen reading for {p[r]}"


@pytest.mark.parametrize("name", _names())
def test_structure_differences_do_not_rise(counts, name):
    want = json.loads(RATCHET.read_text(encoding="utf-8"))["pairs"][name]
    have = counts[name]
    worse = {k: (have[k]["structure"], want[k]) for k in want if have[k]["structure"] > want[k]}
    assert not worse, (
        f"{name}: the scan's workbook differs from its digital twin's in MORE cells than before "
        f"(structure differences, have vs ratchet): {worse}. Scans and digital share ONE layout stage; "
        f"run `tools/t22_scan_parity.py frozen` for the cells.")


def test_ratchet_is_current(counts):
    """A lowered count must be written into the ratchet, so it cannot creep back."""
    want = json.loads(RATCHET.read_text(encoding="utf-8"))["pairs"]
    lower = {(n, k): (counts[n][k]["structure"], v) for n, d in want.items() for k, v in d.items()
             if n in counts and counts[n][k]["structure"] < v}
    assert not lower, f"structure differences went DOWN: lower the ratchet (--write) in this commit: {lower}"


def test_replay_misses_are_loud():
    """Synthetic: a frozen reading without the OCR of a page asked for is a
    MISS, never a silently skipped page."""
    _boot()
    from tests.harness import twin_frozen as TF
    cap = {"version": 1, "doc": {"pages": [{"page": 1, "width": 612.0, "height": 792.0, "words": [],
                                            "needs_ocr": True}]},
           "ocr": {}, "pictures": {}, "doubt": {}}
    _wb, misses = TF.build(cap, "synthetic", "regular")
    assert misses and misses[0][0] == "ocr"


if __name__ == "__main__":
    _boot()
    import t22_scan_parity as T
    got = T.frozen_counts()
    text, _ = T.frozen_table(got)
    print(text)
    if "--write" in sys.argv:
        RATCHET.write_text(json.dumps({
            "note": "RUN T22: structure differences per twin pair and download (Organized = regular, "
                    "As Printed), from the frozen readings. Only goes down (tests/test_twin_parity.py).",
            "pairs": {n: {k: r["structure"] for k, r in d.items()} for n, d in got.items()}},
            indent=1) + "\n", encoding="utf-8")
