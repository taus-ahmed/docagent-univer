"""The background job thread: per-file extraction, post-processing, persistence, cancellation.

Moved verbatim from app/api/routes/extract.py (round 13); extract.py re-exports every name.
"""

import app.services.paths  # noqa: F401  (engine on sys.path)
from cancellation import Cancelled
from scan_worker import ScanLost
from app.models import DocumentResult
from typing import Optional
from pathlib import Path
from app.core.confidence import UNVERIFIED
from app.services.vision_prompts import _build_vision_prompt
from app.services.result_processing import _fail
from app.services.template_parsing import _get_unguided_prompt
from app.services.uploads import _is_image_file
from app.services.result_processing import _job_error_message
from app.services.uploads import _load_image_as_png_bytes
from app.services.result_processing import _process_vision_result
from datetime import datetime
from log_safety import doc_ref
from log_safety import exc_brief
from app.core.storage import get_storage
import json
from log_safety import print_safe_traceback
import re
from app.config import settings
import sys
import time
from cancellation import watching
# --imports-end--


_FAILURE_KIND_TEXT = {      # llm_contract's failure kinds, in plain words
    "invalid_json": "the model's answer could not be read (not valid JSON)",
    "empty": "the model returned an empty answer",
    "no_candidate": "the model returned no answer",
    "max_tokens": "the model's answer was cut off (output limit reached)",
    "transient": "the model service did not answer (timeout or a temporary error)",
    "quota_exhausted": "the model service refused the request (quota exhausted)",
    "auth": "the model service refused the request (authentication)",
    "invalid_request": "the model service refused the request (invalid request)",
    "model_not_found": "the configured model was not found",
    "blocked": "the model service blocked the request (policy)",
    "exception": "the model call raised an error",
    "cap": "a call limit was reached",
}


#: the old blended rate, used ONLY when a result carries no per-call counters
#: (a legacy path), and said so in the log as "blended estimate"
_BLENDED_USD_PER_M = 0.15


def doc_cost_of(extracted, result, doc_tokens) -> dict:
    """A document's real cost (Run T1, 1b): every attempt it made -
    inference, extraction, retries, sized pieces, the options' calls -
    priced per model, input and output separately, thinking as output
    (`llm_contract.cost_breakdown`). `basis` says how it was computed."""
    import llm_contract as C
    diag = (extracted or {}).get("diagnostics") or {}
    attempts = list(diag.get("attempts") or []) + list(diag.get("option_attempts") or [])         + list(diag.get("structure_attempts") or [])
    if not attempts and result is not None and getattr(result, "extraction_response", None):
        attempts = list(getattr(result.extraction_response, "attempts", None) or [])
    if attempts:
        b = C.cost_breakdown(attempts)
        b["basis"] = "per-model rates"
        return b
    usd = round((doc_tokens or 0) / 1_000_000 * _BLENDED_USD_PER_M, 6)
    return {"usd": usd, "calls": 0, "priced_calls": 0, "unpriced_calls": 0,
            "input_tokens": 0, "output_tokens": 0, "thinking_tokens": 0,
            "by_model": {}, "basis": "blended estimate: no per-call counters"}


def _merge_cost(total: dict, b: dict) -> None:
    for k in ("usd", "calls", "priced_calls", "unpriced_calls", "input_tokens",
              "output_tokens", "thinking_tokens"):
        total[k] = round(total.get(k, 0) + (b.get(k) or 0), 6) if k == "usd" \
            else total.get(k, 0) + (b.get(k) or 0)
    for m, v in (b.get("by_model") or {}).items():
        t = total.setdefault("by_model", {}).setdefault(
            m, {"calls": 0, "input_tokens": 0, "output_tokens": 0,
                "thinking_tokens": 0, "usd": 0.0})
        for k in t:
            t[k] = round(t[k] + v.get(k, 0), 6) if k == "usd" else t[k] + v.get(k, 0)


def failure_reason_text(result) -> str:
    """Run Q, Q12: why a document failed, from the engine's own failure kind
    and state - never from document content. Always non-empty."""
    ed = getattr(result, "extracted_data", None) or {}
    kind = str(ed.get("failure_kind") or "").strip()
    resp = getattr(result, "extraction_response", None)
    kind = kind or str(getattr(resp, "error_kind", "") or "").strip()
    why = _FAILURE_KIND_TEXT.get(kind.lower(), "")
    # Run R, R4: the engine's account of its own attempts says more than the
    # kind ("refused this template's answer format (HTTP 400); ... timed out
    # after 120 s, twice") and, like the kind, holds no document content
    story = str(ed.get("failure_reason") or "").strip()
    if story:
        why = story
    if not why and kind:
        why = f"failure kind {kind!r}"
    return ("Extraction failed: " + (why or "no reason was returned by the engine")
            + ". Try again; if it fails again, report the job number.")


def _extract_with_template(orchestrator, file_path: Path, template_data: dict,
                            selected_pages: Optional[list] = None,
                            batch_schemas: Optional[dict] = None):
    """
    Vision-First extraction engine - safety-wrapped version.
    All errors are caught and returned as failed DocumentResult objects
    so the job always completes with meaningful error messages.

    `batch_schemas` is the per-job dict that lets no-template documents of the
    same kind share one inferred schema. See engine/extractor.py.
    """
    try:
        return _extract_with_template_inner(orchestrator, file_path, template_data,
                                            selected_pages=selected_pages,
                                            batch_schemas=batch_schemas)
    except Exception as e:
        print(f"[EXTRACT] FATAL {doc_ref(file_path)}: {exc_brief(e)}", flush=True)
        print_safe_traceback()
        r = _fail(file_path.name, f"Fatal extraction error: {str(e)[:200]}")
        r.processing_time_ms = 0
        return [r]


