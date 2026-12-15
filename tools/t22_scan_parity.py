r"""SCAN PARITY AUDIT v2: every scan/photo of the DEV set that has a digital twin,
all four downloads of both members, digital vs scan, cell by cell.

    backend\.venv\Scripts\python.exe tools\t22_scan_parity.py pairs
    backend\.venv\Scripts\python.exe tools\t22_scan_parity.py build-geo   [--workers N]
    backend\.venv\Scripts\python.exe tools\t22_scan_parity.py build-llm   (replay only: never a model call)
    backend\.venv\Scripts\python.exe tools\t22_scan_parity.py similar
    backend\.venv\Scripts\python.exe tools\t22_scan_parity.py compare     [--md FILE]

Everything is written under local_docs/t22_parity (git-ignored). Read-only on
the engine: the downloads are built by the same entry points the routes call
(`structure_result` for Organized / As Printed, `run_extraction` + the
blindset writers for the template download and Download Excel).

Twins are found by NAME (scan_X / photo_X / X.scan.pdf -> X) and, for every
other picture-only DEV document, by TEXT similarity of its OCR words against
every digital DEV document's text layer. When the scan covers fewer pages than
its twin, the twin's first pages are cut into a PDF of their own (pdfium copies
the pages; the text layer is untouched), so both members show the same pages.
Document names are diagnosis only.

Cell matching (per download, over the document sheets, not Layout check /
Legend): cells at the SAME sheet/row/column with the same text, type and
number format are EQUAL; at the same position with similar text (or both a
figure) and the same type/format, a READING difference; everything else is a
STRUCTURE difference: same text elsewhere (moved), one digital cell found as
several scan cells of one row (split) or the reverse (joined), same position
but a different type or number format, a scan cell with no digital
counterpart (extra), a digital cell with none in the scan (missing)."""
from __future__ import annotations

import argparse
import contextlib
import difflib
import io
import json
import os
import re
import subprocess
import sys
import time
import traceback
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "blindset"))
OUT = ROOT / "local_docs" / "t22_parity"
SPLIT = ROOT / "docs" / "t20_check" / "split.json"
KINDS = ("regular", "as_printed", "template", "notemplate")
NAMES = {"regular": "Organized", "as_printed": "As Printed", "template": "Template download",
         "notemplate": "Download Excel"}
META = {"layout check", "legend", "charts", "anomalies", "categories", "template check", "not organized",
        "provenance", "review"}


def dev():
    return json.loads(SPLIT.read_text(encoding="utf-8"))["dev"]


def res(rel):
    p = Path(rel)
    return p if p.is_absolute() else ROOT / p


def key_of(p):
    from t20_dev_build import key_of as k
    return k(Path(p))


def n_pages(p):
    p = Path(p)
    if p.suffix.lower() != ".pdf":
        return 1
    import pypdfium2 as P
    return len(P.PdfDocument(str(p)))


def text_chars(p):
    """Characters of the text layer per page ([] for an image file)."""
    p = Path(p)
    if p.suffix.lower() != ".pdf":
        return []
    import pypdfium2 as P
    d = P.PdfDocument(str(p))
    return [len(d[i].get_textpage().get_text_range().strip()) for i in range(len(d))]


def is_picture(rel):
    n = Path(rel).name
    if re.match(r"(scan|photo)_", n) or n.endswith(".scan.pdf"):
        return True
    ch = text_chars(res(rel))
    return not ch or sum(1 for c in ch if c < 20) > len(ch) / 2


def cut(src, pages, name):
    """The first `pages` pages of `src` as their own PDF (text layer kept)."""
    import pypdfium2 as P
    dst = OUT / "cut" / name
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        s, d = P.PdfDocument(str(src)), P.PdfDocument.new()
        d.import_pages(s, list(range(pages)))
        d.save(str(dst))
    return dst


