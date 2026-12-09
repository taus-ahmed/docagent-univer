"""
DocAgent — Extraction Engine
============================

The single extraction entry point. There is ONE pipeline:

    template -> shape -> slot-directed extraction    (engine/slot_extractor.py)

A document with no template takes the same path; its shape comes from
inference (engine/shape_inference.py) instead of from the user, and the
inferred template is handed back so it can be saved and reused.

Phase 2d removed the USE_NEW_EXTRACTOR flag, the legacy inline pipeline and
the layout/field/CBM paths. Phase 3 removed the three-layer no-template
engine. Nothing silently falls back to anything.
"""

import re
import time
from pathlib import Path

from log_safety import doc_ref, exc_brief
import timings as TM


# ── small helpers ────────────────────────────────────────────────────────────

def _log(tag, msg):
    print(f"[{tag}] {msg}", flush=True)


def _stacked_of(page_lines):
    """Run T, 4: the page's stacked headings (text_layer.stacked_headings),
    each pair once."""
    if not page_lines:
        return None
    from text_layer import stacked_headings
    seen, out = set(), []
    for pl in page_lines:
        for s_ in stacked_headings(pl or []):
            k = (s_["top"], s_["bottom"])
            if k not in seen:
                seen.add(k)
                out.append(s_)
    return out or None


def _norm(s) -> str:
    """Lowercase, strip non-alphanumerics — for fuzzy heading/section matching."""
    return re.sub(r'[^a-z0-9]+', '', str(s or "").lower())


def _digits(s) -> str:
    return re.sub(r'[^0-9]', '', str(s or ""))


def pages_not_selected_text(left, total) -> str:
    """RUN T19: the one plain line every download and result carries for the
    pages the user left unticked (FILE page numbers)."""
    left = [int(p) for p in left]
    return (f"Page{'s' if len(left) != 1 else ''} {', '.join(map(str, left))} of "
            f"{int(total)} {'were' if len(left) != 1 else 'was'} not selected and "
            f"{'were' if len(left) != 1 else 'was'} not read.")


def _unreadable(file_path, doc):
    """Why this file has nothing to read, or "" when it has something.

    Only a file with NO page text and NO page image counts — a blank page or
    a scan has something (it goes to OCR and is flagged there)."""
    if list(getattr(doc, "page_texts", []) or []) or (doc.page_images_b64 or []):
        return ""
    name = Path(file_path).name
    try:
        if Path(file_path).stat().st_size == 0:
            return f"{name} is empty (0 bytes)"
    except OSError:
        pass
    if str(getattr(doc, "file_type", "")) == "pdf":
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(file_path))
            if reader.is_encrypted:
                return (f"{name} is password-protected and could not be opened; "
                        f"remove the password and upload it again")
            if len(reader.pages) == 0:
                return f"{name} has no pages"
        except Exception:
            pass
    why = str(getattr(doc, "processing_notes", "") or "").strip()
    return (f"{name} could not be read" + (f": {why}" if why else "")
            + " — check the file opens, and upload it again")


def extraction_temperature() -> float:
    """Overnight A6: the temperature of every extraction call —
    EXTRACTION_TEMPERATURE from the environment, then settings, else 0."""
    import os
    raw = os.environ.get("EXTRACTION_TEMPERATURE")
    if raw is None:
        try:
            from config import settings
            raw = getattr(settings, "EXTRACTION_TEMPERATURE", 0.0)
        except Exception:
            raw = 0.0
    try:
        return float(raw)
    except (TypeError, ValueError):
        return 0.0


def _llm_json(orchestrator, prompt, system, images=None, text="", model=None,
              temperature=None, **options):
    """
    One logical model call (vision-first, all images), returning
    (parsed_dict_or_None, response_or_None).

    RETRIES ARE TYPED (Run A, A2) and never loop:
      - transport failures (timeout, 429 rate limit, 5xx) are retried INSIDE
        the provider, with backoff, jitter and Retry-After, in one budget;
      - MAX_TOKENS: ONE more call with twice the output cap and the thinking
        budget turned down, because on gemini-2.5 thinking spends the cap;
      - invalid JSON / empty answer / no candidate: ONE more identical call;
      - a quota exhausted, an invalid request, an auth failure or a policy
        block: never retried;
      - a vision call the provider refused for a non-terminal reason falls
        back to the text alone, as before.

    `options` go to the provider untouched (`response_schema`,
    `max_output_tokens`, `thinking_budget`). The returned response carries
    every attempt (`attempts`) and `tokens_used` summed over all of them.
    `model` pins the Gemini tier; `temperature` is 0 for shape inference.
    """
    import llm_contract as C
    from connectors.base import LLMResponse

    if not images and not text:
        return None, None
    if temperature is None:
        temperature = extraction_temperature()
    attempts, tokens = [], 0

    def call(**kw):
        nonlocal tokens
        try:
            r = orchestrator.llm.extract(prompt=prompt, system_instruction=system,
                                         model=model, temperature=temperature,
                                         **kw)
        except Exception as e:
            _log("LLM", f"call raised: {exc_brief(e)}")
            r = LLMResponse(raw_text="", success=False,
                            error=f"{type(e).__name__}: {e}", error_kind="exception")
        for a in getattr(r, "attempts", None) or []:
            if isinstance(a, dict):
                a.setdefault("temperature", temperature)   # A6: per attempt
        attempts.extend(getattr(r, "attempts", None) or [])
        tokens += int(getattr(r, "tokens_used", 0) or 0)
        return r

    def ok(r):
        return bool(r and getattr(r, "success", False) and getattr(r, "parsed_json", None))

    kw = dict(options)
    if images:
        resp = call(image_b64=images, **kw)
        if not ok(resp) and text and getattr(resp, "error_kind", None) not in (
                C.NEVER_RETRY | {C.TRANSIENT, C.MAX_TOKENS}):
            resp = call(text=text, **kw)
            kw["_text_only"] = True
    else:
        resp = call(text=text, **kw)
        kw["_text_only"] = True
    text_only = kw.pop("_text_only", False)
    payload = {"text": text} if text_only else {"image_b64": images}

    if not ok(resp):
        kind = getattr(resp, "error_kind", None)
        if kind == C.MAX_TOKENS:
            cap = int(options.get("max_output_tokens")
                      or C.setting("GEMINI_MAX_OUTPUT_TOKENS", 8192))
            pro = "pro" in str(model or C.setting("GEMINI_MODEL", "")).lower()
            with C.section(f"{C.CALL_SECTION.get() or 'call'}|retry:max_tokens"):
                resp = call(**payload, **{**options,
                                          "max_output_tokens": min(cap * 2, 65536),
                                          "thinking_budget": 128 if pro else 0})
        elif kind in (C.INVALID_JSON, C.EMPTY, C.NO_CANDIDATE):
            with C.section(f"{C.CALL_SECTION.get() or 'call'}|retry:{kind}"):
                resp = call(**payload, **options)

    if resp is not None:
        try:
            resp.attempts = attempts
            resp.tokens_used = tokens
        except AttributeError:
            pass
    if ok(resp):
        return resp.parsed_json, resp
    return None, resp




