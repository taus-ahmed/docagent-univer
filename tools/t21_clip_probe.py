r"""RUN T21 P1 (E6): how is a text hidden on a page? Lists the text objects of a
page with their place, depth inside form XObjects and clip box, as PDFium sees
them, for the objects whose text matches a pattern.

    python tools\t21_clip_probe.py SOURCE.pdf PAGE [--find TEXT] [--max 20]
"""
import argparse
import ctypes
import sys

import pypdfium2 as pdfium
import pypdfium2.raw as R

ap = argparse.ArgumentParser()
ap.add_argument("source")
ap.add_argument("page", type=int)
ap.add_argument("--find", default="")
ap.add_argument("--max", type=int, default=20)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
pdf = pdfium.PdfDocument(a.source)
page = pdf[a.page - 1]
tp = page.get_textpage()
print("has GetTextObject:", hasattr(R, "FPDFText_GetTextObject"))


def clip_box(obj):
    cp = R.FPDFPageObj_GetClipPath(obj)
    if not cp:
        return "none"
    n = R.FPDFClipPath_CountPaths(cp)
    out = []
    for i in range(max(0, n)):
        xs, ys = [], []
        for s in range(R.FPDFClipPath_CountPathSegments(cp, i)):
            seg = R.FPDFClipPath_GetPathSegment(cp, i, s)
            x, y = ctypes.c_float(), ctypes.c_float()
            R.FPDFPathSegment_GetPoint(seg, x, y)
            xs.append(x.value)
            ys.append(y.value)
        if xs:
            out.append(tuple(round(v, 1) for v in (min(xs), min(ys), max(xs), max(ys))))
    return out


shown = total = 0


def walk(count, get, depth):
    global shown, total
    for i in range(count):
        o = get(i)
        t = R.FPDFPageObj_GetType(o)
        if t == R.FPDF_PAGEOBJ_FORM:
            m = R.FS_MATRIX()
            R.FPDFPageObj_GetMatrix(o, m)
            print("  " * depth, "FORM", i, "clip", clip_box(o),
                  [round(v, 2) for v in (m.a, m.b, m.c, m.d, m.e, m.f)],
                  "objects", R.FPDFFormObj_CountObjects(o))
            walk(R.FPDFFormObj_CountObjects(o), lambda k, o=o: R.FPDFFormObj_GetObject(o, k), depth + 1)
        elif t == R.FPDF_PAGEOBJ_TEXT:
            total += 1
            n = R.FPDFTextObj_GetText(o, tp, None, 0)
            buf = ctypes.create_string_buffer(n + 2)
            R.FPDFTextObj_GetText(o, tp, ctypes.cast(buf, ctypes.POINTER(R.FPDF_WCHAR)), n)
            text = buf.raw[:n].decode("utf-16-le", "ignore").strip("\0")
            if a.find.lower() in text.lower() and shown < a.max:
                shown += 1
                l, b, r, tt = (ctypes.c_float() for _ in range(4))
                R.FPDFPageObj_GetBounds(o, l, b, r, tt)
                print("  " * depth, i, repr(text[:40]), "box",
                      [round(v.value, 1) for v in (l, b, r, tt)], "clip", clip_box(o),
                      "mode", R.FPDFTextObj_GetTextRenderMode(o))


walk(R.FPDFPage_CountObjects(page), lambda k: R.FPDFPage_GetObject(page, k), 0)
print(total, "text objects")