def cmd_pairs(a):
    docs = dev()
    by = {Path(r).name: r for r in docs}
    pairs, pictures = [], []
    for r in docs:
        if not is_picture(r):
            continue
        n = Path(r).name
        t = n.replace(".scan.pdf", ".pdf") if n.endswith(".scan.pdf") else re.sub(r"^(scan|photo)_", "", n)
        tw = by.get(t) if t != n else None
        if tw is None:
            pictures.append(r)
            continue
        sp, dp = n_pages(res(r)), n_pages(res(tw))
        dig = tw if sp >= dp else str(cut(res(tw), sp, f"{Path(tw).stem}.first{sp}.pdf").relative_to(ROOT)).replace("\\", "/")
        pairs.append({"scan": r, "digital": dig, "digital_full": tw, "scan_pages": sp, "digital_pages": dp,
                      "kind": "photo" if "photo_" in n else "scan", "found_by": "name"})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "pairs.json").write_text(json.dumps({"pairs": pairs, "unpaired_pictures": pictures}, indent=1), encoding="utf-8")
    print(f"{len(pairs)} pairs by name; picture-only DEV documents without a name twin: {len(pictures)}")
    for p in pairs:
        print(f"  {p['kind']:5} {p['scan']}  <->  {p['digital']}  ({p['scan_pages']}/{p['digital_pages']} pages)")
    for r in pictures:
        print("  unpaired:", r)


def load_pairs():
    return json.loads((OUT / "pairs.json").read_text(encoding="utf-8"))


def members(pp):
    seen = []
    for p in pp["pairs"]:
        for r in (p["scan"], p["digital"]):
            if r not in seen:
                seen.append(r)
    return seen


def cmd_build_geo(a):
    pp = load_pairs()
    lst = OUT / "geo_list.json"
    todo = members(pp) + pp["unpaired_pictures"]
    lst.write_text(json.dumps(todo, indent=1), encoding="utf-8")
    cmd = [sys.executable, str(ROOT / "tools" / "t20_dev_build.py"), "--list", str(lst), "--out", str(OUT / "geo"),
           "--log", str(OUT / "geo_build.log")]
    if a.workers:
        cmd += ["--workers", str(a.workers)]
    sys.exit(subprocess.run(cmd).returncode)


def cmd_build_llm(a):
    """Template download and Download Excel, replay only. The template of BOTH
    members is the digital member's inferred grid, so the two use one template."""
    os.environ["GEMINI_API_KEY"] = "replay-only-invalid-key"   # the router needs one; a live call cannot succeed
    from t17_live import live
    import run as B
    pp = load_pairs()
    out = OUT / "llm"
    out.mkdir(parents=True, exist_ok=True)
    log = open(OUT / "llm_build.log", "a", encoding="utf-8")
    with live("t22 parity", mode="replay", limit=0.0) as led:
        import extractor
        from connectors.llm_router import LLMRouter
        from tests.harness.llm_cache import CacheMiss
        orch = SimpleNamespace(llm=LLMRouter())

        def run_one(rel, path, grid):
            k = key_of(res(rel))
            js = out / f"{k}.{path}.json"
            if js.exists():
                return json.loads(js.read_text(encoding="utf-8"))
            err, recs, buf = "", [], io.StringIO()
            try:
                with contextlib.redirect_stdout(buf):
                    td = B.template_data(grid) if path == "template" else None
                    if td and td.get("sheets"):
                        from template_run import run_sheets
                        rr = run_sheets(orch, str(res(rel)), td)
                    else:
                        rr = extractor.run_extraction(orch, str(res(rel)), td)
                recs = json.loads(json.dumps([dict(r.extracted_data or {}) for r in rr if r.success], default=str))
                err = "; ".join(str(r.error) for r in rr if not r.success)
            except (Exception, CacheMiss) as e:
                err = f"{type(e).__name__}: {str(e)[:200]}"
            d = {"error": err, "records": recs}
            js.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            return d

        for p in pp["pairs"]:
            t0 = time.time()
            dn = run_one(p["digital"], "notemplate", None)
            grid = (dn["records"] or [{}])[0].get("inferred_grid")
            line = [f"{Path(p['scan']).name}"]
            for rel in (p["digital"], p["scan"]):
                k = key_of(res(rel))
                n = run_one(rel, "notemplate", None)
                t = run_one(rel, "template", grid) if grid else {"error": "digital member has no inferred grid", "records": []}
                for path, d, fn in (("notemplate", n, lambda R, x: B.write_notemplate(R, x)),
                                    ("template", t, lambda R, x: B.write_template(R, grid, x))):
                    x = out / f"{k}.{path}.xlsx"
                    if d["records"] and not x.exists():
                        try:
                            with contextlib.redirect_stdout(io.StringIO()):
                                fn([B.Rec(res(rel).name, e) for e in d["records"]], x)
                        except Exception as e:
                            d["error"] = (d["error"] + f"; writer {type(e).__name__}: {e}")[:300]
                    line.append(f"{'D' if rel == p['digital'] else 'S'}.{path}: {'ok' if x.exists() else 'NO (' + d['error'][:90] + ')'}")
            s = f"{' | '.join(line)}  {time.time() - t0:.0f}s"
            print(s, flush=True)
            log.write(s + "\n")
            log.flush()
        print("live calls", led.calls, "spent", led.spent)


