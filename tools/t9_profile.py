"""RUN T9 stage 7: cProfile of the whole engine (stub model, no key) on one
document; prints the top costs by cumulative and by own time.

    backend\.venv\Scripts\python.exe tools\t9_profile.py PDF [N]
"""
import contextlib, cProfile, io, pstats, sys, time
from pathlib import Path
from types import SimpleNamespace
ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))


def main():
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    from connectors.llm_router import LLMRouter, settings
    settings.PRIMARY_LLM = "stub"
    settings.LLM_FALLBACKS = ""
    import extractor
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    pdf, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 15
    orch = SimpleNamespace(llm=LLMRouter())
    pr = cProfile.Profile()
    t = time.perf_counter()
    with contextlib.redirect_stdout(io.StringIO()):
        pr.enable()
        res = extractor.run_extraction(orch, pdf, None)
        pr.disable()
    print(f"wall {time.perf_counter() - t:.2f}s; timings {res[0].extracted_data.get('timings')}")
    for key in ("cumulative", "tottime"):
        s = io.StringIO()
        pstats.Stats(pr, stream=s).sort_stats(key).print_stats(n)
        lines = [ln for ln in s.getvalue().splitlines() if ln.strip()]
        start = next(i for i, ln in enumerate(lines) if "ncalls" in ln)
        print(f"--- top {n} by {key}")
        for ln in lines[start:start + n + 1]:
            print(ln[:150])


if __name__ == "__main__":
    main()
