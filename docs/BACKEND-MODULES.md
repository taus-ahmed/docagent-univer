# Backend Module Details

Moved from CLAUDE.md `## Backend Architecture` section. See CLAUDE.md for the condensed version (startup order, settings table, models table, key rules).

---

## `backend/app/main.py` — app factory + lifespan

Startup order: `init_db()` → `_run_migrations()` → `ensure_storage_dirs()` →
`_bootstrap_admin()` → `_seed_demo_schema()` → `_materialise_schemas()` →
`_release_stranded_jobs()`.

⚠ **`_release_stranded_jobs()` fails any job left `pending`/`processing`.**
Extraction runs on a daemon thread, so it dies with the process — a deploy, a
restart, an OOM kill — and the job row stayed `processing` for ever while the UI
polled it every two seconds. A hung job is worse than a failed one: a failed one
can be retried. Boot is the one moment the answer is certain, because this
process owns no threads yet, so no age threshold is needed or used. **This
assumes ONE instance.** Phase 4 moves extraction to Celery, where the queue owns
liveness; anyone scaling past one worker must rework this in the same commit.

- No default administrator exists. The first administrator is created only when
  both `DOCAGENT_BOOTSTRAP_ADMIN_USERNAME` and
  `DOCAGENT_BOOTSTRAP_ADMIN_PASSWORD` are explicitly supplied; remove the
  password variable immediately after successful bootstrap. Existing
  administrators are never mutated by bootstrap variables.
- Demo schema seeded from `backend/engine/demo_accounting.yaml` as `client_id=demo_001` if `client_schemas` table is empty
- Swagger/ReDoc disabled in production (`ENVIRONMENT=production`)
- `_run_migrations()` runs idempotent PostgreSQL DDL on every boot, before Alembic. **It fails loudly**: any failed statement plus `ENVIRONMENT=production` raises and refuses to serve. On non-PostgreSQL dialects it logs a warning that it was SKIPPED rather than reporting success.
- `Settings._refuse_to_run_production_on_a_known_key` refuses to boot production on a shipped placeholder `SECRET_KEY`.
- `Settings._validate_for_environment` (Part 2.4): `ENVIRONMENT=staging|production` refuses to start on a `SECRET_KEY` under 32 characters, SQLite/localhost `DATABASE_URL`, incomplete s3 settings, a missing Gemini key, open CORS or `TRUSTED_PROXY_COUNT` outside 0–5 — every problem in one message, naming settings, never values (`docs/ENVIRONMENTS.md`). `GET /health` is liveness, `GET /ready` readiness. SIGTERM drains (`app/core/lifecycle.py`, `GRACEFUL_SHUTDOWN_SECONDS`); every request has an `X-Request-ID`; `LOG_FORMAT=json`.
- There is no default administrator: the first one is created from `DOCAGENT_BOOTSTRAP_ADMIN_USERNAME` / `DOCAGENT_BOOTSTRAP_ADMIN_PASSWORD` when none exists (`_bootstrap_admin`); known default passwords are refused.

---

## `backend/app/config.py`

Pydantic `BaseSettings` reading from `.env`. Key settings:

| Variable | Default | Notes |
|---|---|---|
| `DATABASE_URL` | sqlite dev fallback | Use PostgreSQL in prod |
| `SECRET_KEY` | placeholder | JWT signing (HS256); production boot fails on the placeholder |
| `GEMINI_API_KEY` | required | The extraction model |
| `PRIMARY_LLM` | **`gemini`** | the provider tried first; a key of `llm_router.PROVIDERS` |
| `LLM_FALLBACKS` | empty | providers tried after it, comma-separated; none is implemented |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Railway production runs this default (no override); the harness mirrors that. The committed replay cache was recorded on `gemini-2.5-flash-lite` |
| `BATCH_SIZE` | 5 | docs per batch |
| `RATE_LIMIT_DELAY` | 2.0s | delay between LLM calls |
| `MAX_RETRIES` | 3 | per LLM call |
| `STORAGE_BACKEND` | `local` | `local` or `s3` |
| `ENVIRONMENT` | `development` | `production` disables Swagger and hardens boot |