# --------------------------------------------------------------------------- compare

def _norm(s):
    return re.sub(r"\s+", " ", str(s)).strip().casefold()


FIG = re.compile(r"^[\s$€£(+-]*[\d.,]+[)%\s-]*$")


def cells_of(path):
    """[(sheet index, row, col, text, type, format, bold)], merges, sheets."""
    import openpyxl
    import fidelity_invariants as FI
    wb = openpyxl.load_workbook(path)
    out, merges, sheets = [], 0, 0
    for si, ws in enumerate(w for w in wb.worksheets if w.title.strip().casefold() not in META):
        sheets += 1
        merges += len(ws.merged_cells.ranges)
        for c in FI.used_cells(ws):
            v = c.value
            txt = v if isinstance(v, str) else FI.display(v, c.number_format)
            typ = "s" if isinstance(v, str) else ("d" if hasattr(v, "year") else "n")
            fmt = "" if typ == "s" else (c.number_format or "General")
            out.append((si, c.row, c.column, _norm(txt), typ, fmt, bool(c.font and c.font.b)))
    return out, merges, sheets


def borders_of(path):
    """RUN T22 step 5: bordered cells (any side drawn) on the data sheets.
    I29 counts cells; a border is not a cell, so step 5's target (ruled lines
    as on the digital twin) is counted here, per pair, digital vs scan."""
    import openpyxl
    wb = openpyxl.load_workbook(path)
    n = 0
    for ws in (w for w in wb.worksheets if w.title.strip().casefold() not in META):
        for row in ws.iter_rows():
            for c in row:
                b = c.border
                if b and any(getattr(b, side) is not None and getattr(b, side).style
                             for side in ("left", "right", "top", "bottom")):
                    n += 1
    return n


def shape(cells, merges, sheets):
    cols = Counter()
    rows = set()
    byrow = defaultdict(list)
    for si, r, c, t, typ, fmt, b in cells:
        cols[si] = max(cols[si], c)
        rows.add((si, r))
        byrow[(si, r)].append(b)
    heads = sum(1 for v in byrow.values() if all(v))
    return {"columns": max(cols.values(), default=0), "rows": len(rows), "merges": merges,
            "headings": heads, "values": len(cells), "sheets": sheets}


