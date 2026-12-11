"""Run T1, 2f: a document's perception stored with its result.

Read once per FILE when the job saves it (every record of a split file
gets the pages it covers) and packed into `document_results.perception_json`.
Exports and the structure engine read it back with `stored`; the uploaded
file is not needed again. Never fatal: a perception that cannot be read is
stored as nothing and said once in the log."""
from __future__ import annotations

import app.services.paths  # noqa: F401  (engine on sys.path)
from log_safety import doc_ref, exc_brief


def read(path, cache: dict, pages=None):
    """The file's perception, read once per path (None for a non-PDF or an
    unreadable file). RUN T19: `pages` (1-based FILE page numbers) are the
    only pages read - the words of an unselected page are never stored, and
    it is never OCR'd; None = every page, as before."""
    key = str(path)
    if key in cache:
        return cache[key]
    doc = None
    try:
        import perception as P
        from app.config import settings
        at_job = bool(getattr(settings, "SCAN_READ_AT_EXTRACTION", True))
        pdf = path if key.lower().endswith(".pdf") else None
        if pdf is None and at_job:
            from app.services.excel_organized import _image_as_pdf
            pdf = _image_as_pdf(path)                # a photo is a page too
        if pdf is not None and pages is not None and not pages:
            pdf = None                               # nothing selected: nothing read
        if pdf is not None:
            import scan_worker
            chosen = sorted({int(p) for p in pages}) if pages is not None else None
            with scan_worker.hold(pdf, chosen):
                doc = P.read_document(pdf, pages=chosen,
                                      ocr=bool(getattr(settings,
                                                       "STRUCTURE_OCR_AT_EXTRACTION", False)))
                if at_job:
                    # RUN T17: a scan is read while the job runs, never inside a
                    # download (17 s a page: the browser had given up by then)
                    P.ocr_pages(doc, pdf)
                    cache[(key, "pdf")] = str(pdf)
    except Exception as e:
        print(f"[PERCEPTION] {doc_ref(key)}: not stored ({exc_brief(e)})", flush=True)
    cache[key] = doc
    return doc


def packed_for(path, extracted: dict, cache: dict, orchestrator=None, pages=None):
    """The packed perception of the pages this record covers (with model
    layout plans when STRUCTURE_PLANS_AT_EXTRACTION is on and an
    orchestrator is given). RUN T19: `pages` = the user's page choice for
    this file; see `read`."""
    import perception as P
    doc = read(path, cache, pages)
    if not doc:
        return None
    if orchestrator is not None and not doc.get("plans"):
        from app.config import settings
        on = bool(getattr(settings, "STRUCTURE_PLANS_AT_EXTRACTION", False))
        # RUN T11 S4: the job log says, per file, whether layout plans are
        # asked (the same setting the boot line reports), and which are not
        print(f"[STRUCTURE] {doc_ref(str(path))}: STRUCTURE_PLANS_AT_EXTRACTION="
              f"{'on' if on else 'off'} ({'model plans for pages whose geometry plan does not validate' if on else 'geometry plans only, no model call'})",
              flush=True)
        if on:
            att = plan_pages(doc, orchestrator, path)
            if att and isinstance(extracted, dict):
                # what the plans cost is the document's cost (Run T1, 1b)
                extracted.setdefault("diagnostics", {})["structure_attempts"] = att
    rng = (extracted or {}).get("source_pages")
    pages = doc["pages"]
    if isinstance(rng, (list, tuple)) and len(rng) == 2:
        try:
            lo, hi = int(rng[0]), int(rng[1])
            pages = [p for p in pages if lo <= int(p["page"]) <= hi]   # 4.01: a picture on page 4
        except (TypeError, ValueError):
            pass
    if cache.get((str(path), "pdf")):
        try:                        # RUN T17: the second reading too (engine/two_readers)
            import two_readers
            import scan_worker
            with scan_worker.hold(cache[(str(path), "pdf")]):
                two_readers.reconcile_perception({"pages": pages}, cache[(str(path), "pdf")], extracted)
        except Exception as e:
            print(f"[PERCEPTION] {doc_ref(str(path))}: no second reading ({exc_brief(e)})", flush=True)
    return P.pack({**doc, "pages": pages})


def stored(doc_result):
    """The perception stored on a DocumentResult, or None."""
    import perception as P
    return P.unpack(getattr(doc_result, "perception_json", None))


def plan_pages(perc, orchestrator, file_path, model=None, log=print):
    """Run T1, 3b/3g: model layout plans for every page of `perc`, stored on
    it (`perc["plans"]`), cached by file hash + model + prompt version. Only
    when STRUCTURE_PLANS_AT_EXTRACTION is on; never fatal - a page whose
    plan cannot be had is laid out from geometry at export time."""
    import llm_contract as C
    import structure_engine as S
    from extractor import _llm_json
    model = model or C.setting("GEMINI_MODEL", "") or ""
    images = _page_images(file_path, [p["page"] for p in perc.get("pages") or []]
                          if perc.get("pages") else None)

    def ask_page(page):
        img = images.get(page["page"])

        def ask(prompt, line_ids):
            from app.config import settings
            budget = int(getattr(settings, "GEMINI_THINKING_BUDGET_PLAN", 0))
            with C.section(f"structure plan p{page['page']}"):
                return _llm_json(orchestrator, prompt, S.SYSTEM,
                                 images=[img] if img else None,
                                 text="" if img else prompt, temperature=0.0,
                                 thinking_budget=budget)
        return ask
    with C.collect_attempts(fresh=True) as attempts:
        try:
            S.make_plans(perc, ask_page, S.file_hash(file_path), model,
                         log=lambda s: log(f"[STRUCTURE] {s}"))
        except Exception as e:
            log(f"[STRUCTURE] plans not made ({exc_brief(e)}); geometry will be used")
    return list(attempts)


def _page_images(file_path, pages=None) -> dict:
    """page number -> base64 JPEG, or {} when pages cannot be rendered.
    RUN T19: with `pages`, only those FILE pages are rendered."""
    try:
        from pdf2image import convert_from_path
        import base64
        import io
        out = {}

        def _put(i, im):
            buf = io.BytesIO()
            im.convert("RGB").save(buf, "JPEG", quality=80)
            out[i] = base64.b64encode(buf.getvalue()).decode("ascii")
        if pages is None:
            for i, im in enumerate(convert_from_path(str(file_path), dpi=110), 1):
                _put(i, im)
        else:
            for n in sorted({int(p) for p in pages}):
                for im in convert_from_path(str(file_path), dpi=110,
                                            first_page=n, last_page=n):
                    _put(n, im)
        return out
    except Exception:
        return {}
