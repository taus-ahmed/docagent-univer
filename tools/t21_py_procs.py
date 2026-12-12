"""List running python processes (pid, parent, start time) so a run can check
that no orphan build worker from an earlier run is still writing.

Windows only, standard library (ctypes Toolhelp snapshot); no psutil needed.
Usage: python tools/t21_py_procs.py
"""
import ctypes
import ctypes.wintypes as wt
import datetime
import os
import sys

TH32CS_SNAPPROCESS = 0x2
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD),
                ("th32ProcessID", wt.DWORD), ("th32DefaultHeapID", ctypes.c_void_p),
                ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wt.DWORD), ("szExeFile", ctypes.c_wchar * 260)]


def _start_time(k32, pid):
    h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return "?"
    try:
        c, e, kk, u = wt.FILETIME(), wt.FILETIME(), wt.FILETIME(), wt.FILETIME()
        if not k32.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e),
                                   ctypes.byref(kk), ctypes.byref(u)):
            return "?"
        ticks = (c.dwHighDateTime << 32) | c.dwLowDateTime
        secs = ticks / 1e7 - 11644473600
        return datetime.datetime.fromtimestamp(secs).strftime("%m-%d %H:%M:%S")
    finally:
        k32.CloseHandle(h)


def main() -> int:
    k32 = ctypes.windll.kernel32
    k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    e = PROCESSENTRY32W()
    e.dwSize = ctypes.sizeof(PROCESSENTRY32W)
    me = os.getpid()
    rows = []
    ok = k32.Process32FirstW(snap, ctypes.byref(e))
    while ok:
        if "python" in e.szExeFile.lower() and e.th32ProcessID != me:
            rows.append((e.th32ProcessID, e.th32ParentProcessID, e.szExeFile))
        ok = k32.Process32NextW(snap, ctypes.byref(e))
    k32.CloseHandle(snap)
    for pid, ppid, exe in rows:
        print(pid, "parent", ppid, _start_time(k32, pid), exe)
    print("python processes (not counting this one):", len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