def sim(a, b):
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def compare_cells(D, S):
    st = Counter()
    ex = defaultdict(list)
    dpos = {(c[0], c[1], c[2]): c for c in D}
    spos = {(c[0], c[1], c[2]): c for c in S}
    dleft, sleft = dict(dpos), dict(spos)
    def at_same_place(similar):
        for k, d in list(dleft.items()):
            s = sleft.get(k)
            if s is None:
                continue
            same_t = (d[4], d[5]) == (s[4], s[5])
            if d[3] == s[3]:
                st["equal" if same_t else "struct_type_format"] += 1
                if not same_t:
                    ex["struct_type_format"].append((d[3], f"{d[4]}{d[5]}", f"{s[4]}{s[5]}"))
            elif similar and (sim(d[3], s[3]) >= .5 or (FIG.match(d[3]) and FIG.match(s[3]))):
                if same_t:
                    st["reading"] += 1
                    ex["reading"].append((d[3], s[3]))
                else:
                    st["struct_type_format"] += 1
                    ex["struct_type_format"].append((d[3], f"{d[4]}{d[5]}", f"{s[4]}{s[5]}"))
            else:
                continue
            del dleft[k], sleft[k]
    # A: same position, same text (equal, or a type/format difference)
    at_same_place(False)
    # B: same text elsewhere (moved), nearest row first - BEFORE reading, so a
    # row shift is not mistaken for a misread figure
    sidx = defaultdict(list)
    for k, s in sleft.items():
        sidx[s[3]].append(k)
    for k, d in sorted(dleft.items()):
        cand = [x for x in sidx.get(d[3], []) if x in sleft]
        if cand:
            best = min(cand, key=lambda x: (x[0] != k[0], abs(x[1] - k[1]), abs(x[2] - k[2])))
            st["struct_moved"] += 1
            st["moved_other_column"] += best[2] != k[2]
            ex["struct_moved"].append((d[3], k[1:], best[1:]))
            del dleft[k], sleft[best]
    # A2: same position, similar text: a READING difference
    at_same_place(True)

    # C: split / joined: pieces of one cell in cells on one row or the next
    # two rows of the other workbook, wherever they were moved to
    def try_parts(big, pool, name):
        for k, d in sorted(big.items()):
            parts = [x for x in pool if x[0] == k[0] and len(pool[x][3]) >= 2 and pool[x][3] in d[3] and pool[x][3] != d[3]]
            best = None
            for anc in parts:
                near = sorted((x for x in parts if 0 <= x[1] - anc[1] <= 2), key=lambda x: (x[1], x[2]))
                if not 2 <= len(near) <= 6:
                    continue
                cover = sum(len(pool[x][3]) for x in near)
                if (sim(" ".join(pool[x][3] for x in near), d[3]) >= .8 or cover >= .8 * len(d[3].replace(" ", ""))) \
                        and (best is None or abs(anc[1] - k[1]) < abs(best[0][1] - k[1])):
                    best = near
            if best:
                st[name] += 1
                ex[name].append((d[3], [pool[x][3] for x in best]))
                del big[k]
                for x in best:
                    del pool[x]
    try_parts(dleft, sleft, "struct_split")
    try_parts(sleft, dleft, "struct_joined")
    # D: similar text elsewhere (a reading difference AND a move: structure)
    for k, d in sorted(dleft.items()):
        if len(d[3]) < 4:
            continue
        cand = [x for x in sleft if x[0] == k[0] and abs(x[1] - k[1]) <= 20 and sim(d[3], sleft[x][3]) >= .75]
        if cand:
            best = max(cand, key=lambda x: sim(d[3], sleft[x][3]))
            st["struct_moved_misread"] += 1
            st["reading_moved"] += 1                 # misread AND moved: counted in both
            ex["reading"].append((d[3], sleft[best][3], "moved"))
            ex["struct_moved"].append((d[3], k[1:], best[1:], sleft[best][3]))
            del dleft[k], sleft[best]
    st["missing"] = len(dleft)
    st["extra"] = len(sleft)
    ex["missing"] = [d[3] for d in dleft.values()]
    ex["extra"] = [s[3] for s in sleft.values()]
    st["structure"] = sum(v for kk, v in st.items() if kk.startswith("struct_")) + st["missing"] + st["extra"]
    return st, ex


