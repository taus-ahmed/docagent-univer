"""Generate the RUN T18 blind set v3: 24 digital documents (3 for each of S1-S7
and other) and 12 scans. SEALED: nobody opens the documents, the truth or a score
before the final measurement. Run once; it refuses to run a second time.

    local_docs\\t16\\venv-tools\\Scripts\\python.exe tools\\blindset\\v3\\generate.py [--try FOLDER]

The seed is drawn from the system and kept in the set's manifest folder; --try
makes a throw-away set with another seed (for testing this script)."""
from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "v2"), str(HERE.parent)]
import pdfplumber  # noqa: E402
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("v2gen", HERE.parent / "v2" / "generate.py")
V2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V2)
import shapes_v3 as S3  # noqa: E402
import templates as TP  # noqa: E402
from draw import Doc  # noqa: E402
from html_doc import H  # noqa: E402

ROOT = HERE.parents[2]
DF = ["%m/%d/%Y", "%d %B %Y", "%d-%b-%Y"]
KINDS = {"S1": ["kv_table", "two_label", "syn"], "S2": ["kv_table", "stacked", "syn"], "S3": ["matrix", "header_only", "kv_table"], "S4": ["syn", "stacked", "kv_table"],
         "S5": ["stacked", "syn", "spacer"], "S6": ["header_only", "kv_table", "kv_table"], "S7": ["kv_table"] * 3, "other": ["kv_table", "sheets", "header_only"]}
#: (name, dpi, rotation, jpeg quality, effects of v2's scan())
DEG = [("office", 200, 0.4, 70, "noise"), ("phone", 160, 2.4, 55, "persp shadow noise"), ("copy", 135, -0.7, 50, "twice"), ("folded", 150, 1.1, 60, "fold shadow"),
       ("bad text", 150, 0.3, 60, "wrong"), ("penned", 150, -1.8, 55, "ink circle noise")]
SCANS = [("S4", 1), ("S2", 1), ("S5", 0), ("S1", 1), ("S4", 0), ("S3", 1), ("S2", 2), ("S5", 2), ("S1", 2), ("S7", 2), ("S4", 2), ("other", 1)]


def make(out, doc_id, shape, v, seed):
    p = out / f"{doc_id}.pdf"
    if v < 2:
        h = H(p, doc_id, shape, seed, cur=["USD", "GBP"][v], style=["us", "minus"][v], datefmt=DF[v], font=["Calibri", "Verdana"][v])
        S3.HTML[shape](h, v)
        t = h.done()
        with pdfplumber.open(p) as pdf:
            t["figures"] = [{"page": n, "box": [w["x0"], w["top"], w["x1"], w["bottom"]]} for n, pg in enumerate(pdf.pages, 1)
                            for w in pg.extract_words() if any(c.isdigit() for c in w["text"]) and "." in w["text"]]
    else:
        d = Doc(p, doc_id, shape, seed, size="A4", font="helv", cur="USD", neg="paren", datefmt=DF[v], sym=False)
        S3.RL[shape](d, v)
        t = d.done()
        t["renderer"] = "reportlab"
        t["figures"] = [{"page": s["page"], "box": s["box"]} for s in t["strings"] if any(c.isdigit() for c in s["text"]) and "." in s["text"]]
    t["template"] = TP.build(t, KINDS[shape][v])
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--try", dest="trial", default="")
    a = ap.parse_args()
    out = Path(a.trial) if a.trial else ROOT / "local_docs" / "blindset_v3"
    if (out / "manifest.json").exists():
        sys.exit("the set exists: it is made once")
    out.mkdir(parents=True, exist_ok=True)
    seed, man = secrets.randbelow(10 ** 9), []

    def save(t, shape, v, variant):
        t.update(split="sealed", variant=variant, shape=shape)
        (out / f"{t['id']}.json").write_text(json.dumps(t, indent=1, ensure_ascii=False), encoding="utf-8")
        man.append({"id": t["id"], "shape": shape, "v": v, "split": "sealed", "variant": variant, "pages": t["pages"], "template": t["template"]["kind"], "renderer": t["renderer"]})
    for si, shape in enumerate(S3.HTML):
        for v in range(3):
            save(make(out, f"W{shape}-{v}", shape, v, seed + si * 100 + v), shape, v, "native")
    for k, (shape, v) in enumerate(SCANS):
        t = make(out, f"WX{k}", shape, v, seed + 5000 + k)
        src = out / f"WX{k}.native.pdf"
        (out / f"WX{k}.pdf").replace(src)
        deg = DEG[k % 6] if k < 6 else DEG[(k * 5 + 1) % 6]
        V2.scan(src, out / f"WX{k}.pdf", deg, seed % 10000 + k, t)
        t["content_shape"] = shape
        save(t, "S8", v, f"scan {deg[0]}")
    (out / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    (out / "seed.txt").write_text(str(seed))
    H256 = lambda f: hashlib.sha256((out / f).read_bytes()).hexdigest()
    hashes = {x: H256(x) for m in man for x in (f"{m['id']}.pdf", f"{m['id']}.json")}
    (out / "hashes.json").write_text(json.dumps(hashes, indent=0), encoding="utf-8", newline="\n")
    print(len(man), "documents,", sum(m["pages"] for m in man), "pages,", sum("scan" in m["variant"] for m in man), "scans")


if __name__ == "__main__":
    main()
