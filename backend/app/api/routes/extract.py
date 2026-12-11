"""
Extraction routes: upload, jobs, results, edits, cancel, hard delete, export.

This module is the router. The work it routes to lives in `app/services/`
(split out of this file in round 13, moved verbatim — see
`scripts/split_proof.py` and `tests/reports/extract_split_before.json`):

    uploads            upload names, page selection, content checks
    template_parsing   template grid -> template_data, registry loader
    vision_prompts     the image path's prompt builder
    result_processing  pdfplumber validation, normalisation, result processors
    excel_cells        cell values/formats, provenance comments, styles, widths
    excel_legacy       legacy layout/table/form/mixed/flat writers
    excel_slot         the slot writer, inferred sheets, `_write_excel`
    job_worker         the background job thread (extraction, persistence, cancel)
    edits              value edits addressed by slot

Every moved name is re-exported below, so `from app.api.routes.extract import X`
keeps working. Code that must steer the job thread (tests) patches
`app.services.job_worker`, whose globals the thread reads.

Kept here: tenancy (`resolve_client_id`, `load_template_for_user`), the upload
route and `_start_extraction_job`, the export routes, the job and edit routes,
and `_get_job_or_404` (access through `app/core/permissions.py`).
"""

import io
import sys
import json
import threading
from pathlib import Path
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.core.auth import get_current_user
from app.core.demo import (check_upload_file, check_upload_quota,
                           check_uploads_enabled, filter_demo_history,
                           filter_options, is_demo_user, job_hidden_by_cutoff)
from app.core import demo_audit
from app.core.storage import get_storage
from app.models import get_db, User, ExtractionJob, DocumentResult, ColumnTemplate
from app.schemas.schemas import (
    JobStatus, JobListItem, DocumentResultResponse,
    DocumentUpdateRequest, ExtractUploadResponse, FieldEditRequest,
    CellEditRequest,
)

router = APIRouter(prefix="/api", tags=["extract"])

_backend_dir = Path(__file__).resolve().parent.parent.parent.parent
_project_dir = _backend_dir.parent
_engine_dir  = _backend_dir / "engine"

# The log policy's helpers live with the engine, which logs the most. Appended,
# not inserted: nothing on the path is shadowed before the routes insert the
# engine directory themselves.
if str(_engine_dir) not in sys.path:
    sys.path.append(str(_engine_dir))
from log_safety import exc_brief  # noqa: E402
# --split-reexports--
from app.services.edits import (  # noqa: E402,F401  moved, re-exported
    _edit_cell,
    _edit_field,
    _field_refs,
    _reconcile_edits,
    _ref_for_label,
    _save_edit,
)
from app.services.job_worker import (  # noqa: E402,F401  moved, re-exported
    CANCELLED_FILE_MSG,
    CANCEL_POLL_SEC,
    _FINANCIAL_CRITICAL_TYPES,
    _MULTI_RECORD_SUFFIX_RE,
    _cancel_probe,
    _cross_validate_section_totals,
    _document_index,
    _extract_image_with_template,
    _extract_with_template,
    _extract_with_template_inner,
    _finish_cancelled,
    _flag_batch_duplicates,
    _flag_summary,
    _is_storage_key,
    _persist_cancelled,
    _persist_failure,
    _post_anomaly,
    _post_categorize,
    _post_summarize,
    _release_copy,
    _resolve_source,
    _result_display_name,
    _run_extraction_job,
    _run_extraction_sync,
    _value_requires_review,
)
from app.services.excel_slot import (  # noqa: E402,F401  moved, re-exported
    _write_excel,
    _write_inferred_sheets,
    _write_slot_excel,
)
from app.services.excel_legacy import (  # noqa: E402,F401  moved, re-exported
    _adjust_formula_for_block,
    _calculate_formula,
    _write_flat_table,
    _write_form_excel,
    _write_layout_excel,
    _write_mixed_excel,
    _write_table_excel,
    _write_table_rows_fallback,
)
from app.services.excel_cells import (  # noqa: E402,F401  moved, re-exported
    _EDITOR_DEFAULT_COL_PX,
    _EXCEL_COMMENT_MAX,
    _FMT_PLAIN,
    _ID_LABEL,
    _MAX_COL_WIDTH,
    _MIN_COL_WIDTH,
    _QTY_LABEL,
    _add_review_legend,
    _apply_cell_style,
    _apply_template_merges,
    _calculate_layout,
    _find_template_dimensions,
    _fit_columns,
    _marks_or_off,
    _parse_hex_color,
    _ref_to_rowcol,
    _review_status_unknown,
    cell_format,
    coerce_cell_value,
    labels_an_identifier,
    provenance_edited_note,
    provenance_note,
    provenance_note_size,
)
from app.services.result_processing import (  # noqa: E402,F401  moved, re-exported
    _check_value_in_text,
    _check_value_variants,
    _clean_cell,
    _coerce_extracted_fields,
    _fail,
    _find_header_row,
    _fix_split_decimals,
    _fix_split_decimals_row,
    _job_error_message,
    _match_columns,
    _normalise_values,
    _normalize_field_values,
    _normalize_row_values,
    _normalize_value,
    _process_vision_result,
    _regions_to_jsonable,
    _validate_row_alignment,
    _validate_with_pdfplumber,
)
from app.services.vision_prompts import (  # noqa: E402,F401  moved, re-exported
    _CBM_FIELD_ALIASES,
    _TEMPLATE_UNDERSTANDING_SYSTEM,
    _build_extraction_instructions,
    _build_fields_description,
    _build_layout_prompt_parts,
    _build_output_format,
    _build_page_anchor_map,
    _build_verification_block,
    _build_vision_prompt,
    _smart_truncate,
)
from app.services.template_parsing import (  # noqa: E402,F401  moved, re-exported
    _FINANCIAL_SECTIONED_TYPES,
    _GENERIC_FINANCIAL_COL_WORDS,
    _analyse_template_regions,
    _cell_ref,
    _classify_by_hints,
    _col_letter,
    _compute_shape_for_grid,
    _detect_parallel_column_groups,
    _detect_section_context_risk,
    _detect_transposed_table,
    _get_numeric_fields,
    _get_system_prompt,
    _get_table_rules,
    _get_unguided_prompt,
    _load_registry,
    _parse_template,
)
from app.services.uploads import (  # noqa: E402,F401  moved, re-exported
    _IMAGE_EXTENSIONS,
    _IncomingUpload,
    _UPLOAD_IMAGE_FORMATS,
    _is_image_file,
    _load_image_as_png_bytes,
    _parse_selected_pages,
    _safe_upload_name,
    _unique_upload_name,
    _validate_upload_content,
)


# ==============================================================================
# PAGE COUNT ENDPOINT
# ==============================================================================


# ==============================================================================
# TENANCY — who a request is allowed to act as, and what it may use
# ==============================================================================
#
# Both helpers exist because the upload endpoint trusted the request body for
# two things it must not: which tenant the job belongs to, and which template
# it may extract with. They are shared with drive.py, which had the same two
# holes at its own doors.

