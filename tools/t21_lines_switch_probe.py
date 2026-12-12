r"""RUN T21 7B (run 89): which pages a PERCEPTION line switch changes - the
lines `perception.lines_of` builds with the switch off and on, per document,
from the checker's cached words (no OCR, no build). Generalises
t21_sloped_probe to any boolean switch of perception.

    backend\.venv\Scripts\python.exe tools\t21_lines_switch_probe.py docs\t21_check\cache26 BESIDE_LINE_GAP [--files GLOB] [--out F]
"""
import argparse
import contextlib
import io
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("cache")
ap.add_argument("switch")
ap.add_argument("--max", type=int, default=6)
ap.add_argument("--out", default="")
ap.add_argument("--files", default="", help="a glob of source files instead of the DEV list")
ap.add_argument("--old", action="store_true", help="also print the OFF lines that changed (prefixed OFF)")
a = ap.parse_args()
os.environ["T21_PERC_CACHE"] = str(Path(a.cache).resolve())
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
import fidelity_check as F  # noqa: E402
import t20_dev_build as B  # noqa: E402
from tests.harness import bootstrap as bs  # noqa: E402

with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
import perception as P  # noqa: E402

if not isinstance(getattr(P, a.switch, None), bool):
    sys.exit(f"perception.{a.switch} is not a boolean switch")
keep = getattr(P, a.switch)
split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
hits = {}
srcs = sorted(ROOT.glob(a.files)) if a.files else [B.resolve(rel) for rel in dev]
print(len(srcs), "files")
for src in srcs:
    key = src.stem if a.files else B.key_of(src)
    try:
        pages = F.pages_of(src)
    except Exception as e:  # noqa: BLE001
        print("skip", key, e)
        continue
    for p in pages:
        ws = [dict(w) for w in (p.get("words") or []) if "baseline" in w]
        if not ws:
            continue
        setattr(P, a.switch, False)
        old_lines = P.lines_of([dict(w) for w in ws])
        old = {tuple(sorted(w["id"] for w in ln)) for ln in old_lines}
        setattr(P, a.switch, True)
        new = P.lines_of([dict(w) for w in ws])
        for ln in new:
            ids = tuple(sorted(w["id"] for w in ln))
            if ids not in old:
                hits.setdefault(key, []).append(f"p{p['page']}: " + " ".join(
                    f"{w['text']}@x{w['x0']:.0f} b{w['baseline']:.1f} s{w.get('size') or 0:.1f}"
                    for w in sorted(ln, key=lambda w: w["x0"]))[:600])
        if a.old:
            newset = {tuple(sorted(w["id"] for w in ln)) for ln in new}
            for ln in old_lines:
                if tuple(sorted(w["id"] for w in ln)) not in newset:
                    hits.setdefault(key, []).append(f"OFF p{p['page']}: " + " ".join(
                        f"{w['text']}@x{w['x0']:.0f} b{w['baseline']:.1f}"
                        for w in sorted(ln, key=lambda w: w["x0"]))[:600])
setattr(P, a.switch, keep)
print(len(hits), "documents,", sum(map(len, hits.values())), "lines changed")
for k, v in sorted(hits.items()):
    print(k, len(v))
    for t in v[: a.max]:
        print("    ", t)
if a.out:
    Path(a.out).write_text(json.dumps(hits, indent=1, ensure_ascii=False), encoding="utf-8")