Phase-flagged (not yet active): Redis/Celery (Phase 4), S3/R2 (Phase 3).

---

## `backend/app/models/models.py` — all SQLAlchemy models

6 tables, SQLAlchemy 2.0 style with `DeclarativeBase`:

- **`users`** — `id`, `username`, `password_hash` (`bcrypt-sha256$…`; legacy `salt:sha256` upgraded on login), `role`, `client_id`, `is_active`, `last_login`
- **`extraction_jobs`** — `client_id`, `status` (pending/processing/**completed/partial/failed**/cancelled), `total_docs/successful/failed/needs_review`, `input_source` (upload/drive/folder), `schema_id`, `total_tokens`, `total_cost`, `progress_message`. A terminal status states what the batch **produced**: `completed` = every document returned a result, `partial` = some did, `failed` = none did. A job where every document failed used to report `completed`, which made a total failure indistinguishable from an empty batch
- **`document_results`** — `extraction_json` TEXT (JSON string, not `Column(JSON)`), accessed via `get_extracted_data()` / `set_extracted_data()`; `raw_llm_response`; `overall_confidence` (high/medium/low); `needs_review`, `reviewed`; `latency_ms`, `tokens_used`
- **`column_templates`** — `columns_json` (column list), `description` (full grid JSON), `is_default`, `is_shared`, `client_id`. **Stores no derived structure** — see the comment in the model
- **`watch_folders`** — `folder_id` (Drive ID), `processed_file_ids` (JSON list), `poll_interval_minutes`, `is_active`
- **`client_schemas`** — `client_id` (unique), `yaml_content` (raw YAML), `document_types` (JSON list)

SQLite dev config: WAL journal mode, foreign keys ON. PostgreSQL prod config: pool_size=10, max_overflow=20, pool_pre_ping, pool_recycle=3600.

---

## `backend/app/schemas/schemas.py` — Pydantic API contract

- `UserCreate` / `UserUpdate` / `UserResponse` — user management
- `JobStatus` / `JobListItem` — extraction job state
- `DocumentResultResponse` / `DocumentUpdateRequest` — per-document results; `DocumentUpdateRequest.extracted_data` is the edited dict sent on cell-level edits
- `TemplateCreate` / `TemplateUpdate` / `TemplateResponse` / `TemplateColumn` — template CRUD; `TemplateResponse.shape` carries the freshly computed shape
- `ExportRequest` — `job_id`, `template_id`, `selected_columns`, `column_order`, `doc_types`, `include_line_items`, `include_needs_review_only`
- `SchemaResponse` / `SchemaDetailResponse` — YAML schema listing/detail

---

## `backend/app/core/auth.py`

- `hash_password(pwd)` → `"bcrypt-sha256$<bcrypt(base64(sha256(pwd)))>"`, cost `BCRYPT_ROUNDS` (default 12; tests set 4). A legacy `"salt:sha256(salt+pwd)"` hash still verifies (constant-time compare) and is replaced on the next successful login (`needs_rehash`, `routes/auth.py`); an unknown username spends a dummy verify
- `verify_password(plain, stored)` → splits on `:`, recomputes hash
- JWT payload: `{"sub": str(user.id), "role": user.role, "client_id": user.client_id}`
- `get_current_user` dependency decodes the JWT and loads the user; `get_optional_user` returns None instead of raising; `require_admin` checks `role != "admin"`
- **Tenant and template identity come from the token, never the request body** (`resolve_client_id`, `load_template_for_user` in `extract.py`)

---

## `backend/app/core/storage.py` — one key namespace, two backends

```
clients/{client_id}/jobs/{job_id}/source/{filename}    an uploaded document
clients/{client_id}/jobs/{job_id}/output/{filename}    a generated file
schemas/clients/{client_id}.yaml                       a client's YAML schema
```

Local puts the key under the storage root **verbatim**, so path and key are the
same string. `STORAGE_BACKEND=s3` + credentials switches to any S3-compatible
store (Cloudflare R2 in production) — no route changes.

- **The worker is handed keys, never paths.** A local absolute path is
  meaningless to a separate worker process or a bucket. `_resolve_source` in
  `services/job_worker.py` accepts either, so jobs queued before Phase 8 still run.
