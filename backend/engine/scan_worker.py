"""RUN T18: the pages of a scan are read in a process of their own.

Drawing a page, the OCR models and the second reading are what the server's
memory goes on. They run in a worker process, one page at a time, so a page
that needs too much ends that process and not the server: the page is read
again in a new one, and if that one ends too the file fails with a plain
reason (`ScanLost`). What is read is the same: the worker calls the same
functions with the same arguments.

    with scan_worker.hold(path, pages):       # one file's turn (a worker is
        scan_worker.call("ocr_words", ...)    # taken at the first call)

Turns go to the oldest job first, so ten scans uploaded together finish one
after another. A worker is started only where RapidOCR reads the pages
(Tesseract is a process of its own already) and SCAN_PROCESS is on.

The other half of this file is the worker: `python scan_worker.py`, one
pickled request on stdin, one pickled answer on stdout, until stdin closes."""
from __future__ import annotations

import os
import pickle
import subprocess
import sys
import threading
import time
from collections import deque
from contextlib import contextmanager

import job_progress

#: what a worker may be asked: name -> (module, function)
TARGETS = {"ocr_read": ("core.preprocessor", "_ocr_read"),
           "ocr_words": ("perception", "ocr_words"),
           "second_look": ("two_readers", "_second_look"),
           "third_reading": ("two_readers", "third_reading"),
           "image_words": ("two_readers", "_image_words"),
           "warm": ("ocr_rapid", "warm")}
#: MB for the server itself, and for each worker, when their number is worked out
SERVER_MB, WORKER_MB = 700, 1100
#: seconds after which a worker that does not answer is stopped
STUCK_S = 900
IN_WORKER = "DOCAGENT_SCAN_WORKER"
LOST = ("This scan needs more memory than the server has: reading it was tried twice and stopped "
        "both times. Split the file into smaller ones, or scan it again at 200-300 dpi, and upload it again.")


class ScanLost(BaseException):
    """A job's scan could not be read: the worker died twice on one page. A
    BaseException, like Cancelled: the engine's `except Exception` blocks turn
    a failed page into a flagged one, and this must fail the file by name."""


class ScanLostOutsideJob(RuntimeError):
    """The same for a download or the review screen (the page is not read)."""


def _setting(name, default):
    v = os.environ.get(name)
    if v is None or not v.strip():
        try:
            from app.config import settings
            return getattr(settings, name, default)
        except Exception:
            return default
    return v.strip()


def apart() -> bool:
    """This process leaves the reading of pages to another."""
    return not os.environ.get(IN_WORKER) and str(_setting("SCAN_PROCESS", True)).lower() not in (
        "0", "false", "off", "no")


def on() -> bool:
    if not apart():
        return False
    import ocr_rapid
    return ocr_rapid.active()


def memory_total_mb():
    """The memory this container may use (the machine's when there is no
    limit); None when it cannot be told."""
    found = []
    for f in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            with open(f, encoding="ascii") as fh:
                v = fh.read().strip()
            if v.isdigit() and int(v) < 1 << 50:
                found.append(int(v) / 2 ** 20)
        except OSError:
            pass
    try:
        with open("/proc/meminfo", encoding="ascii") as fh:
            found.append(int(fh.readline().split()[1]) / 1024)
    except (OSError, ValueError, IndexError):
        pass
    return min(found) if found else None