def resolve_client_id(current_user, requested: Optional[str]) -> str:
    """The tenant a request acts as. From the token, not the body.

    A user with a client_id acts as that client, full stop — whatever the form
    says. The form value is not rejected, only ignored, and the difference is
    logged. Rejecting would be stricter but would break the app today: the
    Extract page derives its client_id from `schemas[0].client_id`, which is
    the first schema in a list, not the signed-in user's tenant. A 403 there
    would lock out exactly the tenanted users this is meant to protect.

    A super-admin (role=admin with NO client_id of their own) is the one case
    that may act for another tenant — they have no tenant to be pinned to, and
    operating on behalf of a client is their job. Their body value is honoured.
    """
    own = getattr(current_user, "client_id", None)
    if own:
        if requested and requested != own:
            # ids only: neither firm's client_id goes in the log
            print(f"[TENANCY] user {current_user.id} named another client_id; "
                  "using the token's own", flush=True)
        return own
    from app.core.permissions import PLATFORM_ADMIN, role_of
    if role_of(current_user) == PLATFORM_ADMIN:
        if not requested:
            raise HTTPException(
                status_code=400,
                detail="Please choose which client this is for.")
        return requested
    raise HTTPException(status_code=403,
                        detail="This account is not assigned to a client.")


def load_template_for_user(db: Session, template_id: Optional[int], current_user):
    """A template the user is allowed to extract with, or an error.

    Previously the upload endpoint loaded any template by id with no check at
    all, and silently continued with NO template when the id did not exist —
    so a wrong id quietly changed the extraction mode instead of failing.

    Visibility matches GET /api/templates/{id} exactly, so a template usable
    here is one the user can already see: their own, a default, or one shared
    inside their own client.
    """
    if not template_id:
        return None
    tpl = db.query(ColumnTemplate).filter(ColumnTemplate.id == template_id).first()
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found")
    from app.core.permissions import can
    # super-admin, owner, a default (not offered to a demo), or shared inside
    # the user's own client — permissions.can("template.view")
    if can(current_user, "template.view", tpl):
        return tpl
    # the same answer as a missing id: another firm's template ids cannot be probed
    raise HTTPException(status_code=404, detail="Template not found")


# ==============================================================================
# UPLOAD ENDPOINT
# ==============================================================================


async def _start_extraction_job(
    sources: list["_IncomingUpload"],
    *,
    requested_client_id: Optional[str],
    template_id: Optional[int],
    options: Optional[str],
    selected_pages: Optional[str],
    db: Session,
    current_user: User,
    storage,
    audit_event: str = demo_audit.UPLOAD,
    passwords: Optional[list] = None,
) -> ExtractUploadResponse:
    """Validate, persist and start one extraction job. The whole upload path.

    It was the body of `POST /api/extract/upload`. It is a function so that the
    demo's "use this sample document" button cannot become a second, thinner
    pipeline that forgets a check - it runs the ordinary one, as the ordinary
    user, with the same limits and the same tenant resolution.
    """
    from app.core.lifecycle import RESTART_REFUSAL, draining
    if draining():
        # Part 2.3: shutting down — a job started now would be cut off
        raise HTTPException(status_code=503, detail=RESTART_REFUSAL,
                            headers={"Retry-After": "60"})
    if len(sources) > settings.MAX_FILES_PER_BATCH:
        raise HTTPException(status_code=400, detail=f"Max {settings.MAX_FILES_PER_BATCH} files.")

    # The demo's own ceiling on how many jobs this account may start, asked
    # before anything is read. A no-op for every non-demo tenant.
    try:
        check_upload_quota(db, current_user)
    except HTTPException as exc:
        if getattr(exc, "demo_reason", None):
            demo_audit.record(db, current_user, demo_audit.UPLOAD_REFUSED,
                              detail=demo_audit.refusal_detail(exc))
        raise

    # ONE FILE'S BYTES AT A TIME. `content` is rebound each iteration and the
    # previous file's bytes become collectable, exactly as before this path was
    # shared, so peak memory is one file and not the batch. Both checks are per
    # file and neither needs to see the others: `validate_upload` is the
    # product's (extension, size) and `check_upload_file` is the demo's (PDF
    # only, DEMO_MAX_MB, and a document that is nothing but a scan refused with
    # an explanation instead of being OCR'd). Both run BEFORE the job row
    # exists, so a refused upload leaves nothing behind and costs no model call.
    sizes: list[tuple[str, int]] = []
    page_counts: list[tuple[str, int]] = []
    used_names: set[str] = set()
    refused_name: Optional[str] = None
    try:
        for src in sources:
            refused_name = src.filename
            content = await src.read()
            error = storage.validate_upload(src.filename, len(content))
            if error:
                raise HTTPException(status_code=400, detail=f"{src.filename}: {error}")
            # YAML used to be a product-supported extension but the demo's
            # PDF-only policy refused it with a demo notice. Preserve that
            # established demo response; arbitrary unsupported content (for
            # example .exe) remains a product refusal and is not demo-audited.
            if (is_demo_user(current_user)
                    and Path(src.filename or "").suffix.lower()
                    in (".yaml", ".yml")):
                check_upload_file(current_user, src.filename, content)
            safe_name, _kind, page_count = _validate_upload_content(
                src.filename, content,
                (passwords or [None] * len(sources))[sources.index(src)]
                if passwords and sources.index(src) < len(passwords) else None)
            src.filename = _unique_upload_name(safe_name, used_names)
            check_upload_file(current_user, src.filename, content)
            sizes.append((src.original_filename, len(content)))
            page_counts.append((src.original_filename, page_count))
    except HTTPException as exc:
        # Only a DEMO refusal goes in the trail, and `demo_reason` is what says
        # it is one — the product's own "file type not supported" is not a demo
        # rule and is not this table's business.
        if getattr(exc, "demo_reason", None):
            demo_audit.record(db, current_user, demo_audit.UPLOAD_REFUSED,
                              detail=demo_audit.refusal_detail(exc, refused_name))
        raise

    # RUN T19: one page list per file (or None), checked against that file's
    # own page count; a list naming every page of a file is no selection
    selected_pages_list = _parse_selected_pages(selected_pages, page_counts)
    from app.services.uploads import PAGE_CHOICE_MARK, page_choice_mark, pages_for_file
    page_choice = page_choice_mark([src.original_filename for src in sources],
                                   page_counts, selected_pages_list)

    # The tenant and the template both come from the token's authority, never
    # from the multipart body.
    client_id = resolve_client_id(current_user, requested_client_id)

    # A configured demo account intentionally uses the bundled demo schema.
    # Every other tenant must have its own schema; borrowing demo_001 here
    # silently extracts real customer documents against another field set.
    # The firm's monthly page limit (core/usage.py), before anything is stored
    # or started: a refusal leaves no job row and costs no model call. Pages
    # are what will be read — the selected pages of each file when a subset
    # was asked for.
    from app.core.usage import PAGES_MARK, check_page_quota
    job_pages = 0
    for i, (_, n) in enumerate(page_counts):
        chosen = pages_for_file(selected_pages_list, i)
        job_pages += len(chosen) if chosen is not None else n
    check_page_quota(db, client_id, job_pages)

    schema_client_id = "demo_001" if is_demo_user(current_user) else client_id
    schema_path = storage.get_schema_path(schema_client_id)
    if schema_path is None:
        raise HTTPException(
            status_code=404,
            detail="No extraction schema is configured for this client.")

    # The thread owns the schema copy once it has started; until then a
    # refused or failed request must hand it back itself (an object-store temp
    # copy of the client's schema).
    try:
        tpl = load_template_for_user(db, template_id, current_user)
        template_data = _parse_template(tpl) if tpl else None

        # Parse options
        selected_options: list = []
        if options:
            try:
                selected_options = json.loads(options)
            except Exception:
                selected_options = [o.strip() for o in options.split(",") if o.strip()]

        # Categorisation, charts, summary and anomalies are not part of the demo.
        # Forced off here rather than at the two doors, so the sample-document
        # route cannot be the one that forgets. A no-op for everyone else.
        selected_options = filter_options(current_user, selected_options)

        job = ExtractionJob(
            user_id=current_user.id,
            client_id=client_id,
            status="pending",
            total_docs=len(sources),
            input_source="upload",
            started_at=datetime.utcnow(),
            schema_id=str(template_id) if template_id else None,
        )
        job.set_mark(PAGES_MARK, job_pages)
        if page_choice:
            # RUN T19: the choice is remembered on the job, so a re-run and
            # the review keep it and the job list can say "pages 1, 2, 5 of 6"
            job.set_mark(PAGE_CHOICE_MARK, page_choice)
        db.add(job)
        db.commit()
        db.refresh(job)
        job_id = job.id

        # The worker is handed KEYS, not paths. A local absolute path is
        # meaningless to a separate worker process or an object store, and passing
        # one is what tied extraction to this container's own disk.
        saved_keys = []
        for src in sources:
            content = await src.read()
            key, _ = storage.save_upload(content, src.filename, job_id,
                                         client_id=client_id)
            saved_keys.append(key)

        thread = threading.Thread(
            target=_run_extraction_sync,
            args=(job_id, saved_keys, str(schema_path), settings.DATABASE_URL,
                  template_data, str(_project_dir), str(_backend_dir), str(_engine_dir)),
            kwargs={"options": selected_options,
                    "selected_pages": selected_pages_list,
                    "original_filenames": [src.original_filename for src in sources],
                    # IN MEMORY ONLY: handed to the thread, never stored,
                    # logged or returned (Part 1.7)
                    "passwords": list(passwords) if passwords else None},
            daemon=True,
        )
        thread.start()
    except BaseException:
        _release_copy(storage, schema_path)
        raise

    # The trail. Filenames, byte sizes and the template's NAME — never a
    # document's contents. Last, so it cannot affect the job it describes.
    demo_audit.record(
        db, current_user, audit_event, job_id=job_id,
        detail={"files": [{"filename": n, "size_bytes": b} for n, b in sizes],
                "template": getattr(tpl, "name", None),
                "template_id": template_id,
                "options_requested": selected_options or []})

    return ExtractUploadResponse(
        job_id=job_id,
        message=f"Extraction started for {len(sources)} file(s)",
        total_files=len(sources),
        status="processing",
    )