def _with_label_provenance(template_data, page_lines):
    """`template_data` + this DOCUMENT's label provenance, on a copy.

    Provenance is a property of (label, document), never of the schema. A
    batch-reused schema is shared by every document of its kind, so storing the
    quotes on it handed the second statement the FIRST one's lines — including
    its statement number, which `test_batch_isolation` caught as contamination.
    The copy is shallow and the schema itself is never mutated, because the
    next document of this kind gets the same object.
    """
    if not template_data or not template_data.get("inferred"):
        return template_data
    out = dict(template_data)
    out["inferred_label_provenance"] = _label_provenance(
        out.get("layout"), page_lines)
    return out


def _label_provenance(grid, page_lines):
    """{cell_ref: {source, page}} for every inferred label PRINTED on the page.

    I5 mode 2. An inferred label is the model's own word for a value, and by
    standing policy it does not have to be the document's (CLAUDE.md, "Naming":
    a letterhead company name has no printed label at all, and an ambiguous one
    is deliberately replaced by the precise term). So this REQUIRES nothing,
    rejects nothing and renames nothing — it records the line a label was read
    from when there is one.

    Measured before it existed: of 2,858 inference labels in the recorded
    corpus, 1,599 are printed verbatim and 1,259 are not, and nothing could
    tell which of those 1,259 were policy and which were contamination, because
    a label carried no location. This is what makes that answerable.

    Kept OUT of the grid on purpose. A grid cell is `{value, style}` — text a
    user could have typed — and that is the invariant the whole one-rule shape
    system rests on. This travels beside it, exactly as `field_provenance` is
    kept apart from `extracted_data`.
    """
    if not page_lines:
        return {}
    from text_layer import find_line, line_page, text_from_lines
    lines = [ln for pg in page_lines for ln in (pg or [])]
    if not lines:
        return {}
    out = {}
    for key, cell in (grid or {}).get("cells", {}).items():
        value = str((cell or {}).get("value") or "").strip()
        if not value:
            continue
        ln = find_line(lines, value)
        if not ln:
            continue
        try:
            r, c = (int(x) for x in key.split(","))
        except (ValueError, AttributeError):
            continue
        out[_cell_ref(r, c)] = {"source": text_from_lines([ln]),
                                "page": line_page(ln)}
    return out


def _cell_ref(row, col):
    letters = ""
    c = int(col)
    while True:
        letters = chr(ord("A") + c % 26) + letters
        c = c // 26 - 1
        if c < 0:
            break
    return f"{letters}{int(row) + 1}"


def _infer_template_data(orchestrator, file_path, doc_text_pages, page_images,
                         page_lines=None):
    """Phase 3 — read the document, design a template for it, and return the
    same `template_data` a saved template would produce. Returns None if the
    document's structure could not be worked out.

    The point is that nothing downstream can tell the difference: the inferred
    grid goes through `compute_shape` and `run_slot_extraction` exactly as a
    user's grid does. There is no separate no-template engine.
    """
    from shape_inference import build_grid, infer_template, signature
    from template_shape import compute_shape, is_usable

    # The canonical vocabulary is chosen by keyword pre-screening — no LLM
    # call, and only a hint: the model still decides the document type itself.
    # I5 mode 1 — the SAME pages with their column breaks kept, so a block
    # heading printed beside another one is not read as owning its neighbour's
    # lines. `doc_text_pages` is untouched: it is what `verify_span` grounds
    # against and what slot extraction is prompted with.
    column_pages, marked = [], 0
    if page_lines:
        from text_layer import column_text_pages
        column_pages, marked = column_text_pages(page_lines, doc_text_pages)
        if marked:
            _log("INFER", f"{doc_ref(file_path)}: {marked} page(s) carry a column "
                          f"break; inference reads them with columns kept")
    inferred = infer_template(orchestrator, doc_text_pages, page_images,
                              file_path.name,
                              doc_type_hint=_hint_type("\n".join(
                                  str(t or "") for t in (doc_text_pages or []))),
                              column_pages=column_pages or None,
                              stacked=_stacked_of(page_lines))
    if not inferred:
        return None
    # Run R, R1: a grouped table (a vendor line above its invoice rows, a
    # subtotal below) gets a column for the group, so the export says whose
    # each row is. Decided by arithmetic on the text layer, never by the model.
    from row_groups import add_group_column
    group_col = add_group_column(inferred, page_lines)
    if group_col:
        _log("INFER", f"{doc_ref(file_path)}: grouped rows - column {group_col!r} added")
    grid = build_grid(inferred)
    shape = compute_shape(grid, log=lambda m: _log("INFER", m))
    if not is_usable(shape):
        _log("INFER", f"{doc_ref(file_path)}: inferred template has no slots")
        return None

    sig = signature(inferred)
    _log("INFER", f"{doc_ref(file_path)}: shape {sig} — "
                  f"{len(shape['field_slots'])} slots, "
                  f"{len(shape['repeat_bands'])} band(s), "
                  f"needs {shape['required_columns']} columns")
    return {
        "mode": "layout",
        "layout": grid,
        "doc_type": inferred["document_type"],
        "name": inferred["title"] or file_path.stem,
        "shape": shape,
        "inferred": inferred,
        "shape_signature": sig,
        "regions": {"primary_mode": "slot"},
    }


