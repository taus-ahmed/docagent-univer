"""RUN T9 stage 6: confidence levels on the stored REAL answers of probes
with machine-read pages, with and without the arithmetic check."""
import collections, contextlib, io, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))


def main():
    import replay_raw as R
    R._setup()
    sys.path.insert(0, str(ROOT / "backend" / "engine"))
    import arithmetic_check as AC
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    for name, job in (("utah_paystub_2", 127), ("saltlake_paycheck", 121),
                      ("utah_paystub_1", 128)):
        for on in (False, True):
            orig = AC.apply
            if not on:
                AC.apply = lambda r: r
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    rep = R.replay_job(job)
            finally:
                AC.apply = orig
            for _m, ed, _miss in rep["docs"]:
                c = collections.Counter((ed.get("validation") or {}).get("confidence_map", {}).values())
                fl = [f for f in (ed.get("validation") or {}).get("flagged_fields") or []
                      if "arithmetic" in str(f.get("reason"))]
                print(name, "arithmetic" if on else "before", dict(c), "derived flags:",
                      [(f["ref"], f["value"]) for f in fl])


if __name__ == "__main__":
    main()