def _extract_image_with_template(orchestrator, file_path: Path,
                                  template_data: Optional[dict]) -> list:
    """
    Extract from a single image file (JPG/PNG/WEBP/TIFF/BMP).
    Sends the image directly to Gemini Vision — no pdfplumber layer.

    Every value here is UNVERIFIED, and that is the honest word for it: an
    image has no text layer, so no span can be checked against anything and
    no grounding runs at all. These cells were reported as "medium" before
    Phase 8, which implied a measurement had been made and had come out
    middling. Nothing was measured. Always sets needs_review=True.
    """
    import base64 as _b64
    import time as t

    start = t.time()
    doc_type = (template_data or {}).get("doc_type", "other")

    try:
        image_data = _load_image_as_png_bytes(file_path)
        image_b64  = _b64.b64encode(image_data).decode("utf-8")

        if template_data:
            system_instruction, prompt = _build_vision_prompt(template_data, "")
        else:
            system_instruction = _get_unguided_prompt()
            prompt = (
                "Extract every key data field visible in this document image.\n"
                "Return ONLY JSON:\n"
                '{"document_type": "...", "overall_confidence": "unverified", '
                '"extracted_fields": {"field_name": "value"}, "table_rows": []}'
            )

        from extractor import extraction_temperature
        extraction = orchestrator.llm.extract(
            image_b64=image_b64,
            prompt=prompt,
            system_instruction=system_instruction,
            temperature=extraction_temperature(),    # overnight A6
        )
        elapsed = (t.time() - start) * 1000

        if not extraction.success or not extraction.parsed_json:
            r = _fail(file_path.name,
                      f"Image extraction failed: {extraction.error}")
            r.processing_time_ms = elapsed
            return [r]

        raw = extraction.parsed_json

        if template_data:
            result = _process_vision_result(
                raw, template_data, file_path.name, doc_type,
                elapsed, extraction,
                "",          # no doc_text — image has no text layer
                "image upload", 0,
            )
        else:
            from orchestrator import DocumentExtractionResult
            result = DocumentExtractionResult(filename=file_path.name)
            result.document_type = raw.get("document_type", doc_type)
            result.extracted_data = {
                "document_type":    raw.get("document_type", doc_type),
                "overall_confidence": UNVERIFIED,
                "extraction_method": "image_upload",
                "extracted_data": {
                    k: {"value": str(v) if v is not None else "", "confidence": UNVERIFIED}
                    for k, v in raw.get("extracted_fields", {}).items()
                },
                "table_rows": raw.get("table_rows", []),
                "validation": {
                    "flagged_count": 1,
                    "flagged_fields": [],
                    "confidence_map": {},
                    "alignment_misaligned": False,
                    "alignment_warning": "",
                },
            }
            result.extraction_response = extraction
            result.processing_time_ms  = elapsed
            result.success             = True

        # UNVERIFIED + needs_review for ALL image uploads. No text layer exists,
        # so nothing was checked — see the docstring.
        if result.success and result.extracted_data:
            result.extracted_data["overall_confidence"] = UNVERIFIED
            result.extracted_data["image_upload"] = True
            inner = result.extracted_data.get("extracted_data", {})
            for key in inner:
                if isinstance(inner[key], dict):
                    inner[key]["confidence"] = UNVERIFIED
            # Inject a validation flag so _run_extraction_sync sets needs_review=True
            val = result.extracted_data.setdefault("validation", {})
            val["flagged_count"] = max(1, val.get("flagged_count", 0))
            # `reason`, not `issue`: one key name across every producer, which
            # is what the review panel reads. Spelling it `issue` here made
            # this flag render as a blank row.
            val.setdefault("flagged_fields", []).append({
                "ref": "image_upload",
                "value": "",
                "reason": (
                    "Image upload — no text layer, so no value could be "
                    "verified against the document; please check manually"
                ),
            })

        print(
            f"[IMAGE] {doc_ref(file_path)}: extracted "
            f"{len(result.extracted_data.get('extracted_data', {}))} fields",
            flush=True,
        )
        return [result]

    except Exception as e:
        print(f"[IMAGE] Error {doc_ref(file_path)}: {exc_brief(e)}", flush=True)
        print_safe_traceback()
        r = _fail(file_path.name, str(e))
        r.processing_time_ms = (t.time() - start) * 1000
        return [r]


def _extract_with_template_inner(orchestrator, file_path: Path, template_data: dict,
                                  selected_pages: Optional[list] = None,
                                  batch_schemas: Optional[dict] = None):
    """Run the extraction engine. One pipeline, no flag, no fallback.

    Phase 2d: `USE_NEW_EXTRACTOR` and the legacy inline pipeline are gone. The
    flag guarded a bare `except Exception` that caught ANY error from the
    engine — including a bug just introduced — logged one stdout line, and
    silently completed the request on a different engine that produced a
    differently-shaped result and therefore a different spreadsheet. Nothing in
    the database or the API recorded which engine had run. A failure is now a
    failure, and it is visible.
    """
    from extractor import run_extraction
    return run_extraction(orchestrator, file_path, template_data,
                          selected_pages=selected_pages,
                          batch_schemas=batch_schemas)


def _post_categorize(extracted: dict, orchestrator, doc_type: str,
                     template_rules=None, firm_rules=None) -> dict:
    """Categorize every table's rows (engine/categorize.py, Part A2): the
    template's rules, then the firm's, then generic defaults; the model only
    for rows no rule decided. Stored in `extracted["categories"]` — never
    written into a row, because a category is the engine's opinion about a
    row and not something the document printed."""
    from categorize import categorize_rows, model_categorizer
    model = model_categorizer(orchestrator) if getattr(orchestrator, "llm", None) else None
    out = {}
    for key, rows in list(extracted.items()):
        if not (isinstance(rows, list) and (key == "table_rows" or key.endswith("_rows"))):
            continue
        if not rows:
            continue
        name = "table" if key == "table_rows" else key[:-len("_rows")]
        try:
            out[name] = categorize_rows(rows, template_rules, firm_rules, model=model)
        except Exception as e:
            print(f"[OPTIONS] categorize failed: {exc_brief(e)}", flush=True)
            extracted.setdefault("validation_notes", []).append(
                "categorization could not run for one table; its rows are not categorized")
    if out:
        extracted["categories"] = out
        n = sum(len(v) for v in out.values())
        open_ = sum(1 for v in out.values() for e in v if e["reasons"] or e["by"] == "model")
        print(f"[OPTIONS] categorized {n} row(s), {open_} need review", flush=True)
    return extracted


def _grant_option_call(session, job) -> bool:
    """One more model call for an option (Part A4): within the per-job cap
    (OPTION_MAX_CALLS_PER_JOB) and the firm's monthly limit, where each such
    call counts as one page (core/usage.py). Granted = counted."""
    from app.core.usage import PAGES_MARK, page_limit, pages_used
    used = int(job.marks().get("option_calls") or 0)
    if used >= int(getattr(settings, "OPTION_MAX_CALLS_PER_JOB", 20) or 0):
        return False
    limit, _src = page_limit(session, job.client_id)
    if limit and pages_used(session, job.client_id) + 1 > limit:
        return False
    job.set_mark("option_calls", used + 1)
    job.set_mark(PAGES_MARK, int(job.marks().get(PAGES_MARK) or 0) + 1)
    try:
        session.commit()
    except Exception:
        session.rollback()
        return False
    return True