@router.post("/extract/upload", response_model=ExtractUploadResponse, status_code=202)
async def upload_and_extract(
    files: list[UploadFile] = File(...),
    client_id: Optional[str] = Form(None),
    template_id: Optional[int] = Form(None),
    options: Optional[str] = Form(None),  # JSON array: ["categorize","summary","anomaly","graphs"]
    selected_pages: Optional[str] = Form(None),  # JSON array of 1-based page numbers e.g. "[1,2,5]"
    # Part 1.7: per-file PDF passwords, a JSON array in file order (null for a
    # file without one). Used in memory only; never stored, logged or returned.
    passwords: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    storage=Depends(get_storage),
):
    # The demo's kill switch, checked HERE and not in `_start_extraction_job`:
    # it closes this door and leaves the sample documents open. A no-op for
    # every non-demo tenant, and for a demo tenant while the switch is true.
    try:
        check_uploads_enabled(current_user)
    except HTTPException as exc:
        demo_audit.record(db, current_user, demo_audit.UPLOAD_REFUSED,
                          detail=demo_audit.refusal_detail(exc))
        raise
    return await _start_extraction_job(
        [_IncomingUpload.from_upload(f) for f in files],
        requested_client_id=client_id,
        template_id=template_id,
        options=options,
        selected_pages=selected_pages,
        db=db,
        current_user=current_user,
        storage=storage,
        passwords=_parse_passwords(passwords, len(files)),
    )


@router.post("/extract/page-count")
async def get_pdf_page_count(
    files: list[UploadFile] = File(...),
    thumbnails: bool = Form(False),
    width: Optional[int] = Form(None),
    pages: Optional[str] = Form(None),
    current_user: User = Depends(get_current_user),
):
    """Pages per uploaded file, for the extract page's "choose pages" dialog.
    Reads only the posted bytes; stores nothing. A locked PDF answers 1 (its
    pages are counted again, with its password, when it is uploaded).

    RUN T19 phase 3: `thumbnails=true` adds a small picture of every page
    (`thumbnails`: data URLs in page order; null when there is none to show
    - an image, one page, a locked PDF, more than THUMBNAIL_MAX_PAGES pages,
    or no renderer). An older caller sends nothing and gets the counts alone.

    Restored (Part A7): a cleanup removed it while the page still called it,
    and the dialog silently stopped appearing.

    RUN T21 phase 0: the page viewer sends `width` and `pages` ("3,4,5", at
    most three) with one file, and `thumbnails` carries LARGE pictures of
    those pages only (null in every other slot). The width is rounded up to
    an allowed size and capped at 1600 px; pictures are cached per firm.
    Without `width` the answer is exactly what it was."""
    if len(files) > settings.MAX_FILES_PER_BATCH:
        raise HTTPException(status_code=400, detail=f"Max {settings.MAX_FILES_PER_BATCH} files.")
    from app.services.uploads import page_thumbnails, parse_viewer_pages, viewer_pages
    if width is not None and len(files) != 1:
        raise HTTPException(status_code=400, detail="The page viewer asks for one file at a time.")
    results = []
    for f in files:
        content = await f.read()
        safe_name, kind, page_count = _validate_upload_content(f.filename, content)
        entry = {"filename": safe_name, "page_count": page_count}
        if width is not None:
            wanted = parse_viewer_pages(pages, page_count)
            firm = getattr(current_user, "client_id", None) or f"user:{current_user.id}"
            entry["thumbnails"] = viewer_pages(content, kind, page_count, wanted, width, firm)
        elif thumbnails:
            entry["thumbnails"] = page_thumbnails(content, kind, page_count)
        results.append(entry)
    return results