# ══════════════════════════════════════════════════════════════════════════════
# BATCH SCHEMA REUSE  (Phase 8)
# ══════════════════════════════════════════════════════════════════════════════
#
# Inference names the columns, and naming is the one thing it does not do the
# same way twice: on the SAME document, run to run, "Doc No" became "Document
# Number" and "Company EIN" became "Company Tax ID". `signature()` hashes those
# names, and the exporter groups sheets by signature — so fifty invoices with
# the identical printed layout produced up to fifty sheets, each with slightly
# different column headings, instead of one sheet with fifty rows. That is
# worse than any accuracy number: it defeats the point of batch extraction.
#
# The fix is not to make inference more stable. It is to run it ONCE per
# document kind per job and reuse the answer, which drives within-batch
# variance to exactly zero — the schema is not re-derived, so it cannot differ.
#
# Two things this must not break:
#
#   MIXED BATCHES. A job holding an invoice, a statement and a cheque must
#   still produce three shapes. Reuse is keyed by document type, decided by
#   `classify_by_hints` — keyword pre-screening, no LLM call, no cost — so a
#   document only inherits a schema built for its own kind.
#
#   TWO LAYOUTS OF THE SAME TYPE. Two invoice designs in one job both classify
#   as sales_invoice, and the second would inherit a schema with the wrong
#   fields. So a reused schema has to EARN it: the document is extracted with
#   it, and if it fills too few of the slots the result is thrown away and the
#   document gets its own inference. A reused schema that fits costs one LLM
#   call instead of two; one that does not costs three, and is rare.

#: A reused schema must fill at least this share of its field slots, or it is
#: judged not to fit this document and inference runs for it after all. Set
#: from the observed fill rates: a fitting schema fills nearly all of them, a
#: mismatched one fills almost none, and there is a wide gap in between.
_REUSE_MIN_FILL = 0.4


def _hint_type(doc_text):
    """Cheap document-type guess — keyword pre-screening, NO LLM call.

    Only ever used to decide which already-inferred schema to OFFER a document.
    A wrong guess costs an extra inference call (the fill-rate check rejects
    the schema); it can never put a value in the wrong place, because the
    schema still has to fit before anything is kept.
    """
    try:
        from app.api.routes.extract import _classify_by_hints
        return _classify_by_hints(doc_text or "") or ""
    except Exception:
        return ""


def _fill_rate(results):
    """Share of the template's field slots that came back with a value."""
    for r in results or []:
        ed = getattr(r, "extracted_data", None)
        if not isinstance(ed, dict):
            continue
        slots = ((ed.get("slot_map") or {}).get("fields") or [])
        if not slots:
            continue
        filled = len(ed.get("extracted_fields") or {})
        return filled / len(slots)
    return 0.0


# Document types routed to slot-directed extraction. Phase 1 scoped this to
# bank_statement so the change could be measured in isolation; Phase 2c widens
# it to every document type, because slot addressing by (row label, column
# header) is what removes the layout path's 2-column ceiling.
# None = all document types.
_SLOT_DOC_TYPES = None


def run_extraction(orchestrator, file_path, template_data, selected_pages=None,
                   batch_schemas=None):
    """The extraction (`_run_extraction`), then Run Q Phase 3 (Q11): whether
    the TEMPLATE fits the document is said on every result - a form the
    document prints that the template does not cover is named in a visible
    note, and a template of a type the page does not read as raises "This
    does not look like a <type>". Both only say; no value is changed."""
    import timings as TM
    clock = TM.begin()
    t0 = time.perf_counter()
    import pdf_cache
    try:
        results = _run_extraction(orchestrator, file_path, template_data,
                                  selected_pages=selected_pages, batch_schemas=batch_schemas)
        import template_fit
        import two_readers
        with TM.stage("checks_after"):
            # RUN T16: on a machine-read page a value is believed when the
            # OCR words and the model's own reading of the image agree
            results = two_readers.apply(results, file_path)
            results = template_fit.apply(results, file_path, template_data,
                                         pages=selected_pages)
            if template_data:
                import second_opinion
                second_opinion.apply(orchestrator, results, file_path)
            if template_data:               # RUN T16: asked, filled, empty, to check - in words
                import label_check
                for r in results or []:
                    ed_ = getattr(r, "extracted_data", None)
                    if isinstance(ed_, dict) and ed_.get("slot_map"):
                        ed_["completeness"] = label_check.completeness(ed_)
    finally:
        pdf_cache.release(file_path)          # RUN T8: the shared parse ends with the file
    TM.add("total", time.perf_counter() - t0)
    snap = TM.snapshot(clock)
    # RUN T8 (stage 5): seconds per stage on every result (admin-visible)
    # and one job-log line - stage names and numbers only
    for r in results or []:
        ed = getattr(r, "extracted_data", None)
        if isinstance(ed, dict):
            ed["timings"] = dict(snap)
    _log("TIMING", f"{doc_ref(file_path)}: " + ", ".join(
        f"{k}={v}" for k, v in sorted(snap.items())))
    return results


