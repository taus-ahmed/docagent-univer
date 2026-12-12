r"""RUN T21 7B (run 96, one-off): the line each call of a named engine
function returns at, while t21_r96_gap_ret.py runs with the given args.

    python tools\t21_r96_trace_ret.py FUNC -- <t21_r96_gap_ret.py args>
"""
import runpy
import sys
from pathlib import Path

func = sys.argv[1]
rest = sys.argv[sys.argv.index("--") + 1:]
sys.argv = [str(Path(__file__).with_name("t21_r96_gap_ret.py"))] + rest


def prof(frame, ev, arg):
    if ev == "return" and frame.f_code.co_name == func:
        sys.__stderr__.write(f"RETURN {func} at line {frame.f_lineno}\n")


sys.setprofile(prof)
runpy.run_path(sys.argv[0], run_name="__main__")