def _firm_categories(schema_path):
    """`categories:` (a rule list) from the firm's schema YAML, or None."""
    try:
        import yaml
        with open(schema_path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        rules = data.get("categories") if isinstance(data, dict) else None
        return rules if isinstance(rules, list) else None
    except Exception:
        return None


def _post_summarize(extracted: dict, orchestrator, doc_type: str,
                     narrative: bool = False, allow_call=None) -> dict:
    """A summary that cannot invent numbers (engine/summary.py, Part A4).

    Always: facts computed from the extracted values and a plain summary built
    from them alone. Only with `narrative` AND `allow_call()` granting one more
    model call (the per-job cap and the firm's monthly limit): prose written by
    the model from those facts, kept only if every number, date and name in it
    exists in the facts — otherwise discarded, with a notice. Prompts and
    answers are never logged; only counts."""
    from summary import LABEL, deterministic_text, facts, narrative_prompt, verify_narrative
    try:
        f = facts(extracted)
    except Exception as e:
        print(f"[OPTIONS] summary failed: {exc_brief(e)}", flush=True)
        return extracted
    out = {"facts": f, "text": deterministic_text(f), "narrative": None,
           "notice": None, "label": LABEL}
    if narrative:
        if allow_call is not None and not allow_call():
            out["notice"] = ("the written summary was not generated: this job or this "
                             "firm reached its model-call limit")
        else:
            try:
                r = orchestrator.llm.extract(text=json.dumps(f)[:4000],
                                             prompt=narrative_prompt(f))
                prose = (r.parsed_json or {}).get("summary") if r.success else None
            except Exception as e:
                print(f"[OPTIONS] summary call failed: {exc_brief(e)}", flush=True)
                prose = None
            if not prose:
                out["notice"] = "the written summary could not be generated; this one is built from the data"
            else:
                ok, problems = verify_narrative(prose, f)
                if ok:
                    out["narrative"] = prose
                else:
                    out["notice"] = ("the written summary was discarded because it mentioned "
                                     f"{len(problems)} thing(s) not in the data; this one is "
                                     "built from the data alone")
                print(f"[OPTIONS] summary narrative {'kept' if ok else 'discarded'} "
                      f"({len(problems)} unsupported item(s))", flush=True)
    extracted["summary"] = out
    return extracted


def _post_anomaly(extracted: dict, orchestrator, doc_type: str) -> dict:
    """Anomalies by RULES, with evidence (engine/anomalies.py, Part A3): no
    model call. Each states its rule, rows and numbers; none changes a level.
    The model pass this replaces returned unexplained sentences."""
    from anomalies import detect
    try:
        extracted["anomalies"] = detect(extracted)
        print(f"[OPTIONS] anomalies: {len(extracted['anomalies'])} found", flush=True)
    except Exception as e:
        print(f"[OPTIONS] anomaly failed: {exc_brief(e)}", flush=True)
        extracted["anomalies"] = []
        extracted.setdefault("validation_notes", []).append(
            "anomaly detection could not run for this document")
    return extracted


_FINANCIAL_CRITICAL_TYPES = frozenset({
    "balance_sheet", "income_statement", "payslip", "sales_invoice",
})


def _cross_validate_section_totals(extracted_data: dict, doc_type: str) -> Optional[str]:
    """
    H2: For balance sheets and income statements, cross-check whether the sum of
    line-item amounts roughly matches any declared section total.
    Returns a human-readable warning string if a mismatch > 1% is found, else None.
    """
    if doc_type not in ("balance_sheet", "income_statement"):
        return None

    table_rows = extracted_data.get("table_rows", [])
    if len(table_rows) < 2:
        return None

    inner = extracted_data.get("extracted_data", {})

    # Collect declared totals from extracted_data (form fields)
    declared_totals = {}
    for label, field in inner.items():
        label_lower = label.lower().strip()
        if label_lower.startswith("_label_"):
            continue
        if any(t in label_lower for t in ("total", "grand total", "net total")):
            raw_val = field.get("value", "") if isinstance(field, dict) else str(field)
            try:
                declared_totals[label] = abs(float(
                    re.sub(r'[,$£€₹()\s]', '', str(raw_val)).replace(")", "")
                ))
            except (ValueError, TypeError):
                pass

    if not declared_totals:
        return None

    # Sum numeric columns across table rows
    numeric_cols = set()
    for row in table_rows[:5]:
        for k, v in row.items():
            if k.startswith("_"):
                continue
            try:
                float(re.sub(r'[,$£€₹()\s]', '', str(v)))
                numeric_cols.add(k)
            except (ValueError, TypeError):
                pass

    for col in numeric_cols:
        row_sum = 0.0
        for row in table_rows:
            try:
                row_sum += abs(float(
                    re.sub(r'[,$£€₹()\s]', '', str(row.get(col, "") or ""))
                ))
            except (ValueError, TypeError):
                pass

        for label, declared in declared_totals.items():
            if declared > 0 and abs(row_sum - declared) / declared > 0.01:
                return (
                    f"H2 section-total mismatch: sum of '{col}' column = {row_sum:.2f}, "
                    f"declared '{label}' = {declared:.2f} "
                    f"(diff {abs(row_sum - declared) / declared * 100:.1f}%)"
                )
    return None


def _is_storage_key(value) -> bool:
    """A storage key, as opposed to a filesystem path.

    Jobs recorded before Phase 8 hold absolute paths; jobs after it hold keys.
    Both have to keep working, and the difference is visible: a key is
    relative, uses forward slashes, and has no drive letter.
    """
    v = str(value or "")
    if not v or v.startswith(("/", "\\", "~")) or re.match(r"^[A-Za-z]:", v):
        return False
    return "\\" not in v


def _resolve_source(storage, ref):
    """A readable path for a source document, or None if it is gone.

    Takes either a storage key (Phase 8 onward) or an absolute path (jobs
    submitted before it), so a queue drained across the upgrade still runs.
    """
    if _is_storage_key(ref):
        return storage.get_local_path(ref)
    p = Path(ref)
    return p if p.exists() else None


def _flag_batch_duplicates(session, job_id) -> int:
    """Flag possible duplicates among a job's stored records; returns how many
    records newly need review. Records are compared as stored, so a record
    split from a multi-cheque file is compared like any other."""
    from duplicates import flag_possible_duplicates
    docs = (session.query(DocumentResult)
            .filter(DocumentResult.job_id == job_id)
            .order_by(DocumentResult.id).all())
    eds = [d.get_extracted_data() for d in docs]
    usable = [(d, ed) for d, ed in zip(docs, eds) if isinstance(ed, dict) and ed]
    hit = flag_possible_duplicates([ed for _d, ed in usable],
                                   names=[d.filename for d, _ed in usable])
    newly = 0
    for k in hit:
        d, ed = usable[k]
        d.set_extracted_data(ed)
        if not d.needs_review:
            newly += 1
        d.needs_review = True
        d.validation_warnings = _flag_summary(
            (ed.get("validation") or {}).get("flagged_fields") or [])
    if hit:
        print(f"[DUPLICATES] job {job_id}: {len(hit)} record(s) flagged as "
              f"possible duplicates", flush=True)
        session.commit()
    return newly


def _flag_summary(flagged) -> str:
    """`validation.flagged_fields` rendered as one line for the results row.

    Tolerant of a bare string on purpose. The engine now emits one shape
    (`{ref, value, reason}`, built by `slot_extractor._flag`), but this
    function is on the SAVE path: the previous version indexed `f['ref']`
    unconditionally, a string entry raised TypeError, and the per-document
    handler recorded the whole document as failed. A summary line is not worth
    losing a document over, so an unexpected entry is stringified rather than
    fatal.
    """
    out = []
    for f in flagged or []:
        if isinstance(f, dict):
            ref = f.get("ref") or f.get("label") or ""
            value = f.get("value", "")
            reason = f.get("reason") or f.get("issue") or ""
            out.append(f"{ref}: {value}" + (f" ({reason})" if reason else ""))
        else:
            out.append(str(f))
    return "; ".join(out)


_MULTI_RECORD_SUFFIX_RE = re.compile(r"\s+\[\d+\s+of\s+\d+\]$")


def _result_display_name(engine_name: str, original_name: str) -> str:
    """Put an engine record suffix onto the safe, user-facing upload name."""
    match = _MULTI_RECORD_SUFFIX_RE.search(str(engine_name or ""))
    return original_name + (match.group(0) if match else "")


def _document_index(document: DocumentResult) -> int:
    """Stable sort key for one-file/many-record route responses."""
    try:
        return int(document.get_extracted_data().get("document_index", 1))
    except (AttributeError, TypeError, ValueError):
        return 1


def _value_requires_review(value) -> bool:
    """Whether any extracted field or row carries the engine review gate.

    Field metadata uses ``review_required``; table-row metadata historically
    used ``_review_required``. Walk the saved payload so either representation
    enforces the same document-level invariant without projecting away any of
    the engine's metadata.
    """
    if isinstance(value, dict):
        if (value.get("review_required") is True
                or value.get("_review_required") is True):
            return True
        return any(_value_requires_review(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return any(_value_requires_review(item) for item in value)
    return False


def _persist_failure(session_factory, job_id, ref, error) -> None:
    """Record a document that failed BEFORE it could produce a result.

    A failed document must leave a row. Counting the failure and moving on is
    exactly what hid the Phase 8 `storage` NameError: five documents failed,
    the job reported `completed`, `GET /results` returned `[]`, the export
    answered 404, and the only trace of the cause was one line on the
    container's stdout. Nobody reads a container's stdout for a job that says
    it worked.

    A row costs nothing and turns a silent total failure into a diagnosable
    one — the filename and the exception are where the user is already
    looking. `extraction_json` stays NULL, which is what every reader already
    treats as "no values", and the writers skip it rather than emitting an
    empty block.

    Written on its OWN session. The caller's session is a unit of work holding
    flushed-but-uncommitted results from earlier documents in the same batch;
    rolling it back or committing it here to record one failure would take
    those with it.
    """
    from app.models.models import DocumentResult

    s = session_factory()
    try:
        s.add(DocumentResult(
            job_id=job_id,
            filename=Path(str(ref)).name or str(ref),
            document_type="unknown",
            overall_confidence="low",
            extraction_json=None,
            validation_errors=(str(error) if type(error).__name__ == "ScanLost"
                               else f"{type(error).__name__}: {error}")[:2000],
            needs_review=True,
            latency_ms=0,
            tokens_used=0,
        ))
        s.commit()
    except Exception as e:
        s.rollback()
        print(f"[THREAD] could not record the failure of {doc_ref(ref)}: {exc_brief(e)}", flush=True)
    finally:
        s.close()


#: How often, at most, the job thread asks the database whether its job was
#: cancelled while a document is being read (between pages).
CANCEL_POLL_SEC = 1.0


#: The text a cancelled file's row carries, and the job's reason prefix.
CANCELLED_FILE_MSG = ("Cancelled: this document was not processed (the job was "
                      "cancelled before it finished). Upload it again to extract it.")


def _cancel_probe(session_factory, job_id):
    """A callable answering "was this job cancelled?", read on its OWN short
    session (the job thread's session holds uncommitted results). Between
    pages it asks at most every CANCEL_POLL_SEC; `force=True` always asks."""
    import time as _t
    from app.models.models import ExtractionJob
    state = {"at": 0.0, "answer": False}

    def probe(force=False):
        if state["answer"]:
            return True
        now = _t.monotonic()
        if not force and now - state["at"] < CANCEL_POLL_SEC:
            return False
        state["at"] = now
        s = session_factory()
        try:
            row = s.query(ExtractionJob.status).filter(ExtractionJob.id == job_id).first()
            state["answer"] = bool(row) and row[0] == "cancelled"
        except Exception as e:
            print(f"[THREAD] cancel check failed: {exc_brief(e)}", flush=True)
        finally:
            s.close()
        return state["answer"]
    return probe


def _commit_file(session, staged) -> None:
    """Store every record of one file in ONE transaction, or none of them."""
    for doc, *_rest in staged:
        session.add(doc)
    session.commit()


INTERRUPTED_FILE_MSG = ("Interrupted by restart before this file was read — "
                        "upload it again.")


def _finish_interrupted(session_factory, session, job, names, done, successful,
                        failed, needs_review, elapsed=0.0) -> None:
    """Close a job the server stopped while draining (Part 2.3): the files
    that finished are kept, every file not reached gets a row saying so, and
    the job says how many were saved — the boot recovery's wording."""
    from app.models.models import DocumentResult
    left = list(names[done:])
    s = session_factory()
    try:
        for name in left:
            s.add(DocumentResult(job_id=job.id, filename=Path(str(name)).name or str(name),
                                 original_filename=Path(str(name)).name or str(name),
                                 document_type="interrupted", overall_confidence="low",
                                 extraction_json=None, validation_errors=INTERRUPTED_FILE_MSG,
                                 needs_review=True, latency_ms=0, tokens_used=0))
        s.commit()
    except Exception as e:
        s.rollback()
        print(f"[THREAD] could not record {len(left)} interrupted file(s): {exc_brief(e)}", flush=True)
    finally:
        s.close()
    session.refresh(job)
    msg = (f"Interrupted by a server restart before it finished. {done} of "
           f"{len(names)} file(s) had been read and are kept; upload the "
           f"remaining {len(left)} again.")
    job.status = "failed"
    job.successful, job.failed, job.needs_review = successful, failed, needs_review
    job.total_time_sec = elapsed
    job.error_message = job.progress_message = msg
    job.completed_at = job.completed_at or datetime.utcnow()
    job.set_mark("status_reason", "Interrupted by restart")
    session.commit()
    print(f"[THREAD] job {job.id} stopped for shutdown after {done}/{len(names)} file(s)", flush=True)


def _persist_cancelled(session_factory, job_id, names) -> None:
    """One row per file that did not finish, saying it was cancelled — never a
    row that looks like a result (no extraction_json, needs_review)."""
    from app.models.models import DocumentResult
    if not names:
        return
    s = session_factory()
    try:
        for name in names:
            s.add(DocumentResult(
                job_id=job_id, filename=Path(str(name)).name or str(name),
                original_filename=Path(str(name)).name or str(name),
                document_type="cancelled", overall_confidence="low",
                extraction_json=None, validation_errors=CANCELLED_FILE_MSG,
                needs_review=True, latency_ms=0, tokens_used=0))
        s.commit()
    except Exception as e:
        s.rollback()
        print(f"[THREAD] could not record {len(names)} cancelled file(s): {exc_brief(e)}",
              flush=True)
    finally:
        s.close()


def _finish_cancelled(session, job, done, total, successful, failed,
                      needs_review, elapsed=0.0) -> None:
    """Close a cancelled job: status stays `cancelled`, counts are what
    finished, and the message says how far it got."""
    session.refresh(job)
    job.status = "cancelled"
    job.successful = successful
    job.failed = failed
    job.needs_review = needs_review
    job.total_time_sec = elapsed
    job.completed_at = job.completed_at or datetime.utcnow()
    left = total - done
    job.progress_message = (
        f"Cancelled after {done} of {total} file(s); "
        + (f"{left} not processed (listed as cancelled)." if left
           else "every file had already finished, and its results are kept."))
    if not job.status_reason:
        job.set_mark("status_reason", "Cancelled")
    session.commit()
    print(f"[THREAD] CANCELLED job {job.id}: {done}/{total} files finished", flush=True)


#: what a job stopped by a BaseException says (Review-3 F11)
INTERRUPTED_REASON = "Interrupted"


def _fail_interrupted_job(session_factory, job_id, exc) -> None:
    """Mark a job FAILED when the job thread is being torn down by a
    BaseException — SystemExit, KeyboardInterrupt, a test harness's replay
    abort, or anything else `except Exception` does not catch.

    Review-3 F11: such an exception went straight past the worker's handlers,
    the thread died, and the job row stayed `processing` for ever — the UI
    polling it every two seconds, and a test waiting out its full timeout.
    Only boot (`_release_stranded_jobs`) would ever have released it, and only
    on a restart. This runs on a FRESH session (the job's own may be mid-
    transaction), touches only a job still pending/processing, names the
    exception type and never its message, and swallows its own failure so the
    original exception is the one re-raised."""
    try:
        from app.models.models import ExtractionJob
        s = session_factory()
    except BaseException:
        return
    try:
        job = s.query(ExtractionJob).filter_by(id=job_id).first()
        if job is not None and job.status in ("pending", "processing"):
            msg = (f"{INTERRUPTED_REASON}: the extraction stopped before it "
                   f"finished ({type(exc).__name__}). Files that had finished "
                   f"are kept; upload the rest again.")
            job.status = "failed"
            job.error_message = job.progress_message = msg
            job.completed_at = datetime.utcnow()
            job.set_mark("status_reason", INTERRUPTED_REASON)
            s.commit()
    except BaseException as e:
        try:
            s.rollback()
        except BaseException:
            pass
        print(f"[THREAD] could not mark job {job_id} interrupted: "
              f"{type(e).__name__}", flush=True)
    finally:
        try:
            s.close()
        except BaseException:
            pass


def _release_copy(storage, path):
    """Hand a temp copy back to storage (`StorageService.release`). A no-op for
    the local store's own files and for a storage without temp copies; never
    raises, because cleanup must not be the reason a job is lost."""
    release = getattr(storage, "release", None)
    if release is None or not path:
        return
    try:
        release(path)
    except Exception as e:
        print(f"[THREAD] temp copy release failed: {type(e).__name__}", flush=True)


def _open_locked_pdf(storage, file_path, password):
    """(path to read, decrypted temp copy or None, failure message or None).

    An unencrypted or owner-password-only PDF is returned as it is. A
    user-password PDF is decrypted IN MEMORY with `password` into a temp copy
    in the storage temp directory (`copy-` prefix: released like every temp
    copy, swept at boot). The password is never written, logged or returned;
    the message names only what went wrong."""
    import tempfile
    from pathlib import Path as _P
    from pdf_password import MESSAGES, decrypt_to, pdf_lock_state
    p = _P(str(file_path))
    if p.suffix.lower() != ".pdf":
        return file_path, None, None
    try:
        if pdf_lock_state(p) == "open":
            return file_path, None, None
    except Exception:
        return file_path, None, None          # unreadable: the engine says so
    tmp_dir = _P(getattr(storage, "temp_dir", tempfile.gettempdir()))
    tmp_dir.mkdir(parents=True, exist_ok=True)
    fd, dest = tempfile.mkstemp(prefix="copy-", suffix=".pdf", dir=str(tmp_dir))
    import os
    os.close(fd)
    outcome = decrypt_to(p, password, dest)
    if outcome != "ok":
        _P(dest).unlink(missing_ok=True)
        print(f"[THREAD] {doc_ref(p)}: {outcome}", flush=True)
        return file_path, None, MESSAGES[outcome]
    return _P(dest), _P(dest), None


def _firm_locale(schema_path):
    """`locale:` from the firm's schema YAML, or None. Never raises."""
    try:
        import yaml
        with open(schema_path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        loc = data.get("locale") if isinstance(data, dict) else None
        return str(loc) if loc else None
    except Exception:
        return None


def model_of(resp) -> str:
    """Overnight M2: the model that ANSWERED, as the API named it — Gemini's
    `modelVersion` (e.g. `gemini-2.5-flash-001`), else the name requested,
    else the last attempt's version; "vision_direct" when no engine response
    exists (the image fallback). Stored in document_results.model_used."""
    if resp is None:
        return "vision_direct"
    v = getattr(resp, "model_version", None)
    if v:
        return str(v)[:100]
    for a in reversed(list(getattr(resp, "attempts", None) or [])):
        if isinstance(a, dict) and a.get("model_version"):
            return str(a["model_version"])[:100]
    return str(getattr(resp, "model_used", "") or "unknown")[:100]


def _run_extraction_sync(job_id, file_keys, schema_path, db_url, template_data,
                          project_dir, backend_dir, engine_dir, options=None,
                          selected_pages=None, original_filenames=None,
                          passwords=None):
    """The job thread. The schema copy the route fetched is released here,
    whatever happens inside — success, a failed document, a cancelled job, or
    a failure before the first document."""
    from app.core.lifecycle import job_finished, job_started
    job_started(job_id)
    try:
        _run_extraction_job(job_id, file_keys, schema_path, db_url, template_data,
                            project_dir, backend_dir, engine_dir, options=options,
                            selected_pages=selected_pages,
                            original_filenames=original_filenames,
                            passwords=passwords)
    finally:
        _release_copy(get_storage(), schema_path)
        try:
            import scan_worker
            scan_worker.job_done(job_id)
        except Exception:
            pass
        job_finished(job_id)


def _run_extraction_job(job_id, file_keys, schema_path, db_url, template_data,
                        project_dir, backend_dir, engine_dir, options=None,
                        selected_pages=None, original_filenames=None,
                        passwords=None):
    import os
    os.environ["PYTHONUTF8"] = "1"
    for p in [engine_dir, backend_dir, project_dir]:
        if p not in sys.path:
            sys.path.insert(0, p)
    # PYTHONUTF8 above only reaches child processes; THIS process's stdout
    # keeps its code page, so make it replace rather than raise (F12).
    from log_safety import safe_stdio
    safe_stdio()

    try:
        from sqlalchemy import create_engine as sa_engine
        from sqlalchemy.orm import sessionmaker
        from app.models.models import ExtractionJob, DocumentResult
    except Exception as e:
        print(f"[THREAD] DB import failed: {exc_brief(e)}", flush=True); return

    try:
        connect_args = {"check_same_thread": False} if "sqlite" in db_url else {}
        _eng = sa_engine(db_url, connect_args=connect_args)
        Session = sessionmaker(bind=_eng)
        session = Session()
    except Exception as e:
        print(f"[THREAD] DB session failed: {exc_brief(e)}", flush=True); return
    except BaseException as e:
        # Recheck R7: the same rule as the main try below — a job is never
        # left pending by an interrupted thread. There is no session yet, so
        # the job is marked on a fresh engine of its own (best effort).
        print(f"[THREAD] INTERRUPTED: {type(e).__name__}", flush=True)

        def _fresh():
            ca = {"check_same_thread": False} if "sqlite" in db_url else {}
            return sessionmaker(bind=sa_engine(db_url, connect_args=ca))()
        _fail_interrupted_job(_fresh, job_id, e)
        raise

    # RUN T11 H1: set once the file pool exists; a BaseException that leaves
    # the save loop must still release the files read AHEAD of the one that
    # raised (their temp copies), as a cancel or a drain does.
    _drop_prefetched = None
    try:
        job = session.query(ExtractionJob).filter_by(id=job_id).first()
        if not job: return
        names = [(original_filenames[i] if original_filenames and i < len(original_filenames)
                  else Path(str(fp)).name or str(fp)) for i, fp in enumerate(file_keys)]
        if job.status == "cancelled":
            # Cancelled while it was still pending: nothing ran, say so per file.
            _persist_cancelled(Session, job_id, names)
            _finish_cancelled(session, job, 0, len(names), 0, 0, 0)
            return
        job.status = "processing"
        session.commit()
        is_cancelled = _cancel_probe(Session, job_id)
        cancelled_at = None
        # RUN T9 (stage 7.4): cached model answers never cross firms
        try:
            import response_cache as _RC
            _RC.SCOPE.set(str(getattr(job, "client_id", "") or ""))
        except Exception:
            pass

        from orchestrator import Orchestrator
        orchestrator = Orchestrator(client_schema_path=schema_path)
        # The firm's locale (`locale:` in its schema YAML) — the second hint
        # for reading numbers, after a template's own (engine/amounts.py).
        from amounts import FIRM_LOCALE
        FIRM_LOCALE.set(_firm_locale(schema_path))
        firm_categories = _firm_categories(schema_path)

        # The worker builds its OWN storage handle. `storage` in the upload
        # route is a request dependency (`Depends(get_storage)`) and does not
        # exist in this thread: referencing it here raised NameError on the
        # FIRST line of every document's try block, and the per-document
        # `except` turned that into "this document failed" — for every
        # document, of every upload, while the job still reported `completed`.
        # Pinned by tests/http/test_batch_end_to_end.py and by the pyflakes
        # gate in tests/test_no_undefined_names.py.
        storage = get_storage()
        # Run T2, Stage 4: which OCR reader this process calls, and whether it
        # is the pinned release (Railway, CI and a laptop must agree word for
        # word). Never fatal: a probe that cannot run says so.
        try:
            import ocr_source as _ocr
            print(f"[THREAD] job {job_id} {_ocr.log_line()}", flush=True)
        except Exception as e:                    # noqa: BLE001
            print(f"[THREAD] job {job_id} [OCR] reader not probed ({exc_brief(e)})", flush=True)

        successful = failed = needs_review = 0
        total_tokens_used = 0
        total_cost_usd = 0.0
        _perception_cache = {}
        job_cost = {"usd": 0.0, "calls": 0, "priced_calls": 0, "unpriced_calls": 0,
                    "input_tokens": 0, "output_tokens": 0, "thinking_tokens": 0,
                    "by_model": {}}
        start_time = time.time()

        # One schema cache per JOB, for documents extracted without a template.
        # Inference names the columns and does not name them the same way twice,
        # and the exporter groups sheets by a signature over those names — so
        # fifty invoices of one design used to produce up to fifty sheets with
        # slightly different headings instead of one sheet with fifty rows.
        # Inferring once per document KIND and reusing the answer makes
        # within-batch variance exactly zero: the schema is not re-derived, so
        # it cannot differ. Scoped to this job and discarded with it — nothing
        # is persisted, and nothing leaks between clients or jobs.
        batch_schemas: dict = {}

        from app.core.lifecycle import draining
        interrupted_at = None

        # RUN T19: the page choice is PER FILE (`pages_for_file`: the i-th
        # file's list, or None for every page; one flat list still means every
        # file). A page not chosen is not read at all - not by the engine, not
        # by the perception store (Organized / As Printed), not by OCR.
        from app.services.uploads import pages_for_file

        def _engine_file(i, fp, display_filename):
            """One file's engine work: resolve the stored source, open a locked
            PDF, run the engine. Returns (file_path, extra_copies, results);
            on an error the copies are released here and the error raised."""
            file_path, extra_copies = None, []
            file_pages = pages_for_file(selected_pages, i)
            try:
                import llm_contract as _C
                _C.CALL_CONTEXT.set({"job_id": job_id, "document": doc_ref(fp)})
            except Exception:
                pass
            try:
                with watching(is_cancelled):
                    file_path = _resolve_source(storage, fp)
                    # PASSWORD-PROTECTED PDF (Part 1.7): opened with the
                    # password given for THIS file, into a temp copy released
                    # with the others; a missing or wrong one fails this file
                    # by name and the batch carries on.
                    locked_why = None
                    if file_path is not None:
                        pw = (passwords[i] if passwords and i < len(passwords) else None)
                        resolved = file_path
                        file_path, opened, locked_why = _open_locked_pdf(
                            storage, file_path, pw)
                        if opened is not None:
                            # `file_path` is now the decrypted copy (released
                            # in `finally`); the resolved copy goes too
                            extra_copies.append(resolved)
                    if locked_why:
                        results = [_fail(display_filename, locked_why)]
                    elif file_path is None:
                        # The source document is gone — an ephemeral disk lost it
                        # between upload and processing, or retention deleted it.
                        # That is an ordinary state, not a crash: it fails THIS
                        # document with a message saying what happened, and the
                        # result travels the same persistence path as any other, so
                        # the job still completes and still reports.
                        print(f"[THREAD] source missing: {doc_ref(fp)}", flush=True)
                        results = [_fail(display_filename,
                                         "Source document is no longer in storage "
                                         "— upload it again to re-run this job.")]
                    elif _is_image_file(file_path):
                        # Images now enter the same engine seam as PDFs. That path
                        # preprocesses them with OCR, retains geometry/origin, and
                        # applies the same grounding and review rules. The direct
                        # vision path remains only as a compatibility fallback for
                        # an engine failure.
                        if template_data:
                            results = _extract_with_template(
                                orchestrator, file_path, template_data,
                                selected_pages=file_pages,
                            )
                        else:
                            results = _extract_with_template(
                                orchestrator, file_path, None,
                                selected_pages=file_pages,
                                batch_schemas=batch_schemas,
                            )
                        if not results or not any(
                                getattr(r, "success", False) for r in results):
                            results = _extract_image_with_template(
                                orchestrator, file_path, template_data)
                    elif template_data:
                        results = _extract_with_template(
                            orchestrator, file_path, template_data,
                            selected_pages=file_pages,
                        )
                    else:
                        # Phase 3 — no template: the engine infers one and runs the
                        # same slot pipeline. Previously this went to the
                        # orchestrator's schema path, which was bounded to the 6
                        # document types in demo_accounting.yaml and dropped line
                        # items entirely.
                        results = _extract_with_template(
                            orchestrator, file_path, None,
                            selected_pages=file_pages,
                            batch_schemas=batch_schemas,
                        )
            except BaseException:
                _release_copy(storage, file_path)
                for extra in extra_copies:
                    _release_copy(storage, extra)
                raise
            return file_path, extra_copies, results

        # RUN T9 (stage 2.3 / 7): up to INFER_CONCURRENCY files are read at
        # once (each in a copy of this thread's context: the firm locale,
        # the call context); the loop below takes them in upload order.
        import concurrent.futures as _cf
        import contextvars as _cv
        _ic = getattr(settings, "INFER_CONCURRENCY", None)
        _conc = max(1, int((_ic if _ic is not None else
                            getattr(settings, "DOCUMENT_CONCURRENCY", 3)) or 1))
        _pool = (_cf.ThreadPoolExecutor(max_workers=_conc, thread_name_prefix="docagent-file")
                 if _conc > 1 and len(file_keys) > 1 else None)
        _futs: dict = {}

        def _engine_result(i):
            if _pool is not None:
                for k in range(i, min(len(file_keys), i + _conc)):
                    if k not in _futs and not is_cancelled() and not draining():
                        _futs[k] = _pool.submit(_cv.copy_context().run, _engine_file,
                                                k, file_keys[k], names[k])
                f = _futs.pop(i, None)
                if f is not None:
                    return f.result()
            return _engine_file(i, file_keys[i], names[i])

        def _drop_prefetched():
            """Files read ahead of a cancel or a drain: never saved, their
            temp copies released."""
            for f in list(_futs.values()):
                f.cancel()
            for f in list(_futs.values()):
                if f.cancelled():
                    continue
                try:
                    fpath, extras, _r = f.result()
                except BaseException:
                    continue
                _release_copy(storage, fpath)
                for extra in extras:
                    _release_copy(storage, extra)
            _futs.clear()
            if _pool is not None:
                _pool.shutdown(wait=False, cancel_futures=True)

        for i, fp in enumerate(file_keys):
            if is_cancelled(force=True):
                cancelled_at = i
                break
            # GRACEFUL SHUTDOWN (Part 2.3): the file before this one finished
            # and was saved whole; nothing new starts once the server drains.
            if draining():
                interrupted_at = i
                break
            display_filename = (
                original_filenames[i]
                if original_filenames and i < len(original_filenames)
                else Path(str(fp)).name or str(fp)
            )
            print(f"[THREAD] processing file {i+1}/{len(file_keys)}: {doc_ref(fp)}", flush=True)
            # Run A, A0: every model attempt's log line names the job and
            # this file (by its redacted reference, never its name).
            try:
                import llm_contract as _C
                _C.CALL_CONTEXT.set({"job_id": job_id, "document": doc_ref(fp)})
            except Exception:
                pass

            # Issue 2: update job progress so the UI can poll live status
            try:
                # RUN T9 (stage 7.0d): with files read in parallel, say how
                # many are read and how many saved, per document
                ahead = sum(1 for f in _futs.values() if f.done())
                job.progress_message = (
                    f"Processing document {i+1} of {len(file_keys)}..."
                    + (f" ({i} saved, {ahead} more read)" if _pool is not None and ahead
                       else ""))
                session.commit()
            except Exception:
                pass

            file_path = None
            extra_copies = []
            _perception_cache.clear()        # one file's words at a time
            try:
                # RUN T9 (stage 2.3): the engine work of this file may have
                # started already, beside the files before it (INFER_CONCURRENCY);
                # results are still SAVED here one file at a time, in upload order
                file_path, extra_copies, results = _engine_result(i)
                # A cancel that landed while this document was being read:
                # its results are discarded, never stored as if final.
                if is_cancelled(force=True):
                    raise Cancelled()

                # ONE FILE, ONE TRANSACTION. Every record of this file is
                # built first (`staged`) and nothing touches the session until
                # one last cancel check has passed; then all of them are
                # committed together (`_commit_file`). A cancel before that
                # check — or raised while a record is being built — discards
                # the whole file, which is then listed as cancelled; a cancel
                # after it lets the file complete and be saved whole. A
                # record could no longer be stored half-way through a file.
                staged = []          # (doc, success, tokens)
                file_failures = []   # (ref, error) for records not built
                for result in results:
                    result.filename = _result_display_name(
                        getattr(result, "filename", ""), display_filename)
                    try:
                        validation_data = (result.extracted_data or {}).get("validation", {})
                        flagged_fields = validation_data.get("flagged_fields", []) or []
                        # The list is the evidence. Keep the count as a
                        # backwards-compatible escalation signal, but never
                        # let a stale zero suppress real flagged fields.
                        has_flags = bool(flagged_fields) or (
                            validation_data.get("flagged_count", 0) > 0)
                        error_msg      = result.error if hasattr(result, 'error') and result.error else ""
                        # Run Q, Q12: a FAILED document always says why. Jobs
                        # 68 and 70 failed with "1 of 1 document(s) failed."
                        # and nothing else, because the result carried no
                        # error text. The engine's own failure kind (never a
                        # document's content) is the reason then.
                        if not result.success and not error_msg and not (
                                result.validation and result.validation.errors):
                            error_msg = failure_reason_text(result)

                        # H1: for financial doc types, any low-confidence numeric field
                        #     escalates the entire document to needs_review=True
                        doc_type_str = (result.document_type or "").lower()
                        if not has_flags and doc_type_str in _FINANCIAL_CRITICAL_TYPES:
                            conf_map = validation_data.get("confidence_map", {})
                            if "low" in conf_map.values():
                                has_flags = True
                                print(
                                    f"[H1] {doc_ref(result.filename)}: financial doc "
                                    f"({doc_type_str}) has low-confidence field "
                                    f"— needs_review escalated",
                                    flush=True,
                                )

                        # Bug 6: misaligned rows also escalate to needs_review
                        if not has_flags and validation_data.get("alignment_misaligned"):
                            has_flags = True

                        # H2: section-total cross-validation for balance sheets / income statements
                        if result.success and doc_type_str in ("balance_sheet", "income_statement"):
                            section_warn = _cross_validate_section_totals(
                                result.extracted_data or {}, doc_type_str
                            )
                            if section_warn:
                                print(f"[H2] {doc_ref(result.filename)}: section warning recorded as a flag", flush=True)
                                has_flags = True
                                error_msg = (error_msg + "; " if error_msg else "") + section_warn

                        # ── Post-extraction processing based on selected options ──
                        extracted = result.extracted_data or {}

                        _opt_attempts = []
                        if result.success and options:
                            import llm_contract as _C
                            with _C.collect_attempts(fresh=True) as _opt_attempts:
                                # which options this result was produced with (the
                                # export's Charts sheet asks for "graphs")
                                extracted["options_requested"] = sorted(set(options))
                                # --- CATEGORIZATION ---
                                # Category is already embedded by the AI in table_rows
                                # via the extraction prompt (bank_statement taxonomy,
                                # expense_report Category column etc.)
                                # If categorize option is on and Category is missing from
                                # table rows, inject it via a second Gemini call
                                if "categorize" in options:
                                    extracted = _post_categorize(
                                        extracted, orchestrator, result.document_type or "",
                                        template_rules=((template_data or {}).get("layout") or {}).get("categories"),
                                        firm_rules=firm_categories,
                                    )

                                # --- AI SUMMARY ---
                                # Gemini generates a 2-3 sentence plain English summary
                                # stored in extraction_json.summary
                                if "summary" in options and not extracted.get("summary"):
                                    extracted = _post_summarize(
                                        extracted, orchestrator, result.document_type or "",
                                        narrative="narrative" in options,
                                        allow_call=lambda: _grant_option_call(session, job),
                                    )

                                # --- ANOMALY DETECTION ---
                                # Gemini flags unusual values, stored in extraction_json.anomalies
                                if "anomaly" in options and not extracted.get("anomalies"):
                                    extracted = _post_anomaly(
                                        extracted, orchestrator, result.document_type or ""
                                    )

                                result.extracted_data = extracted

                        # FIX 5: capture the raw LLM response (empty for pdfplumber-only docs)
                        _raw_llm = ""
                        from app.core.raw_retention import keep_raw
                        if result.extraction_response is not None and keep_raw():
                            _raw_llm = getattr(result.extraction_response, "raw_text", "") or ""

                        doc = DocumentResult(
                            job_id=job_id,
                            filename=result.filename,
                            original_filename=display_filename,
                            # the source this record was read from — what
                            # the review screen shows its pages from
                            s3_key=str(fp) if _is_storage_key(fp) else None,
                            document_type=result.document_type if result.success else "unknown",
                            overall_confidence=extracted.get("overall_confidence"),
                            extraction_json=json.dumps(extracted, default=str) if extracted else None,
                            raw_llm_response=_raw_llm or None,
                            validation_errors=error_msg or ("; ".join(result.validation.errors) if result.validation else ""),
                            validation_warnings=(
                                _flag_summary(flagged_fields)
                                if has_flags else ""
                            ),
                            needs_review=(
                                has_flags
                                or bool(extracted.get("needs_review"))
                                or _value_requires_review(extracted)
                                or (result.validation.needs_review
                                    if result.validation else False)
                            ),
                            model_used=model_of(result.extraction_response),
                            tokens_used=(result.extraction_response.tokens_used
                                         if result.extraction_response else 0),
                            latency_ms=result.processing_time_ms,
                        )
                        # Run T1, 2f: the page as words, stored with the record
                        from app.services import perception_store
                        with watching(is_cancelled):     # a scan waits for its turn here too
                            doc.perception_json = perception_store.packed_for(
                                file_path, extracted, _perception_cache, orchestrator,
                                pages=pages_for_file(selected_pages, i))
                        if (extracted.get("diagnostics") or {}).get("structure_attempts"):
                            doc.extraction_json = json.dumps(extracted, default=str)
                        doc_tokens = (result.extraction_response.tokens_used
                                      if result.extraction_response else 0) or 0
                        if _opt_attempts:
                            extracted.setdefault("diagnostics", {})[
                                "option_attempts"] = list(_opt_attempts)
                        doc_cost = doc_cost_of(extracted, result, doc_tokens)
                        staged.append((doc, bool(result.success), doc_tokens, doc_cost))

                    except Exception as save_err:
                        print(f"[THREAD] SAVE ERROR for {doc_ref(result.filename)}: {exc_brief(save_err)}", flush=True)
                        print_safe_traceback()
                        file_failures.append((getattr(result, "filename", fp), save_err))

                # The last moment a cancel discards this file.
                if is_cancelled(force=True):
                    raise Cancelled()
                try:
                    _commit_file(session, staged)
                except Exception as commit_err:
                    session.rollback()
                    print(f"[THREAD] SAVE ERROR for {doc_ref(display_filename)}: "
                          f"{exc_brief(commit_err)} — none of its "
                          f"{len(staged)} record(s) were stored", flush=True)
                    print_safe_traceback()
                    staged = []
                    file_failures.append((display_filename, commit_err))
                for doc, ok, doc_tokens, cost in staged:
                    total_tokens_used += doc_tokens
                    doc_cost = cost["usd"]
                    total_cost_usd += doc_cost
                    _merge_cost(job_cost, cost)
                    print(f"[THREAD] saved: {doc_ref(doc.filename)} "
                          f"tokens={doc_tokens} cost=${doc_cost:.5f} "
                          f"({cost.get('basis')}) "
                          f"| job_total={total_tokens_used} tokens "
                          f"${total_cost_usd:.4f}", flush=True)
                    if ok:
                        successful += 1
                        if doc.needs_review:
                            needs_review += 1
                    else:
                        failed += 1
                for ref, err in file_failures:
                    failed += 1
                    _persist_failure(Session, job_id, ref, err)

            except Cancelled:
                cancelled_at = i
                break
            except ScanLost as lost:
                # RUN T18: the reading process ran out of memory twice on one
                # page of this file; the other files and jobs go on
                print(f"[THREAD] {doc_ref(fp)}: the scan could not be read (memory)", flush=True)
                failed += 1
                _persist_failure(Session, job_id, display_filename, lost)
            except Exception as doc_err:
                print(f"[THREAD] doc error: {exc_brief(doc_err)}", flush=True)
                print_safe_traceback()
                failed += 1
                _persist_failure(Session, job_id, display_filename, doc_err)
            finally:
                # An object-store temp copy of this client's document, and a
                # decrypted copy of a password-protected one.
                _release_copy(storage, file_path)
                for extra in extra_copies:
                    _release_copy(storage, extra)

            # Rate limit protection: delay between documents
            # Prevents provider 429 errors on batch uploads
            # (RATE_LIMIT_DELAY; 3s when unset)
            if _pool is None and i < len(file_keys) - 1 and not is_cancelled(force=True):
                delay = float(getattr(settings, 'RATE_LIMIT_DELAY', 3.0))
                print(f"[THREAD] rate limit delay {delay}s before next doc", flush=True)
                time.sleep(delay)

        _drop_prefetched()
        if interrupted_at is not None:
            session.commit()                     # the files that finished
            _finish_interrupted(Session, session, job, names, interrupted_at,
                                successful, failed, needs_review, time.time() - start_time)
            return
        if cancelled_at is None and is_cancelled(force=True):
            cancelled_at = len(file_keys)        # cancelled after the last file
        if cancelled_at is not None:
            session.commit()                     # the files that finished
            _persist_cancelled(Session, job_id, names[cancelled_at:])
            _finish_cancelled(session, job, cancelled_at, len(names), successful,
                              failed, needs_review, time.time() - start_time)
            return

        session.commit()

        # The same cheque scanned twice is FLAGGED on both records, never
        # merged or dropped (engine/duplicates.py). A check that cannot run
        # says so on the job rather than passing for a clean batch.
        try:
            needs_review += _flag_batch_duplicates(session, job_id)
        except Exception as dup_err:
            print(f"[THREAD] duplicate check could not run: {exc_brief(dup_err)}", flush=True)
            job.progress_message = ("The duplicate-cheque check could not run "
                                    "for this batch.")
            session.commit()

        # A job that produced nothing is not "completed". Saying it was is how
        # a total failure came to look like an empty result set: a green tick,
        # an empty grid, a download that 404s, and no statement anywhere that
        # something went wrong. The status now names what happened.
        #
        #   completed — every document produced a result
        #   partial   — some produced results, some failed
        #   failed    — none did
        #
        # `successful + failed` counts RESULTS, not files: one PDF holding
        # several documents yields several. The denominator in the message is
        # therefore the result count, so it always agrees with the two numbers
        # beside it.
        produced = successful + failed
        if produced and failed == 0:
            job.status = "completed"
        elif successful:
            job.status = "partial"
        else:
            job.status = "failed"
        if job.status != "completed":
            job.error_message = _job_error_message(session, job_id,
                                                   failed, produced)
        job.successful = successful
        job.failed = failed
        job.needs_review = needs_review
        job.total_time_sec = time.time() - start_time
        job.completed_at = datetime.utcnow()
        session.commit()
        print(f"[THREAD] {job.status.upper()}: {successful} ok, {failed} failed, "
              f"{needs_review} review | "
              f"TOKENS: {total_tokens_used:,} total | "
              f"COST: ${total_cost_usd:.4f} | "
              f"TIME: {job.total_time_sec:.1f}s", flush=True)
        import llm_contract as _C
        print(f"[THREAD] JOB COST: {_C.cost_line(job_cost)}", flush=True)
        if hasattr(job, "total_cost"):
            job.total_cost = round(total_cost_usd, 6)
            session.commit()

    except Exception as e:
        print(f"[THREAD] FAILED: {exc_brief(e)}", flush=True)
        print_safe_traceback()
        try:
            job = session.query(ExtractionJob).filter_by(id=job_id).first()
            if job and job.status != "cancelled":
                job.status = "failed"
                # Run Q, Q12: the error CLASS and a safe sentence - never the
                # exception's message, which can quote a document, and never
                # empty (an exception without args stored "")
                job.error_message = (f"The job stopped on an internal error "
                                     f"({exc_brief(e)}); no document content "
                                     f"is shown here. Try again, or contact support.")
                job.completed_at = datetime.utcnow()
                session.commit()
        except Exception:
            pass
    except BaseException as e:
        # SystemExit, KeyboardInterrupt, a replay abort: the thread is going
        # down, but the job must not be stranded in `processing`. The per-file
        # `finally` above has already released that file's temp copies, and
        # `_run_extraction_sync` releases the schema copy.
        print(f"[THREAD] INTERRUPTED: {type(e).__name__}", flush=True)
        if _drop_prefetched is not None:
            try:
                _drop_prefetched()
            except BaseException:
                pass
        try:
            session.rollback()
        except BaseException:
            pass
        _fail_interrupted_job(Session, job_id, e)
        raise
    finally:
        session.close()