def _run_extraction(orchestrator, file_path, template_data, selected_pages=None,
                    batch_schemas=None):
    """
    Single entry point. Returns list[DocumentExtractionResult].

    Two outcomes, decided at the start:

      no template (or a template with no slots) -> infer one, then the same path
      a template with a usable shape            -> slot-directed extraction

    The shape says how many columns the template needs; slot addressing serves
    any number, so the only way to fail is a template with nowhere to put
    anything — and that fails loudly, with a message saying what to change.

    `batch_schemas` is a caller-owned dict, one per JOB, that lets documents of
    the same kind share a single inferred schema instead of each inferring its
    own differently-named copy. Pass None (the default) to infer per document,
    which is what a single-document call wants. See the BATCH SCHEMA REUSE
    block above.
    """
    from core.preprocessor import preprocess_file

    file_path = Path(file_path)
    default_doc_type = (template_data or {}).get("doc_type", "other")
    start = time.time()

    # ── Preprocess (shared by all paths) ──
    import timings as TM
    with TM.stage("ingest"):
        # RUN T19: a page the user did not select is NOT READ - no text
        # layer, no OCR, no render (core/preprocessor.py). The lists come
        # back one entry per FILE page, empty for an unselected page, and the
        # filter below drops those entries exactly as it always did.
        doc = (preprocess_file(file_path, pages=list(selected_pages))
               if selected_pages is not None else preprocess_file(file_path))
    unreadable = _unreadable(file_path, doc)
    if unreadable:
        # NOTHING TO READ: a named failure for this file, before any model
        # call. It used to reach the model with nothing and fail as "no usable
        # JSON" — the right outcome under the wrong reason.
        _log("ROUTE", f"{doc_ref(file_path)}: unreadable, failed before any model call")
        from app.api.routes.extract import _fail
        return [_fail(file_path.name, unreadable)]
    doc_text_pages = list(getattr(doc, "page_texts", []) or [])
    # Positional evidence, one list of visual lines per page. Kept alongside
    # the text rather than replacing it: the model reads text, validation
    # reads geometry. See engine/text_layer.py.
    doc_page_lines = list(getattr(doc, "page_lines", []) or [])
    doc_text = doc.extracted_text or ""
    page_images = doc.page_images_b64 or []
    # The FILE page number of every entry of doc_text_pages, carried beside it
    # so that whatever slices the lists — selected_pages here, document
    # boundaries below — page-level facts are still stated in file pages.
    page_numbers = list(range(1, len(doc_text_pages) + 1))
    # SELECTED PAGES FILTER EVERYTHING THE MODEL CAN SEE. This used to run
    # only when page images existed, and never touched `doc_text` — the
    # aggregate text that `_llm_json` sends whole on its text fallback, and
    # the only text there is when no page rendered. A page the user left out
    # reached the model on both paths.
    #
    # AND IT FAILS CLOSED. A selection that resolves to no page of this file
    # used to skip the filter and send EVERY page. Now: valid FILE page
    # numbers are kept once each, in file order; anything else is reported;
    # and a selection with nothing valid in it fails by name before any model
    # call.
    ignored_pages = []
    # RUN T19: (the selected FILE pages, the pages left out, the file's page
    # count) when the user chose pages, else None - said on every result.
    page_choice = None
    # `[]` is a selection of NOTHING and fails closed below; only None means
    # "no selection". `if selected_pages:` read an empty list as None.
    if selected_pages is not None:
        total = len(doc_text_pages) or len(page_images)
        wanted = set()
        for n in selected_pages:
            try:
                page = int(n)
            except (TypeError, ValueError):
                page = None
            if (page is not None and page == n and not isinstance(n, bool)
                    and 0 < page <= total):
                wanted.add(page)
            else:
                ignored_pages.append(n)
        keep = [p - 1 for p in sorted(wanted)]
        if not keep:
            from app.api.routes.extract import _fail
            shown = ", ".join(str(n) for n in selected_pages)
            _log("ROUTE", f"{doc_ref(file_path)}: selected pages [{shown}] name no "
                          f"page of this {total}-page file — nothing extracted")
            return [_fail(file_path.name,
                          (f"None of the selected pages ({shown}) exist in this "
                           f"file, which has {total} page(s). Nothing was "
                           f"extracted.") if selected_pages else
                          (f"No pages were selected from this file, which has "
                           f"{total} page(s). Nothing was extracted."))]
        # an unselected page has an empty image entry (RUN T19): never sent
        page_images = [page_images[i] for i in keep if i < len(page_images) and page_images[i]]
        page_choice = (sorted(wanted),
                       [p for p in range(1, total + 1) if p not in wanted], total)
        doc_text_pages = [doc_text_pages[i] for i in keep if i < len(doc_text_pages)]
        doc_page_lines = [doc_page_lines[i] for i in keep if i < len(doc_page_lines)]
        page_numbers = [i + 1 for i in keep if i < len(page_numbers)]
        from core.preprocessor import PAGE_BREAK, _fix_cross_page_decimals
        doc_text = _fix_cross_page_decimals(PAGE_BREAK.join(doc_text_pages))
    # Where each extracted page's text came from, by FILE page. Empty when the
    # preprocessor recorded none (an image upload), and slot extraction then
    # keeps its whole-document floor.
    all_origins = list(getattr(doc, "page_origins", []) or [])
    page_origins = ({n: all_origins[n - 1] for n in page_numbers}
                    if all_origins and all(n <= len(all_origins)
                                           for n in page_numbers) else {})

    # I10 — a page whose text layer had to be un-shredded. FILE page numbers,
    # so a split document still names the page the reader can turn to.
    shredded = list(getattr(doc, "shredded_pages", []) or [])
    # Checks the READER could not perform, as distinct from checks that came
    # back clean. See engine/text_layer.py's seam and
    # docs/OCR-READER-SEAM-DESIGN.md §8.
    unchecked_overprint = list(getattr(doc, "unchecked_overprint_pages", []) or [])
    unchecked_shred = list(getattr(doc, "unchecked_shred_pages", []) or [])

    ftype = (doc.file_type if getattr(doc, "file_type", "") == "image"
             else ("digital_pdf" if getattr(doc, "has_meaningful_text", False) else "scanned_pdf"))
    _log("ROUTE", f"{doc_ref(file_path)}: file_type={ftype} pages={len(page_images)} "
                  f"text_len={len(doc_text)}")

    # The binding map is gone with the paths that consumed it: routing is now
    # arithmetic on the template's stored shape, and slot extraction addresses
    # cells directly. Kept as None for the no-template path's signature.
    binding_map = None

    ctx = dict(orchestrator=orchestrator, file_path=file_path, template_data=template_data,
               binding_map=binding_map, page_images=page_images, doc_text=doc_text,
               doc_text_pages=doc_text_pages, file_type=ftype,
               default_doc_type=default_doc_type, start=start,
               page_lines=doc_page_lines, page_origins=page_origins or None,
               page_numbers=page_numbers,
               # Run A, A3 — the source inventory's facts the page words
               # alone do not carry: filled form fields, unreadable scans.
               widget_values=dict(getattr(doc, "widget_values", {}) or {}),
               # Run B, B1 — each filled widget with its printed label.
               form_fields=dict(getattr(doc, "form_fields", {}) or {}),
               unreadable={"ocr_failed": list(getattr(doc, "ocr_failed_pages", []) or []),
                           "ocr_zero": list(getattr(doc, "ocr_zero_word_pages", []) or [])})

    def _note_shredded(results):
        """Say it on the RESULT, not only in the log (I10).

        A shredded page is the shape that produced round 2's run 12: a BoA
        statement of ~130 transactions came back as two rows that summed
        correctly, because only 3 of those lines survived into the prompt. The
        rows are recovered now, but a page that needed this much repair is one
        a person should look at, and a log line nobody reads is not a warning.

        ⚠ Deliberately NOT a scanned-page warning. See the note in
        `core/preprocessor.py`: a thin OCR text layer scores 1.00 and says
        nothing here.
        """
        # Run D, D3: exactly which rotated decoration was removed from which
        # FILE page before reading — information, not a review reason.
        removed = {str(p): list(w) for p, w in
                   (getattr(doc, "watermark_removed", {}) or {}).items()
                   if p in set(page_numbers)}
        if removed:
            for r in results or []:
                ed = getattr(r, "extracted_data", None)
                if isinstance(ed, dict):
                    ed.setdefault("validation", {})["watermark_removed"] = dict(removed)
        if not shredded:
            return results
        pages = ", ".join(str(n) for n in shredded)
        for r in results or []:
            ed = getattr(r, "extracted_data", None)
            if not isinstance(ed, dict):
                continue
            ed.setdefault("validation_notes", []).append(
                f"page {pages}: the text layer was SHREDDED — several texts "
                f"are set at different font sizes over the same lines and "
                f"their characters interleave. They have been separated and "
                f"the page re-read, but check this page against the original. "
                f"(This check does not detect scanned pages or thin OCR "
                f"text layers.)")
            ed["needs_review"] = True
            ed.setdefault("validation", {})["shredded_pages"] = list(shredded)
        return results

    def _note_unchecked(results):
        """Say which checks the READER could not perform (reader seam, §8).

        A check that did not run is not a check that passed. `shredded_pages`
        is populated when something was found and repaired; these are populated
        when something was never looked at, so the note has to say so in as
        many words rather than borrowing the same phrasing.

        ⚠ DELIBERATELY DOES NOT SET `needs_review`. `shredded_pages` sets it
        because a shredded page is one a person should check. Whether "this
        reader could not run one of the checks" deserves the same treatment
        depends on how many documents arrive that way, and we have never seen a
        client document — if most of them are scans, setting it on every one
        makes the flag mean nothing, which is how the coverage indicator failed.
        Deferred at docs/OCR-READER-SEAM-DESIGN.md §10.4.
        """
        if not unchecked_overprint and not unchecked_shred:
            return results
        for r in results or []:
            ed = getattr(r, "extracted_data", None)
            if not isinstance(ed, dict):
                continue
            v = ed.setdefault("validation", {})
            if unchecked_overprint:
                pages = ", ".join(str(n) for n in unchecked_overprint)
                ed.setdefault("validation_notes", []).append(
                    f"page {pages}: overprint detection was NOT PERFORMED — "
                    f"the reader used for this document cannot supply "
                    f"character geometry. This does not mean the page is "
                    f"clean; it means the check did not run.")
                v["unchecked_overprint_pages"] = list(unchecked_overprint)
            if unchecked_shred:
                pages = ", ".join(str(n) for n in unchecked_shred)
                ed.setdefault("validation_notes", []).append(
                    f"page {pages}: the shredded-text-layer check was NOT "
                    f"PERFORMED — the reader used for this document cannot "
                    f"read the same page both with and without font size, and "
                    f"that comparison is the check. This does not mean the "
                    f"page is clean; it means the check did not run.")
                v["unchecked_shred_pages"] = list(unchecked_shred)
        return results

    ocr_records = list(getattr(doc, "ocr_pages", []) or [])
    ocr_failed = list(getattr(doc, "ocr_failed_pages", []) or [])
    ocr_zero = list(getattr(doc, "ocr_zero_word_pages", []) or [])
    thin_pages = {e["page"]: dict(e) for e in
                  (getattr(doc, "thin_text_pages", []) or [])}

    def _note_ocr(results):
        """What OCR did, on the RESULT, in FILE pages (Gate 2).

        These lists used to stop at the preprocessor, so a stored result could
        not say which pages a machine read, how they were straightened, or
        that a page yielded nothing. Each result reports only the pages it was
        extracted from — a page left out by `selected_pages`, or belonging to
        another document in the file, is not this result's to report.

        A page OCR read ZERO words from, or could not read at all, is a named
        failure and sends the document for review: a blank scan is not a
        successful reading.

        GATE 2c. A page read by selective OCR carries `selective_ocr` (cover,
        word counts, ratio) on its `ocr_pages` entry AND its page gate. A page
        that qualified but OCR could not read stayed native — not silently:
        `thin_text_layer` on every value read from it (and on a value nothing
        places, as the page floor does), `validation.thin_text_layer_pages`,
        its page gate, a flag, and review.
        """
        from slot_extractor import THIN_TEXT_LAYER
        if not page_origins:
            return results
        for r in results or []:
            ed = getattr(r, "extracted_data", None)
            if not isinstance(ed, dict):
                continue
            v = ed.setdefault("validation", {})
            mine = {int(p) for p in (v.get("page_origins") or page_origins)}
            v["ocr_pages"] = [dict(e) for e in ocr_records if e["page"] in mine]
            v["ocr_failed_pages"] = [p for p in ocr_failed if p in mine]
            wrong = [p for p in getattr(doc, "distrusted_pages", []) or [] if p in mine]
            if wrong:                                  # RUN T16
                ed["distrusted_pages"] = wrong
                ed.setdefault("validation_notes", []).append(
                    f"page {', '.join(map(str, wrong))}: a hidden or wrong text layer lies under "
                    f"the picture of the page; the page was read from the picture instead")
            v["ocr_zero_word_pages"] = [p for p in ocr_zero if p in mine]
            gates = v.get("page_gates") or {}
            for e in v["ocr_pages"]:
                if "selective_ocr" in e and e["page"] in gates:
                    gates[e["page"]]["selective_ocr"] = dict(e["selective_ocr"])
            thin = sorted(p for p in thin_pages if p in mine)
            v["thin_text_layer_pages"] = thin
            for n in thin:
                if n in gates:
                    gates[n]["thin_text_layer"] = dict(thin_pages[n])
                e = thin_pages[n]
                v.setdefault("flagged_fields", []).append({
                    "ref": f"page {n}", "value": "",
                    "reason": (f"thin_text_layer: an image covers page {n} "
                               f"({e['image_cover']:.2f}) and its text layer "
                               f"holds {e['native_words']} word(s); OCR "
                               f"{'failed' if e['ocr'] == 'failed' else 'read zero words'}, "
                               f"so how much of the page the text layer "
                               f"carries is unknown")})
            if thin:
                def on_thin(page):
                    return page in thin if page is not None else True
                for p in (ed.get("field_provenance") or {}).values():
                    if on_thin(p.get("page")):
                        rs = p.setdefault("review_reasons", [])
                        if THIN_TEXT_LAYER not in rs:
                            rs.append(THIN_TEXT_LAYER)
                        p["review_required"] = True
                for key, rows in ed.items():
                    if key.endswith("_rows") and isinstance(rows, list):
                        for row in rows:
                            if isinstance(row, dict) and on_thin(row.get("_page")):
                                rs = row.setdefault("_review_reasons", [])
                                if THIN_TEXT_LAYER not in rs:
                                    rs.append(THIN_TEXT_LAYER)
                                row["_review_required"] = True
                ed.setdefault("validation_notes", []).append(
                    f"page {', '.join(map(str, thin))}: an image covers the "
                    f"page and OCR could not read it to compare with its text "
                    f"layer — the text layer may carry only part of the page. "
                    f"Check this page against the original.")
                ed["needs_review"] = True
            for key, what in (("ocr_zero_word_pages",
                               "OCR read zero words from it — blank or "
                               "unreadable; nothing was extracted from it"),
                              ("ocr_failed_pages",
                               "it has no text layer and could not be OCR'd")):
                if v[key]:
                    ed.setdefault("validation_notes", []).append(
                        f"page {', '.join(map(str, v[key]))}: {what}. Check "
                        f"this page against the original.")
                    ed["needs_review"] = True
        return results

    def _note_bands(results, texts):
        """FAIL CLOSED on a record that may hold several cheques (Gate 4b).

        A record carrying a readable MICR band and, besides it, another band —
        readable, or shaped like one but unreadable — is a record whose cheque
        count the engine could not establish. It is kept as ONE record, never
        split on a guess and never dropped, and every value in it says why it
        needs review: `possible_multiple_documents`.
        """
        import segmenters
        seen = next((s.multiple_in_record(texts)
                     for s in segmenters.for_family(default_doc_type)
                     if s.multiple_in_record(texts)), None)
        if not seen:
            return results
        total, readable = seen["micr_bands"], seen["readable"]
        return _mark_possible_multiple(
            results, {"micr_bands": total, "readable": readable},
            f"{total} MICR band(s) in this record ({readable} readable) — "
            f"it may hold more than one cheque, and how many could not be "
            f"established, so it was kept as ONE record. Check it against "
            f"the original.")

    def _mark_possible_multiple(results, info, note):
        """Every value of the record says `possible_multiple_documents`, the
        record goes to review, and `validation` says what was seen. Shared by
        the cheque-band check above and the generic splitter (Part 3.3)."""
        from slot_extractor import POSSIBLE_MULTIPLE
        for r in results or []:
            ed = getattr(r, "extracted_data", None)
            if not isinstance(ed, dict):
                continue
            for p in (ed.get("field_provenance") or {}).values():
                reasons = p.setdefault("review_reasons", [])
                if POSSIBLE_MULTIPLE not in reasons:
                    reasons.append(POSSIBLE_MULTIPLE)
                p["review_required"] = True
            for key, rows in ed.items():
                if key.endswith("_rows") and isinstance(rows, list):
                    for row in rows:
                        if isinstance(row, dict):
                            reasons = row.setdefault("_review_reasons", [])
                            if POSSIBLE_MULTIPLE not in reasons:
                                reasons.append(POSSIBLE_MULTIPLE)
                            row["_review_required"] = True
            prior = ed.setdefault("validation", {}).get("possible_multiple_documents")
            ed["validation"]["possible_multiple_documents"] = (
                {**prior, **info} if isinstance(prior, dict) else dict(info))
            ed.setdefault("validation_notes", []).append(note)
            ed["needs_review"] = True
        return results

    def _note_marks(results, texts, numbers, images, origins):
        """Stamps (VOID, PAID, …) and painted-over or unreadable regions,
        said on every record (engine/marks.py, Part 3.4)."""
        import marks
        for r in results or []:
            marks.apply(getattr(r, "extracted_data", None), texts, file_path,
                        numbers, images, origins)
        return results

    def _note_undecided(results, first_page, n_pages):
        """A candidate boundary inside this record that nothing could decide
        (doc_boundaries, Part 3.3): the record is kept whole and says so."""
        hits = [(i, w) for i, w in boundary_report.get("uncertain") or []
                if first_page - 1 < i < first_page - 1 + n_pages]
        if not hits:
            return results
        pages = [i + 1 for i, _w in hits]
        why = "; ".join(f"page {i + 1}: {w}" for i, w in hits)
        return _mark_possible_multiple(
            results, {"undecided_boundaries": pages},
            f"this record may hold more than one document — a new one may "
            f"begin at page(s) {', '.join(str(p) for p in pages)} ({why}), and "
            f"it could not be established, so it was kept as ONE record. "
            f"Check it against the original.")

    def _note_selection(results):
        """Selected page numbers this file does not have, said on the result.
        The pages asked for and not extracted are pages nobody has read."""
        if page_choice is not None:
            # RUN T19: which FILE pages were read and which were left out, on
            # every result (the downloads' Layout check names them). A
            # deliberate choice is information, not a reason for review.
            chosen, left, total_pages = page_choice
            for r in results or []:
                ed = getattr(r, "extracted_data", None)
                if not isinstance(ed, dict):
                    continue
                v = ed.setdefault("validation", {})
                v["selected_pages"] = list(chosen)
                v["pages_not_selected"] = list(left)
                v["file_page_count"] = int(total_pages)
                if left:
                    ed.setdefault("validation_notes", []).append(
                        pages_not_selected_text(left, total_pages))
        if not ignored_pages:
            return results
        shown = ", ".join(str(n) for n in ignored_pages)
        for r in results or []:
            ed = getattr(r, "extracted_data", None)
            if not isinstance(ed, dict):
                continue
            ed.setdefault("validation", {})["selected_pages_ignored"] = list(
                ignored_pages)
            ed.setdefault("validation_notes", []).append(
                f"selected page(s) {shown} are not pages of this file "
                f"({len(all_origins) or len(page_numbers)} page(s)) and were "
                f"not extracted")
            ed["needs_review"] = True
        return results

    # ── DOCUMENT BOUNDARIES ──
    # One file was one document, unconditionally: three invoices merged into
    # one PDF produced 13 field slots where 3 x 13 were needed, the model
    # answered for one of them, and the other two were lost with no error and
    # no note. Splitting keeps slot addressing exactly as it is — each
    # document gets the full slot set, its own grounding and its own result —
    # and the Excel writer already stacks a list of results.
    from doc_boundaries import split as _split_documents

    # SEVERAL CHEQUES ON ONE PAGE (Gate 4b, option 2). An OCR'd page whose
    # MICR bands can be told apart is cut into one REGION per cheque, and each
    # region becomes a unit of its own — its own text, lines, image crop —
    # that must start a document. A page that cannot be cut stays whole and is
    # flagged `possible_multiple_documents` by `_note_bands` below.
    units = _cheque_units(doc, doc_text_pages, doc_page_lines, page_images,
                          page_numbers, page_origins, family=default_doc_type)
    forced, regions = (), {}
    if units:
        (doc_text_pages, doc_page_lines, page_images, page_numbers, forced,
         regions) = units
    boundary_report = {}
    slices, why = _split_documents(doc_text_pages, doc_page_lines, page_images,
                                   forced=forced, family=default_doc_type,
                                   report=boundary_report)
    if len(slices) > 1:
        _log("SPLIT", f"{doc_ref(file_path)}: {len(slices)} documents in one file "
                      f"({why}) — extracting each separately")
        def one(n, texts, lines, images, first_page):
            sub = dict(ctx)
            sub["doc_text"] = "\n\n".join(texts)
            sub["doc_text_pages"] = texts
            sub["page_lines"] = lines
            sub["page_images"] = images
            numbers = page_numbers[first_page - 1:first_page - 1 + len(texts)]
            sub["page_numbers"] = numbers
            sub["page_origins"] = ({n: page_origins[n] for n in numbers
                                    if n in page_origins} or None)
            part = _note_marks(_note_undecided(_note_bands(_extract_one(
                orchestrator, file_path, template_data, sub, sub["doc_text"],
                texts, images, default_doc_type, batch_schemas), texts),
                first_page, len(texts)), texts, numbers, images,
                sub["page_origins"])
            # FILE pages, not unit indices: a page cut into regions is
            # several units with one page number.
            first, last = (numbers[0], numbers[-1]) if numbers else (first_page,
                                                                    first_page)
            span = (f"page {first}" if first == last
                    else f"pages {first}-{last}")
            region = regions.get(first_page - 1)
            if region:
                span += (f", cheque {region['index']} of {region['of']} on "
                         f"that page")
            for r in part:
                r.filename = f"{file_path.name} [{n} of {len(slices)}]"
                ed = getattr(r, "extracted_data", None)
                if isinstance(ed, dict):
                    ed["document_index"] = n
                    ed["document_count"] = len(slices)
                    ed["source_pages"] = [first, last]
                    if region:
                        ed.setdefault("validation", {})["source_region"] = \
                            dict(region)
                    ed.setdefault("validation_notes", []).append(
                        f"document {n} of {len(slices)} in "
                        f"{file_path.name} ({span})")
            return part
        # RUN T9 (stage 2.3): the documents of one file are read at once
        # (INFER_CONCURRENCY), each in a copy of this context; results in
        # page order
        import contextvars
        from concurrent.futures import ThreadPoolExecutor
        import llm_contract as _LC
        _ic = _LC.setting("INFER_CONCURRENCY", None)
        conc = max(1, int((_ic if _ic is not None else
                           _LC.setting("DOCUMENT_CONCURRENCY", 3)) or 1))
        if conc > 1:
            with ThreadPoolExecutor(max_workers=min(conc, len(slices)),
                                    thread_name_prefix="docagent-doc") as pool:
                futs = [pool.submit(contextvars.copy_context().run, one, n, *sl)
                        for n, sl in enumerate(slices, 1)]
                parts = [f.result() for f in futs]
        else:
            parts = [one(n, *sl) for n, sl in enumerate(slices, 1)]
        results = [r for part in parts for r in part]
        import arithmetic_check as _AC
        return _count_flags(_AC.apply(_note_selection(_note_ocr(_note_unchecked(
            _note_shredded(results))))))

    import arithmetic_check as _AC
    return _count_flags(_AC.apply(_note_selection(_note_ocr(_note_unchecked(_note_shredded(
        _note_marks(_note_undecided(_note_bands(_extract_one(
            orchestrator, file_path, template_data, ctx, doc_text, doc_text_pages,
            page_images, default_doc_type, batch_schemas), doc_text_pages),
            1, len(doc_text_pages)), doc_text_pages, page_numbers, page_images,
            page_origins)))))))