def workers() -> int:
    """OCR_WORKERS when it is set; else what the memory holds, at most one for
    every two CPUs. One when the memory cannot be told."""
    raw = (os.environ.get("OCR_WORKERS") or "").strip()
    if raw.isdigit() and int(raw) > 0:
        return int(raw)
    total = memory_total_mb()
    if not total:
        return 1
    import ocr_rapid
    return max(1, min(int((total - SERVER_MB) // WORKER_MB), (ocr_rapid.threads() + 1) // 2))


def ceiling_mb() -> int:
    """SCAN_MEMORY_LIMIT_MB; 0 = this worker's share of the memory, at least
    900 and at most 3072."""
    try:
        v = int(_setting("SCAN_MEMORY_LIMIT_MB", 0) or 0)
    except ValueError:
        v = 0
    if v > 0:
        return v
    total = memory_total_mb()
    return 3072 if not total else int(max(900, min(3072, (total - SERVER_MB / 2) / workers())))


class _Died(Exception):
    pass


class _Worker:
    def __init__(self):
        self.p, self.path = None, None

    def _start(self):
        here = os.path.dirname(os.path.abspath(__file__))
        env = dict(os.environ, **{IN_WORKER: "1", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
                                  "SCAN_WORKER_CEILING_MB": str(ceiling_mb())})
        # its log lines go where the server's go (a pytest capture has no file)
        try:
            err = sys.__stderr__.fileno()
        except Exception:
            err = None
        self.p = subprocess.Popen([sys.executable, os.path.join(here, "scan_worker.py")],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err,
                                  cwd=os.path.dirname(here), env=env)

    def stop(self):
        p, self.p = self.p, None
        if p is not None:
            try:
                import external_tools
                external_tools.kill_tree(p.pid)
                p.kill()
                p.wait(10)
            except Exception:
                pass
            for f in (p.stdin, p.stdout):
                try:
                    f.close()
                except Exception:
                    pass

    def ask(self, name, args, kwargs):
        if self.p is None or self.p.poll() is not None:
            self.stop()
            self._start()
        p = self.p
        late = threading.Timer(STUCK_S, p.kill)
        late.daemon = True
        late.start()
        try:
            pickle.dump((name, args, kwargs), p.stdin, pickle.HIGHEST_PROTOCOL)
            p.stdin.flush()
            kind, got, engine = pickle.load(p.stdout)
        except (OSError, EOFError, pickle.UnpicklingError) as e:
            try:
                code = p.wait(10)
            except Exception:
                code = "none"
            self.stop()
            raise _Died(f"{type(e).__name__}, exit {code}") from None
        except BaseException:             # the pipe may hold half an answer
            self.stop()
            raise
        finally:
            late.cancel()
        if engine is False:               # RapidOCR does not start there: nor here
            import ocr_rapid
            ocr_rapid._AVAILABLE[:] = [False]
        if kind == "err":
            raise got
        return got


# ── turns ────────────────────────────────────────────────────────────────────

_COND = threading.Condition()
_ALL: list = []                           # workers made so far
_FREE: list = []
_QUEUE: list = []                         # [(rank, number)] waiting
_JOBS: dict = {}                          # job id -> pages left {"read", "check"}
_SECS = {"read": deque(maxlen=40), "check": deque(maxlen=40)}
_T = threading.local()
_N = [0]


def _take(path, j):
    """A worker, when it is this job's turn."""
    from cancellation import checkpoint
    with _COND:
        _N[0] += 1
        # the oldest job first; somebody waiting for a download before any job
        me = (j if isinstance(j, int) else 0, _N[0])
        _QUEUE.append(me)
        try:
            while True:
                room = _FREE or len(_ALL) < workers()
                if room and me == min(_QUEUE):
                    w = next((w for w in _FREE if w.path == path), _FREE[0] if _FREE else None)
                    if w is None:
                        w = _Worker()
                        _ALL.append(w)
                    else:
                        _FREE.remove(w)
                    w.path = path
                    return w
                job_progress.say(job_progress.WAITING, lambda: _waiting_text(j))
                _COND.wait(1.0)
                checkpoint()
        finally:
            _QUEUE.remove(me)
            _COND.notify_all()


def _give(w):
    with _COND:
        _FREE.append(w)
        _COND.notify_all()


class _Hold:
    def __init__(self, path, pages):
        self.path, self.pages, self.worker, self.job = str(path), pages, None, job_progress.job_id()

    def ask(self, name, args, kwargs, page):
        if self.worker is None:
            self.worker = _take(self.path, self.job)
        if page is not None:
            j, pages = self.job, self.pages
            verb = "Reading" if name == "ocr_read" else "Checking"

            def text():
                where = (f"page {pages.index(page) + 1} of {len(pages)}" if pages and page in pages
                         else f"page {page}")
                return f"{verb} {where}" + _left([j])
            job_progress.say(job_progress.READING, text)
        t0 = time.monotonic()
        for last in (False, True):
            try:
                got = self.worker.ask(name, args, kwargs)
                break
            except _Died as e:
                print(f"[SCAN] the reading process ended ({e})"
                      + (": the file fails" if last else ": the page is read again in a new one"), flush=True)
                if last:
                    if self.job is not None:
                        raise ScanLost(LOST) from None
                    raise ScanLostOutsideJob(LOST) from None
        self._count(name, time.monotonic() - t0)
        return got

    def _count(self, name, secs):
        with _COND:
            left = _JOBS.get(self.job)
            if name == "ocr_read":
                _SECS["read"].append(secs)
                if left:
                    left["read"] = max(0, left["read"] - 1)
            elif left is not None:
                left["spent"] += secs
                if name == "second_look":
                    # what came before the first page's second look was for all of them
                    _SECS["check"].append(left["spent"] / (1 if left.get("seen") else max(1, left["check"])))
                    left["seen"] = True
                    left["spent"] = 0.0
                    left["check"] = max(0, left["check"] - 1)

    def release(self):
        w, self.worker = self.worker, None
        if w is not None:
            _give(w)
        job_progress.hush()


@contextmanager
def hold(path, pages=None):
    """One file's turn: a worker is taken at the first call inside and kept to
    the end. `pages` are the file pages that will be read (for "page x of y");
    without it the calls inside are a later look at pages read before."""
    if getattr(_T, "hold", None) is not None or not on():
        yield
        return
    h = _T.hold = _Hold(path, list(pages) if pages else None)
    if h.job is not None:
        with _COND:
            if pages:
                left = _JOBS.setdefault(h.job, {"read": 0, "check": 0, "spent": 0.0, "pages": {}})
                left["read"] += len(h.pages)
                left["check"] += len(h.pages)
                left["pages"][h.path] = h.pages
            elif h.job in _JOBS:
                h.pages = _JOBS[h.job]["pages"].get(h.path)
    try:
        yield
    finally:
        _T.hold = None
        h.release()


def call(name, *args, path="", page=None, **kwargs):
    """`TARGETS[name](*args, **kwargs)`, in a worker. RUN T21 P4: the file is
    named to it by its absolute path - the worker runs in the engine's folder,
    so a path relative to the caller's folder named nothing there."""
    if path:
        args = tuple(os.path.abspath(a) if isinstance(a, str) and a == str(path) else a for a in args)
    h = getattr(_T, "hold", None)
    if h is not None:
        return h.ask(name, args, kwargs, page)
    with hold(path):
        return _T.hold.ask(name, args, kwargs, page)


def job_done(j) -> None:
    with _COND:
        _JOBS.pop(j, None)
    job_progress.clear(j)


def _seconds(jobs):
    """Seconds of work left for these jobs (None before anything was timed)."""
    if len(_SECS["read"]) < 2:
        return None
    read = sum(_SECS["read"]) / len(_SECS["read"])
    check = sum(_SECS["check"]) / len(_SECS["check"]) if _SECS["check"] else read
    return sum(n["read"] * read + n["check"] * check for j, n in list(_JOBS.items()) if j in jobs) / workers()


def _left(jobs) -> str:
    s = _seconds(jobs)
    if not s:
        return ""
    return ", less than a minute left" if s < 55 else f", about {round(s / 60) or 1} minute{'s' if round(s / 60) > 1 else ''} left"


def _waiting_text(j) -> str:
    ahead = [k for k in list(_JOBS) if isinstance(k, int) and isinstance(j, int) and k < j]
    who = f"{len(ahead)} ahead of you" if ahead else "next in line"
    return f"Waiting ({who})" + _left(ahead + [j])


def warm() -> None:
    """At boot, on a thread: the first worker started, its models loaded."""
    call("warm")


# ── the worker ───────────────────────────────────────────────────────────────

def _watch_memory(limit):
    from core.preprocessor import memory_mb
    while True:
        time.sleep(0.25)
        used = memory_mb()
        if used and used > limit:
            print(f"[SCAN] {used:.0f} MB used, over {limit} MB: this process ends", file=sys.stderr, flush=True)
            os._exit(137)


def _main():
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (os.path.dirname(here), here):
        if d not in sys.path:
            sys.path.insert(0, d)
    answers = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)                         # a print is a log line, not an answer
    asked = sys.stdin.buffer
    try:                                  # out of memory: this process goes, not the server
        with open("/proc/self/oom_score_adj", "w", encoding="ascii") as f:
            f.write("1000")
    except OSError:
        pass
    import importlib
    limit = int(os.environ.get("SCAN_WORKER_CEILING_MB") or 0)
    if limit:
        threading.Thread(target=_watch_memory, args=(limit,), daemon=True).start()
    import ocr_rapid
    while True:
        try:
            name, args, kwargs = pickle.load(asked)
        except EOFError:
            return
        try:
            mod, fn = TARGETS[name]
            kind, got = "ok", getattr(importlib.import_module(mod), fn)(*args, **kwargs)
            if isinstance(got, dict) and str(got.get("error") or "").startswith("MemoryError"):
                raise MemoryError
        except MemoryError:
            os._exit(137)
        except Exception as e:
            kind, got = "err", e
        engine = ocr_rapid._AVAILABLE[0] if ocr_rapid._AVAILABLE else None
        try:
            data = pickle.dumps((kind, got, engine), pickle.HIGHEST_PROTOCOL)
            pickle.loads(data) if kind == "err" else None
        except Exception:
            data = pickle.dumps(("err", RuntimeError(f"{type(got).__name__}: {got}"), engine))
        answers.write(data)
        answers.flush()
        del got, data, args, kwargs


if __name__ == "__main__":
    _main()