- **`client_id` leads every tenant-owned key**, so a scoped bucket credential
  or IAM prefix condition can later enforce what the code enforces now.
- **Keys are built in one place** and validated by `_safe_key` (rejects `..`,
  absolute paths, drive letters, backslashes, empty segments); `_local_path`
  re-checks the *resolved* path is inside the root.
- **Reads of a missing file return None, never raise.** A source that retention
  deleted or an ephemeral disk lost is an ordinary state; the worker turns one
  into a failed *document* with an explanatory message, on the same persistence
  path as any other result, so the job still completes. **Writes raise**
  (`StorageError`) — a write that silently failed leaves a job pointing at a
  key holding nothing.
- `signed_url()` (capped at 1 h; **None** on local, so a never-expiring link
  cannot ship by accident) exists for Phase 11 and is tested, but is not yet
  wired to a route. A job's files are deleted by `core/job_lifecycle.py::
  purge_job` (the whole `job_prefix`), behind `DELETE /api/jobs/{id}/data` and
  the retention purge.

⚠ **Schemas must be materialised at boot.** A schema lives twice: the text in
`client_schemas.yaml_content`, and a copy in storage that `get_schema_path()`
hands the engine. `_seed_demo_schema` returns early whenever the table is
non-empty — always, after the first boot — so on an ephemeral container there
was no YAML on disk from the second deploy onward and **every upload answered
404 "No schema found"**. `main.py::_materialise_schemas()` writes them back
from the database at boot, idempotently. Do not remove it.

⚠ **Exports are never stored.** `save_output` is not called by any route:
`GET /api/jobs/{id}/export` rebuilds the workbook from `extraction_json` on
every download. Nothing is lost on restart, and nothing needed migrating.

---

## `backend/app/api/routes/auth.py` — rate limiter

In-memory, thread-safe (`Lock()`), per (address, username): `_fail_counts` +
`_lockout_until`. 5 failed attempts = 15 min lockout. `_get_client_ip()` takes
the `TRUSTED_PROXY_COUNT`-th `X-Forwarded-For` entry from the right (default 1,
Railway's proxy), else the TCP peer. Stateless JWT — logout is a server no-op.

---

## Engine modules on `sys.path`

`extract.py` and `export.py` inject the engine directory onto `sys.path`:

```python
sys.path.insert(0, _backend_dir)   # backend/
sys.path.insert(0, _engine_dir)    # backend/engine/
sys.path.insert(0, _project_dir)   # project root
```

So `from extractor import run_extraction`, `from template_shape import
compute_shape` and `from connectors.llm_router import LLMRouter` all work.
**Always start uvicorn from the `backend/` directory.** Functions callable from
a request handler before that has happened (`_compute_shape_for_grid`,
`get_inferred_templates`) re-insert the paths themselves.

---

## `engine/config.py` is a compatibility shim

Engine files do `from config import settings`. `engine/config.py` intercepts
that import and re-exports `app.config.settings`. If that fails it falls back to
a `SimpleNamespace` built from env vars. The engine has no `.env` of its own.

---

## LLM routing (`engine/connectors/llm_router.py`)

`LLMRouter.extract()` is the single provider-agnostic chokepoint — every
extraction returns through it, which is where the test harness installs its
record/replay cache.

- Providers are tried in order: `PRIMARY_LLM`, then `LLM_FALLBACKS`. Gemini is
  the only provider implemented, so **there is no fallback today**. A provider
  implements `connectors/base.py::LLMProvider` and is registered in
  `llm_router.PROVIDERS`; an unknown name is logged and ignored.
- Gemini gets `system_instruction` as a separate body field.
- `image_b64` accepts a **string or a list**; Gemini emits one `inlineData`
  part per page image.

`GeminiClient` is pure `urllib.request` — no Google SDK. Auto-discovers a
working model from `CANDIDATES` and caches it in `_good_model`; a
caller-requested `model` is tried first. `responseMimeType=application/json`
forces clean JSON. `temperature=0.1`, no seed — see the reproducibility note
in `docs/ENGINE-MEASURED-LIMITS.md`.