def _count_flags(results):
    """`validation.flagged_count` is the length of `validation.flagged_fields`,
    on every record, whatever added an entry after slot extraction counted
    them. A count that disagrees with the list it counts is a second answer
    to one question."""
    for r in results or []:
        v = (getattr(r, "extracted_data", None) or {}).get("validation")             if isinstance(getattr(r, "extracted_data", None), dict) else None
        if isinstance(v, dict) and "flagged_fields" in v:
            v["flagged_count"] = len(v["flagged_fields"])
        # Run A, A4: the stored state is decided LAST, after every pass that
        # can add a review reason (stamps, OCR notes, possible-multiple), by
        # the same function the API and the export use.
        ed = getattr(r, "extracted_data", None)
        if isinstance(ed, dict) and ed.get("document_state") not in (None, "FAILED"):
            try:
                from app.core.review import document_state
                ed["document_state"] = document_state(ed)
            except Exception:
                pass
    return results


def _cheque_units(doc, texts, lines, images, numbers, origins, family=None):
    """Pages cut into cheque regions, as units — or None when no page is cut.

    Only OCR pages are cut: their straightened image is the frame their word
    boxes are in, so a region's crop is exactly what its words were read
    from. Returns (texts, lines, images, page_numbers, forced unit indices,
    {unit index: region report}).
    """
    import segmenters
    from core.preprocessor import _image_to_base64, _optimize_image
    cutters = [s for s in segmenters.for_family(family)
               if type(s).cut_page is not segmenters.Segmenter.cut_page]
    ocr_images = getattr(doc, "ocr_images", {}) or {}
    out_t, out_l, out_i, out_n, forced, report = [], [], [], [], [], {}
    cut_any = False
    for k, n in enumerate(numbers):
        page_lines = lines[k] if k < len(lines) else []
        image = images[k] if k < len(images) else None
        regions, why = (None, "")
        if (origins or {}).get(n) == "ocr" and n in ocr_images and page_lines \
                and cutters:
            regions, why = cutters[0].cut_page(page_lines)
            if regions is None and why and not why.startswith(("0 ", "1 ")):
                _log("REGION", f"page {n}: NOT cut into cheques — {why}; "
                               f"kept as one record")
        if not regions:
            out_t.append(texts[k] if k < len(texts) else "")
            out_l.append(page_lines)
            if image is not None:
                out_i.append(image)
            out_n.append(n)
            continue
        cut_any = True
        straight, dpi = ocr_images[n]
        scale = float(dpi) / 72.0          # word boxes are points; crop is pixels
        _log("REGION", f"page {n}: {len(regions)} cheques on one page — one "
                       f"record each")
        for j, reg in enumerate(regions, 1):
            x0, top, x1, bottom = reg["box"]
            pad = 12.0
            box = (max(0, int((x0 - pad) * scale)), max(0, int((top - pad) * scale)),
                   min(straight.width, int((x1 + pad) * scale)),
                   min(straight.height, int((bottom + pad) * scale)))
            forced.append(len(out_t))      # every region opens a document
            report[len(out_t)] = {"page": n, "index": j, "of": len(regions),
                                  "box_pt": [round(v, 1) for v in reg["box"]],
                                  "frame": "straightened page image, points "
                                           "from its top-left"}
            out_t.append(reg["text"])
            out_l.append(reg["lines"])
            out_i.append(_image_to_base64(_optimize_image(
                straight.crop(box).convert("RGB"))))
            out_n.append(n)
    if not cut_any:
        return None
    if len(out_i) != len(out_t):
        out_i = []                          # never let images and texts drift
    return out_t, out_l, out_i, out_n, forced, report