def find_xlsx(rel, kind):
    k = key_of(res(rel))
    base = OUT / ("geo" if kind in ("regular", "as_printed") else "llm")
    p = base / f"{k}.{kind}.xlsx"
    return p if p.exists() else None


def cmd_compare(a):
    sys.stdout.reconfigure(encoding="utf-8")
    from tests.harness import bootstrap as bs
    with contextlib.redirect_stdout(io.StringIO()):
        bs.bootstrap()
    pp = load_pairs()
    rows, tot, details = [], defaultdict(Counter), {}
    unmeasured = []
    for p in pp["pairs"]:
        name = Path(p["scan"]).name.replace(".pdf", "")
        for kind in KINDS:
            fd, fs = find_xlsx(p["digital"], kind), find_xlsx(p["scan"], kind)
            if not fd or not fs:
                unmeasured.append((name, kind, "digital" if not fd else "scan"))
                continue
            D, dm, dsh = cells_of(fd)
            S, sm, ssh = cells_of(fs)
            sd, ss = shape(D, dm, dsh), shape(S, sm, ssh)
            st, ex = compare_cells(D, S)
            rows.append((name, kind, sd, ss, st))
            details[f"{name}|{kind}"] = {"digital": sd, "scan": ss, "counts": dict(st),
                                         "examples": {k: v[:25] for k, v in ex.items()}}
            t = tot[kind]
            t["pairs"] += 1
            t["col_equal"] += sd["columns"] == ss["columns"]
            t["row_equal"] += sd["rows"] == ss["rows"]
            t["merge_equal"] += sd["merges"] == ss["merges"]
            t["dig_values"] += sd["values"]
            t["scan_values"] += ss["values"]
            for k2 in ("equal", "reading", "structure", "extra", "missing", "struct_moved", "moved_other_column", "struct_split",
                       "struct_joined", "struct_type_format", "struct_moved_misread", "reading_moved"):
                t[k2] += st[k2]
    (OUT / "compare.json").write_text(json.dumps({"rows": [(n, k, sd, ss, dict(st)) for n, k, sd, ss, st in rows],
                                                  "details": details, "unmeasured": unmeasured},
                                                 ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    L = ["| pair (scan member) | output | columns D/S | rows D/S | merges D/S | headings D/S | values D/S | equal | reading diffs | structure diffs | of which moved/split/joined/type-fmt | extra cells | missing cells |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for n, k, sd, ss, st in rows:
        L.append(f"| {n} | {NAMES[k]} | {sd['columns']}/{ss['columns']} | {sd['rows']}/{ss['rows']} | {sd['merges']}/{ss['merges']} | "
                 f"{sd['headings']}/{ss['headings']} | {sd['values']}/{ss['values']} | {st['equal']} | {st['reading'] + st['reading_moved']} | {st['structure']} | "
                 f"{st['struct_moved'] + st['struct_moved_misread']}/{st['struct_split']}/{st['struct_joined']}/{st['struct_type_format']} | {st['extra']} | {st['missing']} |")
    L += ["", "| output | pairs measured | same columns | same rows | same merges | digital values | scan values | equal | reading | structure | moved (of which to another column) | split | joined | type/format | extra | missing |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k in KINDS:
        t = tot[k]
        L.append(f"| {NAMES[k]} | {t['pairs']} | {t['col_equal']} | {t['row_equal']} | {t['merge_equal']} | {t['dig_values']} | {t['scan_values']} | "
                 f"{t['equal']} | {t['reading'] + t['reading_moved']} | {t['structure']} | {t['struct_moved'] + t['struct_moved_misread']} ({t['moved_other_column']}) | {t['struct_split']} | "
                 f"{t['struct_joined']} | {t['struct_type_format']} | {t['extra']} | {t['missing']} |")
    if unmeasured:
        L += ["", "Not measured (workbook missing): " + "; ".join(f"{n} {NAMES[k]} ({w})" for n, k, w in unmeasured)]
    text = "\n".join(L)
    print(text)
    if a.md:
        Path(a.md).write_text(text + "\n", encoding="utf-8")


TWINS = ROOT / "docs" / "twins.json"


def _sha(p):
    import hashlib
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def cmd_freeze(a):
    """RUN T22 step 1: docs/twins.json (the manifest) and one FROZEN READING
    per member (tests/fixtures/twins/<key>.pkl.gz, tests/harness/twin_frozen).
    Re-run only when the READING stage changes; say so in the progress file."""
    from tests.harness import bootstrap as bs
    from tests.harness import twin_frozen as TF
    with contextlib.redirect_stdout(io.StringIO()):
        bs.bootstrap()
    from app.services.excel_organized import structure_result
    pp = load_pairs()
    man = {"note": "RUN T22: twin pairs (test data only; the engine never reads this). "
                   "Each scan member with its digital member (or the digital member's first pages, cut). "
                   "Frozen readings: tests/fixtures/twins/<key>.pkl.gz.", "pairs": []}
    done = set()
    for p in pp["pairs"]:
        ent = {"scan": p["scan"], "digital": p["digital"], "digital_full": p["digital_full"],
               "kind": p["kind"], "pages": p["scan_pages"], "found_by": p["found_by"],
               "ground_truth": "isu_paycheck" not in p["scan"]}
        for role in ("scan", "digital"):
            rel = p[role]
            k = key_of(res(rel))
            ent[f"{role}_key"], ent[f"{role}_sha256"] = k, _sha(res(rel))
            out = TF.FROZEN / f"{k}.pkl.gz"
            if k in done or (out.exists() and not a.force):
                done.add(k)
                continue
            t0 = time.time()
            src = str(res(rel))
            if not src.lower().endswith(".pdf"):
                from app.services.excel_organized import _image_as_pdf
                src = _image_as_pdf(src)
            with TF.recording() as cap, contextlib.redirect_stdout(io.StringIO()):
                live, _n, _m = structure_result([(Path(rel).name, None, src)], renderer="regular")
            TF.save(cap, out)
            done.add(k)
            # self-check: the replay must give the live workbook, cell for cell
            again, misses = TF.build(TF.load(out), Path(rel).name, "regular")
            cc = []
            for wb in (live, again):
                b = io.BytesIO(); wb.save(b); b.seek(0)
                cc.append(cells_of(b)[0])
            ok = "replay identical" if cc[0] == cc[1] and not misses else \
                f"REPLAY DIFF {len(set(cc[0]) ^ set(cc[1]))} cells, misses {misses[:2]}"
            print(f"froze {k} ({len(cap['ocr'])} OCR pages, {out.stat().st_size // 1024} KB) {time.time() - t0:.0f}s {ok}", flush=True)
        man["pairs"].append(ent)
    TWINS.write_text(json.dumps(man, indent=1), encoding="utf-8")
    print(f"{len(man['pairs'])} pairs in {TWINS}")


def frozen_counts(pairs=None, kinds=("regular", "as_printed"), keep_examples=False):
    """{pair name: {kind: counts}} from the frozen readings (no OCR, no PDF).
    The parity test and the checker's I29 both call this."""
    from tests.harness import twin_frozen as TF
    man = json.loads(TWINS.read_text(encoding="utf-8"))
    out = {}
    for ent in man["pairs"]:
        name = Path(ent["scan"]).name.replace(".pdf", "")
        if pairs and name not in pairs:
            continue
        caps = {r: TF.load(TF.FROZEN / f"{ent[r + '_key']}.pkl.gz") for r in ("digital", "scan")}
        for kind in kinds:
            cells, bords = {}, {}
            for r, cap in caps.items():
                wb, misses = TF.build(cap, Path(ent[r]).name, kind)
                if misses:
                    raise AssertionError(f"{name} {r} {kind}: frozen reading misses {misses[:3]}")
                x = io.BytesIO()            # saved and re-read: the cells as the download holds them
                wb.save(x)
                x.seek(0)
                cells[r] = cells_of(x)
                x.seek(0)
                bords[r] = borders_of(x)
            (D, dm, dsh), (S, sm, ssh) = cells["digital"], cells["scan"]
            st, ex = compare_cells(D, S)
            sd, ss = shape(D, dm, dsh), shape(S, sm, ssh)
            row = {"structure": st["structure"], "reading": st["reading"] + st["reading_moved"],
                   "moved": st["struct_moved"] + st["struct_moved_misread"], "other_column": st["moved_other_column"],
                   "split": st["struct_split"], "joined": st["struct_joined"], "type_format": st["struct_type_format"],
                   "extra": st["extra"], "missing": st["missing"], "equal": st["equal"],
                   "same_columns": sd["columns"] == ss["columns"], "same_rows": sd["rows"] == ss["rows"],
                   "same_merges": sd["merges"] == ss["merges"],
                   "borders_digital": bords["digital"], "borders_scan": bords["scan"]}
            if keep_examples:
                row["examples"] = {"reading": ex["reading"][:25], "missing": ex["missing"][:25], "extra": ex["extra"][:25]}
            out.setdefault(name, {})[kind] = row
    return out


def frozen_table(got):
    L = ["| pair | output | structure | reading | moved (other col) | split | joined | type/fmt | extra | missing | borders D/S |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    tot = defaultdict(Counter)
    for n, d in got.items():
        for k, r in d.items():
            L.append(f"| {n} | {NAMES[k]} | {r['structure']} | {r['reading']} | {r['moved']} ({r['other_column']}) | "
                     f"{r['split']} | {r['joined']} | {r['type_format']} | {r['extra']} | {r['missing']} | "
                     f"{r.get('borders_digital', '-')}/{r.get('borders_scan', '-')} |")
            t = tot[k]
            t["pairs"] += 1
            for f in ("same_columns", "same_rows", "same_merges"):
                t[f] += bool(r[f])
            t["zero"] += r["structure"] == 0
            for f in ("reading", "structure", "moved", "other_column"):
                t[f] += r[f]
            bd, bs = r.get("borders_digital", 0), r.get("borders_scan", 0)
            t["borders_digital"] += bd
            t["borders_scan"] += bs
            t["border_gap"] += abs(bd - bs)
            t["borders_both"] += (bd > 0) == (bs > 0)
    L += ["", "| output | pairs | same columns | same rows | same merges | pairs with 0 structure | reading | structure | moved (other col) | bordered cells D/S | border gap | pairs bordered alike |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, t in tot.items():
        L.append(f"| {NAMES[k]} | {t['pairs']} | {t['same_columns']} | {t['same_rows']} | {t['same_merges']} | {t['zero']} | "
                 f"{t['reading']} | {t['structure']} | {t['moved']} ({t['other_column']}) | "
                 f"{t['borders_digital']}/{t['borders_scan']} | {t['border_gap']} | {t['borders_both']} |")
    return "\n".join(L), tot


def cmd_frozen(a):
    from tests.harness import bootstrap as bs
    with contextlib.redirect_stdout(io.StringIO()):
        bs.bootstrap()
    got = frozen_counts(keep_examples=True)
    text, _tot = frozen_table(got)
    print(text)
    if a.md:
        Path(a.md).write_text(text + "\n", encoding="utf-8")
    if a.json:
        Path(a.json).write_text(json.dumps(got, indent=1, ensure_ascii=False, default=str), encoding="utf-8")


def cmd_similar(a):
    """Picture-only DEV documents without a name twin: their OCR words (As
    Printed workbook) against every digital DEV document's text layer."""
    sys.stdout.reconfigure(encoding="utf-8")
    import openpyxl
    import pypdfium2 as P
    pp = load_pairs()
    digital = [r for r in dev() if not is_picture(r)]
    dw = {}
    for r in digital:
        d = P.PdfDocument(str(res(r)))
        dw[r] = set(re.findall(r"[a-z0-9]{3,}", " ".join(d[i].get_textpage().get_text_range() for i in range(len(d))).casefold()))
    pics = pp["unpaired_pictures"] + [p["scan"] for p in pp["pairs"]]
    for r in pics:
        x = OUT / "geo" / f"{key_of(res(r))}.as_printed.xlsx"
        if not x.exists():
            print("no workbook", r)
            continue
        wb = openpyxl.load_workbook(x)
        ws = set()
        for sh in wb.worksheets:
            for row in sh.iter_rows(values_only=True):
                ws.update(re.findall(r"[a-z0-9]{3,}", " ".join(str(v) for v in row if v is not None).casefold()))
        best = sorted(((len(ws & w) / max(1, len(ws)), d) for d, w in dw.items()), reverse=True)[:2]
        print(f"{Path(r).name:42} words {len(ws):4}  best {best[0][0]:.2f} {Path(best[0][1]).name}  next {best[1][0]:.2f} {Path(best[1][1]).name}")


def cmd_stage(a):
    """First bad stage of one finding: for each needle (regex), the WORDS the
    reader produced (text, page, box, line id) and the workbook CELLS that hold
    it, in the scan member and its digital twin. Wrong text in the words =
    reading; right words but wrong cells = a layout stage."""
    sys.stdout.reconfigure(encoding="utf-8")
    import fidelity_check as F
    import openpyxl
    F.boot()
    import fidelity_invariants as FI
    for rel in (a.doc, a.twin):
        if not rel:
            continue
        print(f"===== {rel}")
        pages = F.pages_of(res(rel))
        for nd in a.needle:
            rx = re.compile(nd, re.I)
            hits = []
            for pi, p in enumerate(pages):
                lines = {}
                for ln in p.get("lines") or []:
                    for i in ln.get("word_ids") or ln.get("words") or []:
                        lines[i if not isinstance(i, dict) else i.get("id")] = ln.get("id", "?")
                ws = p.get("words") or []
                for j, w in enumerate(ws):
                    ctx = " ".join(x["text"] for x in ws[max(0, j - 2):j + 3])
                    if rx.search(w["text"]) or rx.search(ctx):
                        hits.append(f"p{pi + 1} '{w['text']}' {w.get('origin', '')} conf={w.get('conf', w.get('confidence', ''))} "
                                    f"y={round(w.get('top', w.get('y0', 0)))} x={round(w.get('x0', 0))} line={lines.get(w.get('id'), '?')} ctx=[{ctx}]")
            print(f"  WORDS /{nd}/: {len(hits)}")
            for h in hits[:6]:
                print("    ", h)
            for kind in ("as_printed", "regular"):
                x = OUT / "geo" / f"{key_of(res(rel))}.{kind}.xlsx"
                if not x.exists():
                    continue
                wb = openpyxl.load_workbook(x)
                got = []
                for ws in wb.worksheets:
                    for c in FI.used_cells(ws):
                        t = c.value if isinstance(c.value, str) else FI.display(c.value, c.number_format)
                        if rx.search(str(t)):
                            got.append(f"{ws.title[:12]}!{c.coordinate}={str(t)[:60]!r}")
                print(f"  CELLS {kind}: {got[:8]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["pairs", "build-geo", "build-llm", "compare", "similar", "stage",
                                    "freeze", "frozen"])
    ap.add_argument("--force", action="store_true", help="freeze: re-freeze members already frozen")
    ap.add_argument("--json", default="")
    ap.add_argument("--doc", default="")
    ap.add_argument("--twin", default="")
    ap.add_argument("--needle", action="append", default=[])
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--md", default="")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    {"pairs": cmd_pairs, "build-geo": cmd_build_geo, "build-llm": cmd_build_llm,
     "compare": cmd_compare, "similar": cmd_similar, "stage": cmd_stage,
     "freeze": cmd_freeze, "frozen": cmd_frozen}[a.cmd](a)


if __name__ == "__main__":
    main()