def _parse_passwords(raw, n_files):
    """A JSON array of passwords (or nulls) in file order, or None. A
    malformed value is refused without echoing it."""
    if raw is None or str(raw).strip() == "":
        return None
    try:
        vals = json.loads(raw)
    except ValueError:
        raise HTTPException(status_code=400,
                            detail="passwords must be a JSON array in file order")
    if not isinstance(vals, list) or len(vals) > n_files or not all(
            v is None or isinstance(v, str) for v in vals):
        raise HTTPException(status_code=400,
                            detail="passwords must be a JSON array of strings or nulls, "
                                   "one per file at most")
    return [v or None for v in vals]


# ==============================================================================
# TEMPLATE PARSING & REGION ANALYSIS
# ==============================================================================


# ==============================================================================
# REGISTRY LOADER
# ==============================================================================


# ==============================================================================
# FINANCIAL SECTION CONTEXT RISK DETECTION  (Bug 5)
# ==============================================================================


# ==============================================================================
# CELL HELPERS
# ==============================================================================


# ==============================================================================
# VISION-FIRST PROMPT BUILDER
# ==============================================================================


# ==============================================================================
# NEIGHBOR-MATRIX BINDING MAP  (layout-based extraction for unlabeled templates)
# ==============================================================================


# ==============================================================================
# GEMINI-BASED TEMPLATE UNDERSTANDING (computed once at SAVE time)
# ==============================================================================


# ==============================================================================
# PDFPLUMBER VALIDATION LAYER
# ==============================================================================


# ==============================================================================
# PDFPLUMBER DIRECT TABLE EXTRACTION
# ==============================================================================


# ==============================================================================
# VALUE NORMALISATION
# ==============================================================================


# ==============================================================================
# MULTI-DOCUMENT DETECTION
# ==============================================================================


# ==============================================================================
# VALUE NORMALIZATION
# ==============================================================================


# ==============================================================================
# RESULT PROCESSORS
# ==============================================================================


# ==============================================================================
# MAIN EXTRACTION ENGINE - VISION FIRST
# ==============================================================================


# ==============================================================================
# SECTIONED MULTI-PASS EXTRACTION (parallel column templates)
# ==============================================================================


# ==============================================================================
# BACKGROUND THREAD
# ==============================================================================


# ==============================================================================
# EXCEL EXPORT
# ==============================================================================

