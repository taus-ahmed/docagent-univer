"""RUN T21 Phase 0B: run one task per document in worker PROCESSES.

    from t21_pool import run_pool, default_workers, worker_loop

A tool that uses it has two halves:
  - the parent calls `run_pool(tasks, script, args, workers, mem_mb, timeout)`,
    which starts `workers` copies of `python script --pool-worker ...args`,
    hands each one task at a time (a JSON line on its stdin) and yields
    `(task, result)` as they finish;
  - the worker side calls `worker_loop(handle)`: it reads a task, calls
    `handle(task) -> dict` and writes the dict back as one JSON line.

Robust by construction:
  - every worker sits in a Windows job object with a PER-PROCESS memory cap
    (children it starts inherit the job and the cap), and the job kills them
    all if this process ends;
  - a task that raises is reported (`ok: False` and the error) and the worker
    goes on;
  - a worker that dies (memory cap, crash) or runs over `timeout` seconds is
    killed and restarted; its task is reported failed with the reason and the
    other tasks go on. Nothing is retried silently, nothing is dropped: every
    task yields exactly one result.

Workers default to logical cores minus 2 (never fewer than 1). Each worker
runs with OCR_WORKERS=1 so the engine's own OCR pool does not multiply the
processes; the serial/parallel identity check proves the output is the same.
"""
from __future__ import annotations

import ctypes
import json
import os
import queue
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "backend" / ".venv" / "Scripts" / "python.exe"
FLAG = "--pool-worker"
_MARK = "@@T21POOL@@ "


def default_workers() -> int:
    return max(1, (os.cpu_count() or 1) - 2)


def total_ram_mb() -> int:
    if os.name != "nt":
        try:
            return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") // 2 ** 20
        except (ValueError, OSError, AttributeError):
            return 8192

    class MS(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    m = MS()
    m.dwLength = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return int(m.ullTotalPhys // 2 ** 20)


def default_mem_mb(workers: int) -> int:
    """Per worker: 80% of the machine's memory shared out, at most 4 GB, at least 1.5 GB."""
    return max(1536, min(4096, int(total_ram_mb() * 0.8 / max(1, workers))))


# ---------------------------------------------------------------- job object
class _Job:
    """A Windows job object: per-process committed-memory cap, kill on close."""

    def __init__(self, mem_mb: int):
        self.h = None
        if os.name != "nt":
            return
        from ctypes import wintypes as W

        class BASIC(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                        ("LimitFlags", W.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", W.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", W.DWORD), ("SchedulingClass", W.DWORD)]

        class IOC(ctypes.Structure):
            _fields_ = [(n, ctypes.c_ulonglong) for n in ("r", "w", "o", "rb", "wb", "ob")]

        class EXT(ctypes.Structure):
            _fields_ = [("Basic", BASIC), ("Io", IOC), ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]
        k = ctypes.windll.kernel32
        k.CreateJobObjectW.restype = W.HANDLE
        k.AssignProcessToJobObject.argtypes = [W.HANDLE, W.HANDLE]
        k.SetInformationJobObject.argtypes = [W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD]
        h = k.CreateJobObjectW(None, None)
        if not h:
            return
        e = EXT()
        e.Basic.LimitFlags = 0x100 | 0x2000          # PROCESS_MEMORY | KILL_ON_JOB_CLOSE
        e.ProcessMemoryLimit = mem_mb * 2 ** 20
        if k.SetInformationJobObject(h, 9, ctypes.byref(e), ctypes.sizeof(e)):
            self.h = h
        self._k = k

    def add(self, proc: subprocess.Popen) -> bool:
        if not self.h:
            return False
        return bool(self._k.AssignProcessToJobObject(self.h, int(proc._handle)))


# ---------------------------------------------------------------- parent side
class _Worker:
    def __init__(self, n, cmd, env, job, log_dir):
        self.n, self.cmd, self.env, self.job, self.log_dir = n, cmd, env, job, log_dir
        self.p = None
        self.capped = False
        self.start()

    def start(self):
        err = subprocess.DEVNULL
        if self.log_dir:
            err = open(Path(self.log_dir) / f"worker_{self.n}.log", "ab")
        self.p = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err,
                                  env=self.env, cwd=str(ROOT))
        self.capped = self.job.add(self.p)

    def ask(self, task, timeout):
        """One task -> its result dict; the worker is restarted if it died or ran over."""
        t0 = time.time()
        try:
            self.p.stdin.write((json.dumps(task) + "\n").encode("utf-8"))
            self.p.stdin.flush()
        except OSError as e:
            return self._lost(f"worker gone before the task ({e})", t0)
        box = {}

        def read():
            while True:
                line = self.p.stdout.readline()
                if not line:
                    return
                s = line.decode("utf-8", "replace")
                if s.startswith(_MARK):
                    box["r"] = json.loads(s[len(_MARK):])
                    return
        th = threading.Thread(target=read, daemon=True)
        th.start()
        th.join(timeout)
        if "r" in box:
            return box["r"]
        if th.is_alive():
            self.p.kill()
            th.join(10)
            return self._lost(f"over the time limit of {timeout:.0f} s", t0)
        code = self.p.wait()
        return self._lost(f"worker ended (exit code {code}; memory cap or crash)", t0)

    def _lost(self, why, t0):
        try:
            self.p.kill()
        except OSError:
            pass
        self.start()
        return {"ok": False, "error": why, "secs": round(time.time() - t0, 1), "worker_lost": True}

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(30)
        except (OSError, subprocess.TimeoutExpired):
            self.p.kill()


def run_pool(tasks, script, args=(), workers=0, mem_mb=0, timeout=3600, log_dir=""):
    """Yield (task, result) for every task, in finishing order."""
    workers = workers or default_workers()
    workers = max(1, min(workers, len(tasks) or 1))
    mem_mb = mem_mb or default_mem_mb(workers)
    env = dict(os.environ, OCR_WORKERS="1", PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    cmd = [str(PY if PY.exists() else sys.executable), str(script), FLAG, *args]
    job = _Job(mem_mb)
    todo = queue.Queue()
    for t in tasks:
        todo.put(t)
    done = queue.Queue()

    def run(n):
        w = _Worker(n, cmd, env, job, log_dir)
        if n == 0 and not w.capped:
            print(f"pool: memory cap NOT applied (no job object); workers {workers}", file=sys.stderr)
        try:
            while True:
                try:
                    t = todo.get_nowait()
                except queue.Empty:
                    return
                done.put((t, w.ask(t, timeout)))
        finally:
            w.close()
    ths = [threading.Thread(target=run, args=(n,), daemon=True) for n in range(workers)]
    for th in ths:
        th.start()
    for _ in range(len(tasks)):
        yield done.get()
    for th in ths:
        th.join(60)


# ---------------------------------------------------------------- worker side
def worker_loop(handle):
    """Read a JSON task per line on stdin, answer one marked JSON line on stdout.
    Anything else the engine prints goes to stderr, never into the protocol."""
    proto = sys.stdout
    sys.stdout = sys.stderr
    for line in sys.stdin:
        if not line.strip():
            continue
        t0 = time.time()
        try:
            r = handle(json.loads(line))
            r.setdefault("ok", True)
        except BaseException as e:                   # one task, never the worker
            if isinstance(e, KeyboardInterrupt):
                raise
            r = {"ok": False, "error": f"{type(e).__name__}: {str(e)[:300]}",
                 "trace": traceback.format_exc()[-1500:]}
        r["secs"] = round(time.time() - t0, 1)
        proto.write(_MARK + json.dumps(r, ensure_ascii=False) + "\n")
        proto.flush()
