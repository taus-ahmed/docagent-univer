"""RUN T21 Phase 0B: the worker pool behind the parallel DEV build and checker.

Every task yields exactly one result; a task that raises, a worker that dies
and a worker that runs over its time are each reported for that task alone,
and the other tasks still finish (the pool restarts the worker)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import t21_pool  # noqa: E402

WORKER = ROOT / "tests" / "fixtures" / "t21_pool_worker.py"


def _run(tasks, **kw):
    return {t["n"]: r for t, r in t21_pool.run_pool(tasks, WORKER, workers=2, **kw)}


def test_every_task_answers_once_in_any_order():
    got = _run([{"n": i, "do": "square"} for i in range(9)])
    assert sorted(got) == list(range(9))
    assert all(r["ok"] and r["value"] == n * n for n, r in got.items())


def test_a_raising_task_is_reported_and_the_rest_go_on():
    got = _run([{"n": 0, "do": "raise"}] + [{"n": i, "do": "square"} for i in range(1, 5)])
    assert got[0]["ok"] is False and "ValueError" in got[0]["error"]
    assert all(got[i]["ok"] for i in range(1, 5))


def test_a_dying_worker_is_reported_and_replaced():
    got = _run([{"n": 0, "do": "die"}] + [{"n": i, "do": "square"} for i in range(1, 7)])
    assert got[0]["ok"] is False and got[0].get("worker_lost")
    assert all(got[i]["ok"] and got[i]["value"] == i * i for i in range(1, 7))


def test_a_task_over_its_time_is_killed_and_reported():
    got = _run([{"n": 0, "do": "hang"}, {"n": 1, "do": "square"}, {"n": 2, "do": "square"}], timeout=5)
    assert got[0]["ok"] is False and "time limit" in got[0]["error"]
    assert got[1]["ok"] and got[2]["ok"]


def test_engine_prints_never_reach_the_protocol():
    got = _run([{"n": 3, "do": "noisy"}])
    assert got[3]["ok"] and got[3]["value"] == 9


def test_default_workers_leaves_two_cores():
    import os
    assert t21_pool.default_workers() == max(1, (os.cpu_count() or 1) - 2)


def test_memory_cap_is_applied_on_windows():
    if sys.platform != "win32":
        return
    got = _run([{"n": 0, "do": "eat"}, {"n": 1, "do": "square"}], mem_mb=400)
    assert got[0]["ok"] is False                  # MemoryError or the process ended
    assert got[1]["ok"]