def _extract_one(orchestrator, file_path, template_data, ctx, doc_text,
                 doc_text_pages, page_images, default_doc_type, batch_schemas):
    """One DOCUMENT — infer a template if there is none, route, extract.

    Split out of `run_extraction` so a file holding several documents can run
    it once per document. Everything in here is exactly what a single-document
    file always did; the only thing that changed is how many times it happens.
    """
    from cancellation import checkpoint
    checkpoint()      # a cancelled job stops before the next document's model call
    import llm_contract as C
    # Every model attempt for THIS document — inference, a reused schema's
    # trial and the extraction itself — lands in one list, stored on the
    # result as `diagnostics.attempts` (Run A, A0).
    with C.collect_attempts(fresh=True):
        return _extract_one_inner(orchestrator, file_path, template_data, ctx,
                                  doc_text, doc_text_pages, page_images,
                                  default_doc_type, batch_schemas)


def _extract_one_inner(orchestrator, file_path, template_data, ctx, doc_text,
                       doc_text_pages, page_images, default_doc_type,
                       batch_schemas):
    # ── NO TEMPLATE (Phase 3) — infer one, then take the SAME path ──
    # An empty grid (no labels, no headers) gives extraction nothing to anchor
    # to and is treated exactly like no template at all.
    if template_data and template_data.get("mode", "layout") == "layout":
        tpl_cells = (template_data.get("layout") or {}).get("cells") or {}
        if not any(isinstance(cd, dict) and str(cd.get("value") or "").strip()
                   for cd in tpl_cells.values()):
            _log("ROUTE", f"{doc_ref(file_path)}: EMPTY TEMPLATE (0 labelled cells) "
                          f"-> treated as no template")
            template_data = None
            ctx["template_data"] = None

    if not template_data:
        # RUN T9 (stage 2.1): NO cross-document schema reuse. Every document
        # is inferred on its own, from its own pages: a reused schema handed a
        # sterling statement the column names of a dollar statement inferred
        # earlier in the job (staging job 195). `batch_schemas` is accepted
        # and ignored.
        with TM.stage("inference"):
            template_data = _infer_template_data(orchestrator, file_path,
                                                 doc_text_pages, page_images,
                                                 ctx.get("page_lines"))
        if template_data is None:
            from app.api.routes.extract import _fail
            import shape_inference as _SI
            why = getattr(_SI.FAILURE, "reason", "") or ""
            _SI.FAILURE.reason = ""
            import llm_contract as _C
            if why in _C.SERVICE_DOWN:
                return [_fail(file_path.name, _C.SERVICE_DOWN[why])]
            return [_fail(file_path.name,
                          "Could not work out this document's structure"
                          + (f" (the model's answer: {why})" if why else "")
                          + ". Select a template and try again.")]
        template_data = _with_label_provenance(template_data,
                                               ctx.get("page_lines"))
        ctx["template_data"] = template_data
        default_doc_type = template_data.get("doc_type", default_doc_type)
        ctx["default_doc_type"] = default_doc_type

    # ── PATH SELECTION BY ARITHMETIC (Phase 2b) ──
    # How many columns does this template need, and can the path serve that
    # many? Replaces matching the user's column headers against 16 hardcoded
    # English words, which silently misrouted any template headed "2024",
    # "USD", "Q4", a currency symbol, a non-English word, or nothing.
    from template_shape import choose_path, compute_shape

    shape = (template_data or {}).get("shape")
    if not shape:
        shape = compute_shape(template_data.get("layout") or {},
                              log=lambda m: _log("SHAPE", m))
    decision = choose_path(shape, default_doc_type, _SLOT_DOC_TYPES)

    if decision.get("error"):
        # No path fits. Fail the document loudly with a message that says what
        # to change — never a blank or partial sheet with no explanation.
        _log("ROUTE", f"{doc_ref(file_path)}: CANNOT EXTRACT — {decision['error']}")
        from app.api.routes.extract import _fail
        return [_fail(file_path.name, decision["error"])]

    path = decision["path"]
    _log("ROUTE", f"{doc_ref(file_path)}: needs {decision['required_columns']} column(s) "
                  f"-> {path} path ({decision['reason']})")

    from slot_extractor import run_slot_extraction
    with TM.stage("extraction"):
        return run_slot_extraction(**ctx)