@router.get("/jobs/{job_id}/export")
def export_job_excel(

    job_id: int,
    provenance: bool = True,
    include_audit: bool = False,
    layout: str = "template",
    sheets: str = "combined",
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    storage=Depends(get_storage),
):
    """The template-shaped workbook.

    Run C, C2: the default download holds only the template's own fields —
    no Source column and no Review status column. The review fills, the cell
    comments and the Legend sheet still travel. `include_audit=true` brings
    both columns back exactly as before.

    RUN T19: `sheets=combined` (the default) - every document of the job on
    ONE sheet, each as its own block with its own columns, one empty row after
    each; `sheets=per_document` - one sheet per document, named from its
    file. The same switch for all three layouts. A job with one document is
    written as before whatever the switch says; a register template (one
    table and nothing else) stays one continuous table.
    """
    try:
        import openpyxl
    except ImportError:
        raise HTTPException(status_code=500, detail="openpyxl not installed.")

    job = _get_job_or_404(job_id, current_user, db, "job.export")
    demo_audit.record(db, current_user, demo_audit.EXPORT, job_id=job_id,
                      detail={"kind": "template"})

    # A DEMO EXPORT CARRIES NO PROVENANCE. The Source column and the cell
    # comments both name the stored file, which on the object store is a temp
    # name (task: `storage.get_local_path`), so for a demo tenant this is
    # forced off whatever the query says. Non-demo callers keep the default and
    # the `provenance=false` switch exactly as before.
    if is_demo_user(current_user):
        provenance = False

    doc_results = (
        db.query(DocumentResult)
        .filter(DocumentResult.job_id == job_id)
        .order_by(DocumentResult.id)
        .all()
    )
    if not doc_results:
        raise HTTPException(status_code=404, detail="No results found.")

    # Run R, Part 2: the ORGANIZED LAYOUT, off by default - only on
    # `layout=organized`. It reads the page, not the extraction, so a
    # templated job is laid out exactly like a no-template one.
    # RUN T7: `regular` is the organized layout's own name in the download
    # choice; `as_printed` lays each document out as its pages print it
    # (engine/as_printed.py). Both read the stored page words, never the model.
    # RUN T9 (stage 8): `sheets=per_document` (default) - one sheet per
    # document named from its file; `combined` - every document on one sheet
    if sheets not in ("per_document", "combined"):
        raise HTTPException(status_code=400, detail="sheets is 'per_document' or 'combined'.")
    if layout in ("organized", "regular"):
        return _organized_export(job, doc_results, storage, current_user, sheets=sheets)
    if layout == "as_printed":
        return _organized_export(job, doc_results, storage, current_user, renderer="as_printed",
                                 sheets=sheets)
    if layout != "template":
        raise HTTPException(status_code=400,
                            detail="layout is 'template', 'regular' (or 'organized') or 'as_printed'.")

    # FIX 4: single source of truth — prefer the region analysis saved at
    # extraction time so export cannot diverge from extraction.
    saved_regions = None
    for _d in doc_results:
        _ed = _d.get_extracted_data()
        if isinstance(_ed, dict) and _ed.get("template_regions"):
            saved_regions = _ed["template_regions"]
            break

    sheet_data = None
    template_regions = None
    if job.schema_id:
        try:
            tpl = db.query(ColumnTemplate).filter(
                ColumnTemplate.id == int(job.schema_id)
            ).first()
            if tpl and tpl.description:
                raw = json.loads(tpl.description)
                if isinstance(raw, dict) and ("cells" in raw or isinstance(raw.get("sheets"), list)):
                    sheet_data = raw
                    template_regions = saved_regions or (_analyse_template_regions(raw) if "cells" in raw else None)
        except Exception as e:
            print(f"[EXPORT] Template load error: {exc_brief(e)}", flush=True)

    if not sheet_data and getattr(settings, "NO_TEMPLATE_USES_STRUCTURE", False):
        # Run T1: the owner's switch - a no-template job's default download
        # is the structure layout; a job nothing can be laid out for falls
        # through to the ordinary sheet below
        resp = _organized_export(job, doc_results, storage, current_user, quiet=True, sheets=sheets)
        if resp is not None:
            return resp
    # RUN T19: one document as before; several, each written alone and put
    # together as blocks on one sheet or as one sheet each (excel_download)
    from app.services.excel_download import build_results_workbook
    wb = build_results_workbook(doc_results, sheet_data, template_regions, openpyxl,
                                provenance=provenance, audit=include_audit,
                                show_filename=not is_demo_user(current_user),
                                demo=is_demo_user(current_user), sheets=sheets)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    from app.services.excel_cells import _is_draft
    draft = "_DRAFT" if _is_draft(doc_results) else ""
    return StreamingResponse(buf, headers={
        "Content-Disposition": f'attachment; filename="job_{job_id}_results{draft}.xlsx"',
        "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    })


def _needs_ocr(doc_result) -> bool:
    from app.services import perception_store as PS
    perc = PS.stored(doc_result) or {}
    # RUN T17: or words read by OCR that were never read a second time
    return any(p.get("needs_ocr") or p.get("pictures") or (not p.get("_second_read") and any(
        w.get("origin") == "ocr" and not w.get("unverified_header") for w in p.get("words") or []))
        for p in perc.get("pages") or [])


def _organized_export(job, doc_results, storage, current_user, quiet=False, renderer="regular",
                      sheets="combined"):
    """Run R, Part 2 (v1): each document's pages laid out as printed
    (docs/ORGANIZED_LAYOUT_SPEC.md). Read from the stored source files; a
    document whose file is gone or has no text layer is listed, not lost.

    It reads the page, never the extraction, so a template is no reason to
    refuse it: refusing templated jobs (v1's scope) answered 400 for every
    templated job on staging (job 141). When NOT ONE document can be laid
    out there is no workbook worth downloading, and the answer is a 422
    naming why, per document, as a code the UI turns into words."""
    # Run T1, 3h: laid out by the STRUCTURE engine from each record's
    # stored page words (the uploaded file only for records stored before
    # them). The engine never calls the model here.
    from app.services.excel_organized import SOURCE_MISSING, structure_result
    from app.services.excel_cells import _add_review_legend
    demo = is_demo_user(current_user)
    paths, sources = [], []
    try:
        for i, d in enumerate(doc_results, 1):
            name = f"document {i}.pdf" if demo else (d.original_filename or d.filename or f"document {i}")
            path = None
            if d.s3_key and (not getattr(d, "perception_json", None) or _needs_ocr(d)):
                # no stored words, or stored pages a scan holds that were not
                # read by OCR at job time (Run T2, 4): the file is read again
                path = storage.get_local_path(d.s3_key)
            if path is not None:
                paths.append(path)
            sources.append((name, d, path))
        wb, laid_out, missed = structure_result(sources, renderer=renderer, sheets=sheets)
    finally:
        for p in paths:
            storage.release(p)
    if laid_out == 0 and quiet:
        return None                       # the caller writes its own sheet
    if laid_out == 0:
        codes = {code for _n, code, _w in missed}
        code = codes.pop() if len(codes) == 1 else ("source_missing" if SOURCE_MISSING in codes
                                                     else "no_text_layer")
        print(f"[EXPORT] organized: job {job.id}: nothing laid out ({sorted({c for _n, c, _w in missed})})",
              flush=True)
        raise HTTPException(status_code=422, detail={
            "code": code,
            "message": "No document in this job could be laid out from its pages.",
            "documents": [{"name": n, "code": c, "reason": w} for n, c, w in missed],
        })
    _add_review_legend(wb, doc_results, demo=demo)
    buf = io.BytesIO()
    from app.services import excel_ignore        # RUN T20 P5: identifiers without Excel's marker
    excel_ignore.save(wb, buf)
    buf.seek(0)
    return StreamingResponse(buf, headers={
        "Content-Disposition": f'attachment; filename="job_{job.id}_'
                               f'{"as_printed" if renderer == "as_printed" else "organized"}.xlsx"',
        "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    })


@router.get("/jobs/{job_id}/export/zip")
def export_job_zip(
    job_id: int,
    provenance: bool = True,
    include_audit: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Export each document as a separate Excel file, bundled into a ZIP.
    `include_audit` as for the single workbook (Run C, C2)."""
    try:
        import openpyxl
    except ImportError:
        raise HTTPException(status_code=500, detail="openpyxl not installed.")

    import zipfile

    job = _get_job_or_404(job_id, current_user, db, "job.export")
    demo_audit.record(db, current_user, demo_audit.EXPORT, job_id=job_id,
                      detail={"kind": "zip"})

    # As above: no provenance, and no temp name on the files inside the ZIP.
    demo = is_demo_user(current_user)
    if demo:
        provenance = False
    doc_results = (
        db.query(DocumentResult)
        .filter(DocumentResult.job_id == job_id)
        .order_by(DocumentResult.id)
        .all()
    )
    if not doc_results:
        raise HTTPException(status_code=404, detail="No results found.")

    # FIX 4: single source of truth — prefer the region analysis saved at
    # extraction time so export cannot diverge from extraction.
    saved_regions = None
    for _d in doc_results:
        _ed = _d.get_extracted_data()
        if isinstance(_ed, dict) and _ed.get("template_regions"):
            saved_regions = _ed["template_regions"]
            break

    sheet_data = None
    template_regions = None
    if job.schema_id:
        try:
            tpl = db.query(ColumnTemplate).filter(
                ColumnTemplate.id == int(job.schema_id)
            ).first()
            if tpl and tpl.description:
                raw = json.loads(tpl.description)
                if isinstance(raw, dict) and ("cells" in raw or isinstance(raw.get("sheets"), list)):
                    sheet_data = raw
                    template_regions = saved_regions or (_analyse_template_regions(raw) if "cells" in raw else None)
        except Exception as e:
            print(f"[EXPORT] Template load error: {exc_brief(e)}", flush=True)

    zip_buf = io.BytesIO()
    any_draft = False
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for doc in doc_results:
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Results"

            if sheet_data:
                from app.services.excel_template import add_format_notes, write_template_workbook
                format_notes = write_template_workbook(wb, ws, [doc], sheet_data, openpyxl, template_regions,
                                                       provenance=provenance, audit=include_audit,
                                                       show_filename=not demo)
            else:
                _write_flat_table(ws, [doc], openpyxl,
                                  show_filename=not demo, audit=include_audit)
            _add_review_legend(wb, [doc], demo=demo)
            if sheet_data:
                add_format_notes(wb, format_notes)

            # Use the original filename without extension as the Excel filename
            # — except for a demo, where the stored name is a temp name and
            # would become the name of the file the investor downloads.
            from app.services.excel_cells import _is_draft
            draft = "_DRAFT" if _is_draft([doc]) else ""
            any_draft = any_draft or bool(draft)
            if demo:
                excel_name = f"document_{len(zf.namelist()) + 1}_extracted{draft}.xlsx"
            else:
                base = doc.filename.rsplit(".", 1)[0] if "." in doc.filename else doc.filename
                excel_name = f"{base}_extracted{draft}.xlsx"

            excel_buf = io.BytesIO()
            wb.save(excel_buf)
            zf.writestr(excel_name, excel_buf.getvalue())

    zip_buf.seek(0)
    safe_name = f"job_{job_id}_documents{'_DRAFT' if any_draft else ''}.zip"
    return StreamingResponse(zip_buf, headers={
        "Content-Disposition": f'attachment; filename="{safe_name}"',
        "Content-Type": "application/zip",
    })


# ==============================================================================
# STYLE HELPERS
# ==============================================================================


# ==============================================================================
# JOB ROUTES
# ==============================================================================

@router.get("/jobs", response_model=list[JobListItem])
def list_jobs(limit: int=50, offset: int=0, status_filter: Optional[str]=None,
              db: Session=Depends(get_db), current_user: User=Depends(get_current_user)):
    from app.core.permissions import job_scope
    q = db.query(ExtractionJob).order_by(ExtractionJob.created_at.desc())
    scope = job_scope(current_user)          # all | tenant | own
    if scope == "tenant":
        q = q.filter(ExtractionJob.client_id == current_user.client_id)
    elif scope == "own":
        q = q.filter(ExtractionJob.user_id == current_user.id)
    # ...and a demo user sees only what happened after the history cutoff. This
    # is the History page's list and the only list of jobs the app has.
    q = filter_demo_history(current_user, q)
    if status_filter:
        q = q.filter(ExtractionJob.status == status_filter)
    jobs = q.offset(offset).limit(limit).all()
    return [JobListItem.model_validate(j).model_copy(
                update={**_job_states(db, j.id), **_job_now(j), **_job_page_choice(j)})
            for j in jobs]


def _job_page_choice(job) -> dict:
    """RUN T19: the page choice the job was started with, as stored and in
    words ("pages 1, 2, 5 of 6"); nothing for a job that read every page."""
    from app.services.uploads import page_choice_of, page_choice_text
    choice = page_choice_of(job)
    return {"page_choice": choice, "page_choice_text": page_choice_text(choice)}


def _job_register(job, db) -> dict:
    """RUN T19: the job ran with a REGISTER template (one table and nothing
    else): its documents are the rows of that table in Download Excel, and the
    one-sheet / own-sheet switch does not split them. False for every other
    job (and for a template that cannot be read)."""
    from app.services.excel_download import is_register
    try:
        if not str(job.schema_id or "").isdigit():
            return {"register_template": False}
        tpl = db.query(ColumnTemplate).filter(ColumnTemplate.id == int(job.schema_id)).first()
        grid = json.loads(tpl.description) if tpl and tpl.description else None
        return {"register_template": is_register(grid)}
    except Exception as e:
        print(f"[JOBS] template not looked at ({type(e).__name__})", flush=True)
        return {"register_template": False}


def _job_now(job) -> dict:
    """RUN T18: what a running job is doing now (waiting, reading page x of
    y, waiting for the model); its stored message when it says nothing."""
    if job.status not in ("pending", "processing"):
        return {}
    import job_progress
    now = job_progress.text(job.id)
    return {"progress_message": now} if now else {}


def _job_states(db, job_id) -> dict:
    """Run A, A4/A8: the document states and the page ledger of one job,
    derived from its stored results (nothing is stored on the job row)."""
    from app.core import review as R
    states = {"READY": 0, "NEEDS_REVIEW": 0, "NEEDS_ATTENTION": 0, "FAILED": 0}
    processed = total = 0
    failed_pages, ledgered = [], False
    for d in db.query(DocumentResult).filter(DocumentResult.job_id == job_id).all():
        ed = d.get_extracted_data()
        ed = ed if isinstance(ed, dict) else {}
        st = R.document_state(ed, failed=not ed)
        states[st] = states.get(st, 0) + 1
        pages = (ed.get("diagnostics") or {}).get("pages")
        if isinstance(pages, dict) and pages:
            ledgered = True
            for n, p_state in pages.items():
                total += 1
                if p_state in ("processed", "processed_empty"):
                    processed += 1
                else:
                    failed_pages.append(f"{d.filename} p.{n}")
    return {"document_states": states,
            "needs_attention": states["NEEDS_ATTENTION"],
            "pages_processed": processed if ledgered else None,
            "pages_total": total if ledgered else None,
            "pages_failed": failed_pages[:50]}


@router.get("/jobs/{job_id}", response_model=JobStatus)
def get_job(job_id: int, db: Session=Depends(get_db), current_user: User=Depends(get_current_user)):
    job = _get_job_or_404(job_id, current_user, db)
    return JobStatus.model_validate(job).model_copy(
        update={**_job_states(db, job.id), **_job_now(job), **_job_page_choice(job),
                **_job_register(job, db), "files": _job_files(db, job.id)})


def _job_files(db, job_id) -> list:
    """RUN T17: each file of the batch that is done, once (a file can hold
    several documents: the worst of their states is the file's)."""
    from app.core import review as R
    worst = ("done", "check", "attention", "failed")
    out: dict = {}
    for d in (db.query(DocumentResult).filter(DocumentResult.job_id == job_id)
              .order_by(DocumentResult.id).all()):
        ed = d.get_extracted_data()
        st = R.document_state(ed if isinstance(ed, dict) else {}, failed=not ed)
        st = {"READY": "done", "NEEDS_REVIEW": "check", "NEEDS_ATTENTION": "attention"}.get(st, "failed")
        key = d.s3_key or d.original_filename or d.filename
        was = out.setdefault(key, {"name": d.original_filename or d.filename, "state": st})
        was["state"] = max(was["state"], st, key=worst.index)
    return list(out.values())


class _StoredSource(_IncomingUpload):
    """A source file already in storage under an earlier job (Run Q, UI1).
    Read from storage on every `read()`, so a re-run holds one file's bytes
    at a time, exactly as an upload does."""

    __slots__ = ("_storage", "_key")

    def __init__(self, filename, storage, key):
        super().__init__(filename)
        self._storage, self._key = storage, key

    async def read(self) -> bytes:
        data = self._storage.get_bytes(self._key)
        if data is None:
            raise HTTPException(status_code=409, detail=(
                "The files of this job are no longer stored (deleted or past "
                "retention). Upload them again to extract them."))
        return data


@router.post("/jobs/{job_id}/rerun", response_model=ExtractUploadResponse, status_code=202)
async def rerun_job(
    job_id: int,
    body: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    storage=Depends(get_storage),
):
    """Run Q, UI1: extract a finished job's stored files again as a NEW job.

    `{"template_id": <id> | null}` - another template, or none. The original
    job, its results, its review marks and its download are not touched; the
    new job goes through the ordinary upload path (`_start_extraction_job`:
    the same validation, quota, tenant and template checks).
    """
    try:
        check_uploads_enabled(current_user)
    except HTTPException as exc:
        demo_audit.record(db, current_user, demo_audit.UPLOAD_REFUSED,
                          detail=demo_audit.refusal_detail(exc))
        raise
    job = _get_job_or_404(job_id, current_user, db, "job.upload")
    if getattr(job, "deleted_at", None):
        raise HTTPException(status_code=409, detail=(
            "This job was deleted; its files are gone. Upload them again."))
    if job.status in ("pending", "processing"):
        raise HTTPException(status_code=409, detail="This job is still running.")
    raw_tid = (body or {}).get("template_id")
    try:
        template_id = int(raw_tid) if raw_tid not in (None, "") else None
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="template_id must be a number or null")
    seen, sources = set(), []
    for d in (db.query(DocumentResult).filter(DocumentResult.job_id == job.id)
              .order_by(DocumentResult.id).all()):
        key = d.s3_key
        if not key or key in seen:
            continue
        seen.add(key)
        sources.append(_StoredSource(d.original_filename or d.filename or Path(key).name,
                                     storage, key))
    if not sources:
        raise HTTPException(status_code=409, detail=(
            "The files of this job are no longer stored (deleted or past "
            "retention). Upload them again to extract them."))
    # RUN T19: a re-run reads the pages the job read (its stored choice, by
    # file name), through the same check as an upload
    from app.services.uploads import page_choice_payload
    return await _start_extraction_job(
        sources,
        requested_client_id=job.client_id,
        template_id=template_id,
        options=None,
        selected_pages=page_choice_payload(job, [s.filename for s in sources]),
        db=db,
        current_user=current_user,
        storage=storage,
    )

@router.get("/jobs/{job_id}/results", response_model=list[DocumentResultResponse])
def get_job_results(job_id: int, doc_type: Optional[str]=None, needs_review: Optional[bool]=None,
                    db: Session=Depends(get_db), current_user: User=Depends(get_current_user)):
    _get_job_or_404(job_id, current_user, db)
    q = db.query(DocumentResult).filter(DocumentResult.job_id==job_id)
    if doc_type: q = q.filter(DocumentResult.document_type==doc_type)
    if needs_review is not None: q = q.filter(DocumentResult.needs_review==needs_review)
    docs = q.all()
    docs.sort(key=lambda d: (
        (d.original_filename or d.filename or "").casefold(),
        _document_index(d),
        d.id,
    ))
    return [DocumentResultResponse(
        id=d.id, job_id=d.job_id, filename=d.filename,
        original_filename=d.original_filename or d.filename,
        document_type=d.document_type, overall_confidence=d.overall_confidence,
        extracted_data=d.get_extracted_data(),
        validation_errors=d.validation_errors, validation_warnings=d.validation_warnings,
        needs_review=d.needs_review, reviewed=d.reviewed, reviewed_by=d.reviewed_by,
        model_used=d.model_used, tokens_used=d.tokens_used or 0,
        latency_ms=d.latency_ms or 0, created_at=d.created_at, **_cost_of(d),
    ) for d in docs]


def _cost_of(d) -> dict:
    """RUN T17: a stored document's real cost, from its recorded model calls."""
    from app.services.job_worker import doc_cost_of
    ed = d.get_extracted_data()
    c = doc_cost_of(ed if isinstance(ed, dict) else {}, None, 0)
    if not c["calls"] or c["unpriced_calls"]:
        return {"cost_usd": None, "cost_models": sorted(c["by_model"])}
    return {"cost_usd": c["usd"], "cost_models": sorted(c["by_model"])}


@router.get("/jobs/{job_id}/inferred-templates")
def get_inferred_templates(job_id: int, db: Session = Depends(get_db),
                           current_user: User = Depends(get_current_user)):
    """Phase 3 — the templates the engine designed for a job that ran without
    one, as payloads POST /api/templates accepts directly ("save this as a
    template").

    One entry per distinct shape, not per document: documents that inferred the
    same shape share a template, and the entry says how many used it.
    """
    _get_job_or_404(job_id, current_user, db)
    docs = db.query(DocumentResult).filter(
        DocumentResult.job_id == job_id).order_by(DocumentResult.id).all()

    out = {}
    for d in docs:
        ed = d.get_extracted_data()
        if not isinstance(ed, dict):
            continue
        inferred, grid = ed.get("inferred_template"), ed.get("inferred_grid")
        if not (isinstance(inferred, dict) and isinstance(grid, dict)):
            continue
        sig = ed.get("shape_signature") or "shape"
        if sig in out:
            out[sig]["document_count"] += 1
            out[sig]["documents"].append(d.filename)
            continue
        try:
            for p in [str(_engine_dir), str(_backend_dir), str(_project_dir)]:
                if p not in sys.path:
                    sys.path.insert(0, p)
            from shape_inference import saveable_template
            from app.services.template_structure import words_only
            inferred, grid = words_only(inferred, grid)
            payload = saveable_template(inferred, grid)
        except Exception as e:
            print(f"[TEMPLATE] could not build saveable template: {exc_brief(e)}", flush=True)
            continue
        out[sig] = {"shape_signature": sig, "document_count": 1,
                    "documents": [d.filename], "template": payload,
                    "fields": inferred.get("fields", []),
                    "tables": inferred.get("tables", []),
                    "totals": inferred.get("totals", [])}
    return list(out.values())


# ══════════════════════════════════════════════════════════════════════════════
# EDITS — addressed by SLOT, never by label
# ══════════════════════════════════════════════════════════════════════════════
#
# A value lives at a slot (`extracted_fields[ref]`, or a cell of a `*_rows`
# row). `extracted_data` is a label-keyed PROJECTION of the field slots for
# display. The grid used to edit the projection, by label, and replace the
# whole document; the template writer reads the slots, so every edit was
# silently absent from the download (since 1076e05). Two slots can share a
# label (a matrix template: `Principal` under 2023 and under 2024), and a label
# cannot say which one was meant.
#
# So an edit names a slot. Every copy of the value moves together — the slot,
# the projection, the confidence map — and the edit is MARKED, so the writer
# never presents a typed value under the quote of the words it replaced.


@router.put("/jobs/{job_id}/docs/{doc_id}")
def update_document(job_id: int, doc_id: int, payload: DocumentUpdateRequest,
                    db: Session=Depends(get_db), current_user: User=Depends(get_current_user)):
    _get_job_or_404(job_id, current_user, db, "job.review")
    doc = db.query(DocumentResult).filter(DocumentResult.id==doc_id, DocumentResult.job_id==job_id).first()
    if not doc: raise HTTPException(status_code=404, detail="Document not found")
    stored = doc.get_extracted_data() or {}
    stored = stored if isinstance(stored, dict) else {}
    ed = _reconcile_edits(stored, payload.extracted_data)
    _save_edit(doc, ed, current_user, db, stored=stored)
    return {"message": "Updated", "doc_id": doc_id, "extracted_data": ed}


@router.patch("/jobs/{job_id}/docs/{doc_id}/fields/{ref}")
def edit_field(job_id: int, doc_id: int, ref: str, payload: FieldEditRequest,
               db: Session=Depends(get_db), current_user: User=Depends(get_current_user)):
    """Edit ONE field slot, addressed by its cell reference."""
    import copy
    _get_job_or_404(job_id, current_user, db, "job.review")
    doc = db.query(DocumentResult).filter(DocumentResult.id==doc_id, DocumentResult.job_id==job_id).first()
    if not doc: raise HTTPException(status_code=404, detail="Document not found")
    stored = doc.get_extracted_data() or {}
    if not isinstance(stored, dict) or ref not in _field_refs(stored):
        raise HTTPException(status_code=404,
                            detail=f"This document has no field at {ref!r}")
    ed = copy.deepcopy(stored)
    _edit_field(ed, stored, ref, payload.value)
    _save_edit(doc, ed, current_user, db, stored=stored)
    return {"message": "Updated", "doc_id": doc_id, "ref": ref, "extracted_data": ed}


@router.patch("/jobs/{job_id}/docs/{doc_id}/rows/{table}/{row}")
def edit_cell(job_id: int, doc_id: int, table: str, row: int, payload: CellEditRequest,
              db: Session=Depends(get_db), current_user: User=Depends(get_current_user)):
    """Edit ONE table cell, addressed by table name, row index and column.

    Run A, A6: the review panel used to save a cell by sending back its whole
    copy of the document, and the server took that copy as the base, so a
    review mark or another edit made since the copy was fetched was silently
    undone. This reads the STORED row and changes one cell of it."""
    import copy
    _get_job_or_404(job_id, current_user, db, "job.review")
    doc = db.query(DocumentResult).filter(DocumentResult.id==doc_id, DocumentResult.job_id==job_id).first()
    if not doc: raise HTTPException(status_code=404, detail="Document not found")
    stored = doc.get_extracted_data() or {}
    if not isinstance(stored, dict):
        raise HTTPException(status_code=404, detail="This document has no stored result")
    ed = copy.deepcopy(stored)
    _edit_cell(ed, table, row, payload.column, payload.value)
    _save_edit(doc, ed, current_user, db, stored=stored)
    return {"message": "Updated", "doc_id": doc_id, "table": table, "row": row,
            "column": payload.column, "extracted_data": ed}

@router.post("/jobs/{job_id}/docs/{doc_id}/approve")
def approve_document(job_id: int, doc_id: int,
                     db: Session=Depends(get_db), current_user: User=Depends(get_current_user)):
    _get_job_or_404(job_id, current_user, db, "job.review")
    doc = db.query(DocumentResult).filter(DocumentResult.id==doc_id, DocumentResult.job_id==job_id).first()
    if not doc: raise HTTPException(status_code=404, detail="Document not found")
    from app.core import review as R
    stored = doc.get_extracted_data() or {}
    stored = stored if isinstance(stored, dict) else {}
    open_ = R.attention_open(stored)
    if open_:
        # Run A, A5: approval can never set a completeness reason aside.
        raise HTTPException(status_code=409, detail={
            "message": (f"{len(open_)} completeness reason(s) are still open on "
                        f"this document; settle each one in review first."),
            "open": [{"id": a.get("id"), "text": a.get("text")} for a in open_]})
    owed = R.summarise(R.export_values(stored))["needs_review"]
    if owed:
        # Run G, G4: approve is NOT a second, weaker review. It confirms a
        # document that review has settled; it never settles values itself.
        raise HTTPException(status_code=409, detail={
            "message": (f"{owed} value(s) on this document still need review; "
                        f"accept, correct or mark each one empty, or mark the "
                        f"document reviewed, before approving."),
            "open": []})
    # The one review state: the same document mark `POST .../review` writes.
    from app.api.routes.review import ReviewMark, mark_reviewed
    mark_reviewed(job_id, doc_id, ReviewMark(scope="document"), db, current_user)
    return {"message": "Approved", "doc_id": doc_id}

@router.delete("/jobs/{job_id}")
def cancel_job(job_id: int, db: Session=Depends(get_db), current_user: User=Depends(get_current_user)):
    """Cancel a pending or running job (owner, or an admin in scope). The job
    thread stops at its next checkpoint — before the next file, between pages
    of the file it is reading, before the next model call — discards the file
    it was in the middle of, keeps the files that finished, and lists every
    unfinished file as cancelled. A second cancel is a no-op that says so."""
    job = _get_job_or_404(job_id, current_user, db, "job.cancel")
    if job.status == "cancelled":
        return {"message": "Already cancelled", "job_id": job_id,
                "already_cancelled": True, "status_reason": job.status_reason}
    if job.status not in ("pending","processing"):
        raise HTTPException(status_code=400, detail=f"Cannot cancel job with status '{job.status}'")
    who = "its owner" if job.user_id == current_user.id else "an administrator"
    job.status = "cancelled"
    job.completed_at = datetime.utcnow()
    job.set_mark("status_reason", f"Cancelled by {who} (user {current_user.id})")
    job.progress_message = "Cancelling: stopping before the next page or file."
    db.commit()
    print(f"[JOB] cancel requested for job {job_id} by user {current_user.id}", flush=True)
    return {"message": "Cancelled", "job_id": job_id, "already_cancelled": False,
            "status_reason": job.status_reason}

@router.delete("/jobs/{job_id}/data")
def delete_job_data(job_id: int, confirm: bool = False, db: Session=Depends(get_db),
                    current_user: User=Depends(get_current_user)):
    """Hard delete: the job's files, page readings and results go; the job
    record stays, marked deleted (`core/job_lifecycle.purge_job`). The job's
    own user, a tenant admin of its firm, or a platform admin; another firm's
    job is 404. `?confirm=true` is required — an explicit second step, since
    nothing can bring the data back."""
    from app.core.job_lifecycle import RUNNING, PurgeIncomplete, purge_job
    from app.core.permissions import can
    job = _get_job_or_404(job_id, current_user, db)
    if not (can(current_user, "job.delete", job) or job.user_id == current_user.id):
        raise HTTPException(status_code=403, detail="Not permitted for this role")
    if not confirm:
        raise HTTPException(status_code=400,
                            detail="Deleting cannot be undone: repeat with ?confirm=true.")
    if job.status in RUNNING:
        raise HTTPException(status_code=409,
                            detail="The job is still running: cancel it first, then delete.")
    try:
        return purge_job(db, job, current_user)
    except PurgeIncomplete as e:
        raise HTTPException(status_code=500,
                            detail=f"{e.args[0]} stored files could not be deleted; "
                                   "nothing was marked deleted — retry.")


@router.get("/usage")
def get_usage(client_id: Optional[str] = None, db: Session = Depends(get_db),
              current_user: User = Depends(get_current_user)):
    """This month's pages and the firm's limit (core/usage.py). A firm's
    administrator sees its own firm, whatever it names; the platform admin
    names the firm. Anyone else: 403."""
    from app.core.permissions import can
    from app.core.usage import usage
    if not can(current_user, "stats.view"):
        raise HTTPException(status_code=403, detail="Not permitted for this role")
    if can(current_user, "tenant.all"):
        if not client_id:
            raise HTTPException(status_code=400, detail="Name the firm: ?client_id=")
        return usage(db, client_id)
    return usage(db, current_user.client_id)


def _get_job_or_404(job_id, current_user, db, action="job.view"):
    """The job, if the caller may see it and do `action` to it.

    A job outside the caller's scope (`permissions.sees_job`) answers 404 "Job
    not found", the same as a missing id, so another firm's ids cannot be
    probed; a job in scope whose action the role does not hold answers 403.
    """
    from app.core.permissions import can, sees_job
    job = db.query(ExtractionJob).filter(ExtractionJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    # A job the history cutoff hides does not exist for a demo account —
    # the same answer as a job that really does not exist. Hiding it from the
    # list but serving it by id would leave it reachable from a bookmark or a
    # stale poll, and its results and its export with it.
    if job_hidden_by_cutoff(current_user, job):
        raise HTTPException(status_code=404, detail="Job not found")
    if not sees_job(current_user, job):
        raise HTTPException(status_code=404, detail="Job not found")
    if not can(current_user, action, job):
        raise HTTPException(status_code=403, detail="Not permitted for this role")
    return job
