"""A second question about the few values in doubt (RUN T16, phase 3). OFF by
default (`SECOND_OPINION_SLOTS=0`): it costs one model call per document that
has a doubtful value, and the blind set showed nothing left for it to settle.

For at most `SECOND_OPINION_SLOTS` single values that are low, flagged by
`label_check` or read differently by two readers, the model is shown the page
and asked a DIFFERENT question: which printed text answers this label? quote
it. The same value again: the doubt of the label check is withdrawn. Another
value: flagged `second_opinion:<what it said>`. A value is never replaced."""
from __future__ import annotations

import re

REASON = "second_opinion"
ASK = {"wrong_label", "readings_disagree", "grounding_failed"}


def limit() -> int:
    try:
        from app.config import settings
        return max(0, int(getattr(settings, "SECOND_OPINION_SLOTS", 0) or 0))
    except Exception:
        return 0


def _same(a, b):
    from two_readers import norm, number
    x, y = number(a), number(b)
    return abs(x - y) < 1e-6 if x is not None and y is not None else norm(a) == norm(b)


def doubtful(ed) -> list:
    """[(ref, label, value, page)] worth asking about."""
    prov, conf = ed.get("field_provenance") or {}, (ed.get("validation") or {}).get("confidence_map") or {}
    out = []
    for f in (ed.get("slot_map") or {}).get("fields") or []:
        ref, v = f.get("ref"), str((ed.get("extracted_fields") or {}).get(f.get("ref")) or "").strip()
        p = prov.get(ref) or {}
        why = {str(r).partition(":")[0] for r in p.get("review_reasons") or []}
        if v and (conf.get(ref) == "low" or why & ASK):
            out.append((ref, str(f.get("row_label") or ""), v, p.get("page") or 1))
    return out


def apply(orchestrator, results, file_path, most=None):
    most = limit() if most is None else most
    if not most:
        return results
    for r in results or []:
        ed = getattr(r, "extracted_data", None)
        if not isinstance(ed, dict):
            continue
        try:
            _one(orchestrator, ed, file_path, doubtful(ed)[:most])
        except Exception as e:                 # the doubts simply stand
            print(f"[SECOND] not asked ({type(e).__name__})", flush=True)
    return results


def _one(orchestrator, ed, file_path, ask):
    if not ask:
        return
    from core.preprocessor import _image_to_base64
    from extractor import _llm_json
    import ocr_source as O
    pages = sorted({int(p) for *_x, p in ask})[:4]
    if str(file_path).lower().endswith(".pdf"):
        images = [_image_to_base64(O.render_pdf_page(file_path, n, dpi=150)) for n in pages]
    else:
        from core.preprocessor import open_image_bounded
        images = [_image_to_base64(open_image_bounded(file_path))]
    q = "\n".join(f'{i}. "{label}"' for i, (_r, label, _v, _p) in enumerate(ask, 1))
    prompt = ("Look at the document page(s). For each label below, which printed text answers it? Quote that text exactly "
              "as printed. If the page does not show it, answer with an empty text.\n" + q +
              '\n\nAnswer as JSON: {"answers": [{"n": 1, "text": "..."}]}')
    got, _resp = _llm_json(orchestrator, prompt, "You quote printed text from documents, exactly.", images=images)
    said = {}
    for a in (got or {}).get("answers") or []:
        if isinstance(a, dict) and str(a.get("n", "")).isdigit():
            said[int(a["n"])] = str(a.get("text") or "").strip()
    for i, (ref, _label, value, _p) in enumerate(ask, 1):
        if i not in said:
            continue
        p = ed.setdefault("field_provenance", {}).setdefault(ref, {})
        why = [str(x) for x in p.get("review_reasons") or []]
        if said[i] and _same(said[i], value):
            why = [x for x in why if not x.startswith("wrong_label")]
            p["second_opinion"] = "agrees"
            conf = ((ed.get("validation") or {}).get("confidence_map") or {}).get(ref)
            p["review_required"] = bool(why) or conf in ("low", "unverified")
        else:
            what = re.sub(r"\s+", " ", said[i])[:60] or "not on the page"
            why.append(f"{REASON}:{what}")
            p["second_opinion"], p["review_required"] = "differs", True
            ed["needs_review"] = True
        p["review_reasons"] = why
