"""
DocAgent v2 — Pydantic Schemas
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


# ─── Auth ─────────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: "UserResponse"

class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    display_name: str
    email: Optional[str]
    role: str
    client_id: Optional[str]
    is_active: bool
    #: What this user's role may do (`permissions.permissions_of`), for the UI
    #: to hide controls; the server checks every request regardless.
    permissions: list[str] = []
    #: The account still has a one-time password (`auth.is_one_time`): the UI
    #: sends the user to choose their own before anything else.
    must_change_password: bool = False
    #: Is this user's tenant one of DEMO_CLIENT_IDS? Computed per response from
    #: the configured list, NEVER stored: the demo is a deployment setting, and
    #: a column would let a row disagree with the variable that actually gates
    #: the behaviour. False whenever the variable is unset, which is the
    #: shipped default.
    is_demo: bool = False
    #: Overnight H2: set ONLY by a password change, which revokes every other
    #: token of the account — the caller's new one, so this device stays in.
    access_token: Optional[str] = None
    expires_in: Optional[int] = None

#: A firm id is used verbatim as its storage prefix (core/storage.py
#: `_tenant_segment`), so it must already be a safe path segment: two ids that
#: normalised to one segment would share files.
CLIENT_ID_PATTERN = r"^[A-Za-z0-9](?:[A-Za-z0-9._-]{0,98}[A-Za-z0-9])?$"
#: An update may also send "" (the platform admin removing a tenant; the route
#: decides whether the caller may).
CLIENT_ID_OR_EMPTY = r"^(?:|[A-Za-z0-9](?:[A-Za-z0-9._-]{0,98}[A-Za-z0-9])?)$"


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    display_name: str = Field(..., min_length=1, max_length=200)
    email: Optional[str] = None
    password: str = Field(..., min_length=6)
    role: str = Field(default="client", pattern="^(admin|client|reviewer)$")
    client_id: Optional[str] = Field(default=None, pattern=CLIENT_ID_PATTERN)
    #: The password is a temporary one the admin will hand over: the user must
    #: replace it at first sign-in.
    must_change_password: bool = False

class UserUpdate(BaseModel):
    display_name: Optional[str] = None
    email: Optional[str] = None
    password: Optional[str] = None
    #: company_admin stays assignable here only (legacy, SQL-era role).
    role: Optional[str] = Field(default=None,
                                pattern="^(admin|client|reviewer|company_admin)$")
    client_id: Optional[str] = Field(default=None, pattern=CLIENT_ID_OR_EMPTY)
    is_active: Optional[bool] = None
    #: With `password`: a reset to a temporary password the user must replace.
    must_change_password: Optional[bool] = None


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=200)
    new_password: str = Field(..., min_length=12, max_length=200)


# ─── Jobs ─────────────────────────────────────────────────────────────────────

class JobStatus(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: str
    total_docs: int
    successful: int
    failed: int
    needs_review: int
    client_id: str
    input_source: str
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    total_time_sec: float
    output_file: Optional[str]
    error_message: Optional[str]
    #: Live progress, and how far a cancelled job got.
    progress_message: Optional[str] = None
    user_id: Optional[int] = None
    #: Set after a hard delete (`DELETE /api/jobs/{id}/data`): the record stays
    #: so history adds up, its files and results are gone.
    deleted_at: Optional[str] = None
    #: Why the system ended the job (cancelled by whom, interrupted by restart).
    status_reason: Optional[str] = None
    #: Run A, A4 — per-document state counts ({"READY": n, "NEEDS_REVIEW": n,
    #: "NEEDS_ATTENTION": n, "FAILED": n}), computed from the stored results on
    #: every read. A completed job holding a NEEDS_ATTENTION document is not a
    #: clean success, and the UI says so beside the status.
    document_states: dict = {}
    needs_attention: int = 0
    #: Run A, A8 — pages that ended processed / processed-empty, of all pages
    #: the documents cover. None for jobs stored before the page ledger.
    pages_processed: Optional[int] = None
    pages_total: Optional[int] = None
    pages_failed: list = []
    #: Run R, R5: the template the job ran with (its id, as stored), or None.
    #: Undeclared, the API dropped it and the results page said "No
    #: template" for every templated job.
    schema_id: Optional[str] = None
    #: RUN T17: the files of the batch that are done, in the order they were
    #: saved: [{"name", "state": done | check | attention | failed}]
    files: list = []
    #: RUN T19: the pages the user chose, per file with a subset
    #: ([{"name", "pages": [1, 2, 5], "of": 6}]; [] = every page), and the
    #: same in words ("pages 1, 2, 5 of 6"; None = every page).
    page_choice: list = []
    page_choice_text: Optional[str] = None
    #: RUN T19: the job's template is a register (one table and nothing else):
    #: Download Excel writes its documents as the rows of that table, and the
    #: one-sheet / own-sheet switch does not split them.
    register_template: bool = False

class JobListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: str
    total_docs: int
    successful: int
    failed: int
    needs_review: int
    client_id: str
    input_source: str
    created_at: datetime
    completed_at: Optional[datetime]
    total_time_sec: float
    #: Run Q, Q12: why a failed or partial job failed, as the job detail shows
    #: it - the documents' own reasons or the error class, never their content.
    error_message: Optional[str] = None
    #: RUN T18: what a running job is doing (waiting, reading page x of y)
    progress_message: Optional[str] = None
    user_id: Optional[int] = None
    #: Run R, R5: History names the template each job ran with
    schema_id: Optional[str] = None
    #: Set after a hard delete (`DELETE /api/jobs/{id}/data`): the record stays
    #: so history adds up, its files and results are gone.
    deleted_at: Optional[str] = None
    #: Why the system ended the job (cancelled by whom, interrupted by restart).
    status_reason: Optional[str] = None
    #: Run A, A4 — per-document state counts ({"READY": n, "NEEDS_REVIEW": n,
    #: "NEEDS_ATTENTION": n, "FAILED": n}), computed from the stored results on
    #: every read. A completed job holding a NEEDS_ATTENTION document is not a
    #: clean success, and the UI says so beside the status.
    document_states: dict = {}
    needs_attention: int = 0
    #: Run A, A8 — pages that ended processed / processed-empty, of all pages
    #: the documents cover. None for jobs stored before the page ledger.
    pages_processed: Optional[int] = None
    pages_total: Optional[int] = None
    pages_failed: list = []
    #: RUN T19: the user's page choice (see JobStatus)
    page_choice: list = []
    page_choice_text: Optional[str] = None


# ─── Documents ────────────────────────────────────────────────────────────────

class DocumentResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())
    id: int
    job_id: int
    filename: str
    original_filename: str
    document_type: Optional[str]
    overall_confidence: Optional[str]
    extracted_data: Optional[dict]
    validation_errors: Optional[str]
    validation_warnings: Optional[str]
    needs_review: bool
    reviewed: bool
    reviewed_by: Optional[str]
    model_used: Optional[str]
    tokens_used: int
    #: RUN T17: what the model calls of this document cost, priced per model
    #: that answered; None when the calls were not recorded (an old job)
    cost_usd: Optional[float] = None
    cost_models: list[str] = []
    latency_ms: float
    created_at: datetime

class DocumentUpdateRequest(BaseModel):
    extracted_data: dict


class FieldEditRequest(BaseModel):
    """PATCH /api/jobs/{id}/docs/{doc_id}/fields/{ref} — one field slot, by address."""
    value: str


class CellEditRequest(BaseModel):
    """PATCH /api/jobs/{id}/docs/{doc_id}/rows/{table}/{row} — one table cell."""
    column: str
    value: str


# ─── Templates ────────────────────────────────────────────────────────────────

class TemplateColumn(BaseModel):
    """A single column in a template."""
    name: str                                              # Free-form label e.g. "Vendor Name"
    type: str = "Text"                                     # Text | Number | Date | Currency
    order: int = 0                                         # Position (0-based)
    extraction_type: str = "header"                        # "header" | "lineitem"
    # header   = extracted ONCE per document (Invoice #, Vendor, Total)
    # lineitem = extracted for EVERY row (SKU, Price, Qty, Item Description)


class TemplateCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    document_type: str = "invoice"
    description: Optional[str] = None
    columns: list[TemplateColumn]
    is_shared: bool = False


class TemplateUpdate(BaseModel):
    name: Optional[str] = None
    document_type: Optional[str] = None
    description: Optional[str] = None
    columns: Optional[list[TemplateColumn]] = None
    is_shared: Optional[bool] = None


class TemplateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    document_type: str
    description: Optional[str]
    columns: list[TemplateColumn]
    is_default: bool
    is_shared: bool
    created_at: datetime
    # Phase 2a — the template's shape (header rows, label/value columns,
    # repeating bands). Surfaced so the editor can show what the engine
    # believes the template's structure is, and the user can correct it.
    shape: Optional[dict] = None
    # RUN T16: how often this firm used it (the list fills these in)
    used_count: int = 0
    last_used_at: Optional[datetime] = None


# ─── Export ───────────────────────────────────────────────────────────────────

class ExportRequest(BaseModel):
    """POST /api/export/combined — one row per document, fields as columns.

    Every field here is READ. `include_line_items` used to sit alongside them
    and was removed rather than implemented: this export is a flat table of
    scalar fields and emits no line items at all, so the flag could only ever
    describe something the writer cannot produce. The template-shaped export
    (GET /api/jobs/{id}/export) is where line items live.
    """
    job_id: int
    template_id: Optional[int] = None
    # None = every column. Names that match nothing are ignored.
    selected_columns: Optional[list[str]] = None
    # Columns named here lead, in this order; the rest follow unchanged.
    column_order: Optional[list[str]] = None
    # None = every document type.
    doc_types: Optional[list[str]] = None
    include_needs_review_only: bool = False

class ExportPerFileRequest(BaseModel):
    """POST /api/export/perfile — one sheet per document, Field/Value/Confidence."""
    job_id: int
    template_id: Optional[int] = None
    selected_columns: Optional[list[str]] = None
    doc_ids: Optional[list[int]] = None


# ─── Schemas (YAML) ───────────────────────────────────────────────────────────

class SchemaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    client_id: str
    client_name: str
    document_types: list[str]
    created_at: datetime
    updated_at: datetime

class SchemaDetailResponse(SchemaResponse):
    yaml_content: str


# ─── Drive ────────────────────────────────────────────────────────────────────

class DriveFolder(BaseModel):
    id: str
    name: str
    path: Optional[str] = None

class DriveFile(BaseModel):
    id: str
    name: str
    mime_type: str
    size: int
    modified_time: Optional[str]
    is_supported: bool

class DriveFolderContents(BaseModel):
    folders: list[DriveFolder]
    files: list[DriveFile]
    total_files: int
    supported_files: int

class DriveAuthStatus(BaseModel):
    is_configured: bool
    is_authenticated: bool
    auth_url: Optional[str] = None


# ─── Watch Folders ────────────────────────────────────────────────────────────

class WatchFolderCreate(BaseModel):
    folder_id: str
    folder_name: str
    folder_path: Optional[str] = None
    client_id: str
    auto_upload_results: bool = True
    poll_interval_minutes: int = Field(default=5, ge=1, le=60)

class WatchFolderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    folder_id: str
    folder_name: str
    client_id: str
    is_active: bool
    last_checked: Optional[datetime]
    last_file_count: int
    auto_upload_results: bool
    poll_interval_minutes: int
    created_at: datetime


# ─── Admin / Stats ────────────────────────────────────────────────────────────

class SystemStats(BaseModel):
    total_jobs: int
    total_documents: int
    total_users: int
    documents_reviewed: int
    documents_pending_review: int
    high_confidence_docs: int
    jobs_last_7_days: int

class ExtractUploadResponse(BaseModel):
    job_id: int
    message: str
    total_files: int
    status: str = "processing"
