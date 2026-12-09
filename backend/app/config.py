"""
DocAgent v2 — Configuration
Pydantic-settings based config. All values come from environment variables or .env file.
"""

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Every shipped placeholder for SECRET_KEY. They differ between config.py and
# .env.example, so both are listed rather than compared against one constant —
# a guard that only knows one of them is a guard with a hole in it.
_PLACEHOLDER_SECRETS = frozenset({
    "change-me-in-production-use-openssl-rand-hex-32",
    "change-me-use-openssl-rand-hex-32",
    "changeme",
    "secret",
    "your-secret-key-here",
})

ENVIRONMENTS = ("development", "staging", "production")
_ENV_ALIASES = {"dev": "development", "prod": "production"}
#: variables a hosting platform sets on every deployment. With one present an
#: UNSET ENVIRONMENT is refused: defaulting to development there would boot a
#: live deployment with every production check skipped.
_HOSTED_MARKERS = ("RAILWAY_ENVIRONMENT", "RAILWAY_PROJECT_ID", "RAILWAY_SERVICE_ID",
                   "RENDER", "FLY_APP_NAME", "DYNO", "K_SERVICE")


def _hosted() -> Optional[str]:
    import os
    return next((m for m in _HOSTED_MARKERS if os.environ.get(m)), None)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        # A refusal names the SETTING, never its value: without this pydantic
        # appends `input_value=` — the value, or the whole settings dict for
        # a model-level check — to every start-up error (Review-3 F8).
        hide_input_in_errors=True,
    )

    # ── App ───────────────────────────────────────────────────────────────────
    APP_NAME: str = "DocAgent"
    APP_VERSION: str = "2.0.0"
    #: RUN T19 (0B f): the commit this server was built from, shown by /health
    #: so the owner can see what is live. Railway sets RAILWAY_GIT_COMMIT_SHA;
    #: empty = read from .git when running from a checkout, else "unknown".
    BUILD_COMMIT: str = Field(default="", validation_alias=AliasChoices("BUILD_COMMIT", "RAILWAY_GIT_COMMIT_SHA", "SOURCE_COMMIT"))
    DEBUG: bool = False
    #: development | staging | production — NORMALISED once, by
    #: `_normalise_environment`; everything else reads the stored value.
    ENVIRONMENT: str = Field(default=None, validate_default=True)

    # ── Auth ──────────────────────────────────────────────────────────────────
    SECRET_KEY: str = "change-me-in-production-use-openssl-rand-hex-32"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8  # 8 hours

    # ── Database ──────────────────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql://docagent:docagent@localhost:5432/docagent"
    # Fallback for dev without Postgres:
    # DATABASE_URL: str = "sqlite:///./storage/docagent.db"

    # ── LLM ───────────────────────────────────────────────────────────────────
    GEMINI_API_KEY: str = ""
    # The provider tried first, then each name in LLM_FALLBACKS (comma-
    # separated) in order. Names are the keys of `llm_router.PROVIDERS`;
    # Gemini is the only provider implemented, so the fallback list is empty.
    PRIMARY_LLM: str = "gemini"
    LLM_FALLBACKS: str = ""

    # RUN T17: PINNED to the model T16 and T17 were measured on. Google answers
    # a request for gemini-2.5-flash with this model since December 1, 2026.
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    # Overnight A6: sampling temperature of every EXTRACTION call (slot
    # extraction, its retries and recovery, shape inference, the image path).
    # 0 = as deterministic as the API allows; recorded on every attempt.
    EXTRACTION_TEMPERATURE: float = 0.0
    # Overnight M1: models tried after GEMINI_MODEL answers 404, comma-separated.
    # Empty (the default) = none: a 404 fails the document with the model named.
    GEMINI_MODEL_FALLBACKS: str = ""
    # Overnight M3: per-model request settings, a JSON object
    # {model-prefix: {temperature, thinking, thinking_level, max_output}}
    # overriding gemini_client.MODEL_PROFILES (docs/MODEL_MIGRATION.md).
    GEMINI_MODEL_PROFILES: str = ""
    # Overnight H4: days a raw model response is kept (it repeats SSNs and
    # account numbers); cleared at startup and daily. 0 = never stored.
    RAW_RESPONSE_RETENTION_DAYS: int = 7

    # ── Model-call contract (engine/llm_contract.py) ──────────────────────────
    # Per-attempt HTTP timeout, the overall retry budget for one logical call
    # (sleeps + attempts), the first backoff step, and the attempt cap for
    # transient failures (timeout, 429 rate limit, 5xx).
    LLM_CALL_TIMEOUT_S: float = 120.0
    LLM_RETRY_BUDGET_S: float = 180.0
    LLM_BACKOFF_BASE_S: float = 1.0
    LLM_MAX_ATTEMPTS: int = 3
    # Output cap for one extraction call. On gemini-2.5 THINKING TOKENS COUNT
    # AGAINST THIS CAP; a MAX_TOKENS answer is retried once with a larger cap
    # and a smaller thinking budget. GEMINI_THINKING_BUDGET: empty = the model's
    # own default, an integer = that budget (0 turns thinking off where the
    # model allows it).
    GEMINI_MAX_OUTPUT_TOKENS: int = 8192
    GEMINI_THINKING_BUDGET: Optional[int] = None
    # RUN T9 (stage 7.1): per call type (template inference, the fields call,
    # one page's table rows); empty = GEMINI_THINKING_BUDGET. Left empty: a
    # lower budget is kept only when the probes' values are identical with it,
    # and no live recording was possible to show that.
    GEMINI_THINKING_BUDGET_INFER: Optional[int] = None
    # RUN T14 S3b: every value the T11 live trials (512/1024/2048) changed was
    # judged against the page (tools/t14_s3b_changes.py). FIELDS stays empty:
    # every budget lost printed rows (utah Medicare / Social Security) and
    # wrote a total the page does not print. PAGE 512: no value wrong (a bank statement,
    # the probe with page calls: a two-line record read as one row - better;
    # a total line not repeated as a row - its values are in fields), 14.9 s
    # -> 9.1 s per page call.
    GEMINI_THINKING_BUDGET_FIELDS: Optional[int] = None
    GEMINI_THINKING_BUDGET_PAGE: Optional[int] = 512
    # Thinking budget for structure-plan calls ONLY (default 0: turns thinking
    # off for gemini-2.5 models, where thinking tokens consume the output cap
    # and push a ~300-token plan past MAX_TOKENS). Separate from extraction.
    # 0 = off, None = model default.
    GEMINI_THINKING_BUDGET_PLAN: int = 0
    # USD per 1M tokens keyed by model-name prefix, as JSON, overriding the
    # built-in table: {"gemini-2.5-flash": {"input": 0.30, "output": 2.50}}.
    # Thinking tokens are billed as output.
    LLM_PRICE_TABLE: str = ""
    # Heavy documents (engine/slot_extractor.py, Run A A8): a document of at
    # least PAGE_CALL_MIN_PAGES pages with a table asks for its table rows one
    # PAGE at a time (only pages that print the table's headings or continue
    # it), at most PAGE_CALL_CONCURRENCY calls at once; a failed page is
    # retried alone. 0 turns page-at-a-time calls off.
    # Run T1, Stage 3 (engine/structure_engine.py). NO_TEMPLATE_USES_STRUCTURE:
    # a no-template job's DEFAULT download is the structure layout (compact
    # per-region grids) instead of the inferred-template sheet; off until the
    # owner approves. STRUCTURE_PLANS_AT_EXTRACTION: the job asks the model
    # for a layout PLAN per page (one call per page, cost) and stores it with
    # the document's words; off = the deterministic plan from geometry. The
    # export never calls the model either way.
    NO_TEMPLATE_USES_STRUCTURE: bool = False
    STRUCTURE_PLANS_AT_EXTRACTION: bool = False
    # Run T2, Stage 4: the job OCRs pages whose text layer cannot be trusted
    # while it stores the document's words (Tesseract, the pinned release),
    # so the structure layout of a scan needs no file later. Off = such a
    # page is OCR'd when the Organized export is made, from the stored file.
    STRUCTURE_OCR_AT_EXTRACTION: bool = False
    # RUN T17: the job itself reads the pages of a scan (and reads them the
    # second time) for the Organized and As Printed downloads. False = each
    # download reads them again, as before: slow, and it can time out.
    SCAN_READ_AT_EXTRACTION: bool = True
    # RUN T17: the OCR models are loaded on a thread at boot (about 6 s), so
    # the first scan does not wait for them.
    OCR_WARMUP: bool = True
    # RUN T17: CPU threads of the OCR engine; 0 = the CPUs this container may
    # use, at most 4.
    OCR_THREADS: int = 0
    # RUN T18: scans are read in a process of their own (engine/scan_worker):
    # running out of memory ends that process, never the server. How many:
    # OCR_WORKERS, else what the container's memory holds. False = in the
    # server, as before.
    SCAN_PROCESS: bool = True
    # RUN T18: the most memory (MB) one reading process may use; 0 = its share
    # of the container's, at least 900 and at most 3072.
    SCAN_MEMORY_LIMIT_MB: int = 0
    # RUN T16: who reads a page that is a picture. auto = RapidOCR when it is
    # installed, else Tesseract; rapidocr | tesseract ask for one by name.
    # Measured on 23 blind-set scan pages: figures read right 100.0 % against
    # 74.9 %, and three times as fast (docs/T16_REPORT.md).
    OCR_ENGINE: str = "auto"
    # RUN T16: the model reads a scan from the page picture alone and is not
    # shown the OCR words, so the two readings are independent and can be
    # compared (engine/two_readers.py). Off: the prompt of before T16.
    SCAN_INDEPENDENT_READERS: bool = True
    # RUN T16: at most this many single values in doubt, per document, are
    # asked about once more in other words (engine/second_opinion.py; one
    # billed call per document that has any). 0 = never.
    SECOND_OPINION_SLOTS: int = 0
    # T3 S7: read flat (non-fillable) forms by their drawn boxes.  A flat
    # form is a flattened PDF where every word is a text word (no AcroForm
    # widgets); the box reading assigns each word to the box enclosing it,
    # then splits label (small top-left text) from value (larger body text).
    # Off by default until validated on more form types.
    STRUCTURE_READ_FLAT_FORMS: bool = False
    # RUN T7b: template slots on pages read by OCR are read from the page
    # GEOMETRY first (engine/geometry_slots.py); the model fills only what
    # geometry could not. off | scans (pages read by OCR) | all (every page).
    GEOMETRY_SLOT_FILL: str = "scans"
    # RUN T8 (stage 2): paragraph text (sentences, disclaimers, instructions)
    # and fill-in worksheets are left out of both Organized layouts and
    # listed on Layout check; on: one merged, wrapped cell per paragraph.
    INCLUDE_PARAGRAPHS: bool = False
    # RUN T12 (A10): Regular layout - each detected table and each
    # label/value pair gets a thin border, its heading row a medium one.
    # Off: the Regular sheet is unchanged (no borders added).
    REGULAR_TABLE_BORDERS: bool = False
    PAGE_CALL_MIN_PAGES: int = 6
    # RUN T10: a sized page group's estimated answer is capped at this many
    # output tokens (a 25k-token group outran the 120 s call timeout); the
    # groups are asked at once. 0 = the old budget (60% of the output limit).
    # RUN T14 S1: ON at 12000 - with the page-top lines (T11 S2), the group
    # line carried into each later group and a shifted row word put back, the
    # real vendor list gives identical values (1,266); each group answers ~4k
    # output tokens (one 9.6k-token group timed out at 120 s and was re-asked).
    # 12000 ~ one dense page of a 15-column list: a call well inside the timeout.
    SIZED_GROUP_MAX_TOKENS: int = 12000
    # RUN T14 S5: table rows answered as a list of cell values in column order
    # (no repeated column names). Off: every recorded answer is the object form
    # and turning it on needs a re-recording (docs/OPERATIONS.md).
    COMPACT_ROW_ANSWERS: bool = False
    PAGE_CALL_CONCURRENCY: int = 8   # RUN T9 (stage 7): 4 -> 8, the fields call shares the pool
    # RUN T9 (stage 7.2): the job-level cap - model calls running at once in
    # this process, whatever runs them (files, documents, pages)
    # RUN T10 (stage 2.1): 16 -> 8, and the ONE limit for every model call
    # (inference, fields, pages, retries, plans). A 429 rate limit is waited
    # out outside the slot (Retry-After, else exponential + jitter, capped at
    # RATE_LIMIT_MAX_WAIT_S) and asked again, RATE_LIMIT_TRIES times in all.
    MODEL_CALL_CONCURRENCY: int = 8
    # RUN T18: 5 -> 8 (about two minutes in all), and OUTAGE_TRIES more asks
    # when the model service is down for a moment (HTTP 500, 502, 503, 504).
    RATE_LIMIT_TRIES: int = 8
    OUTAGE_TRIES: int = 3
    RATE_LIMIT_MAX_WAIT_S: float = 60.0
    # RUN T9 (stage 2.3): files of one job read at once, and documents of one
    # file inferred at once (results kept in upload order). 1 = one at a time.
    # RUN T10 (stage 2.4): DOCUMENT_CONCURRENCY is the name now (default 3);
    # INFER_CONCURRENCY is kept as the older name and wins when it is set.
    # Every call of every document still goes through MODEL_CALL_CONCURRENCY.
    INFER_CONCURRENCY: Optional[int] = None
    DOCUMENT_CONCURRENCY: int = 3
    # RUN T10 (stage 2.3): structure-plan calls of one document asked at once
    # (each still takes one MODEL_CALL_CONCURRENCY slot); 1 = one after another.
    PLAN_CALL_CONCURRENCY: int = 8
    # RUN T9 (stage 7.4): model answers kept in this process for a repeated
    # request (same file, template, settings, firm); 0 = off. Never on disk.
    MODEL_RESPONSE_CACHE_SIZE: int = 256
    # Pages rendered as images for the model (200 DPI, then at most 2048 px on
    # the long side). Was a fixed 20.
    PAGE_IMAGE_LIMIT: int = 40

    BATCH_SIZE: int = 5
    RATE_LIMIT_DELAY: float = 2.0
    MAX_RETRIES: int = 3

    # ── File Storage ──────────────────────────────────────────────────────────
    STORAGE_BACKEND: str = "local"  # local | s3
    LOCAL_UPLOAD_DIR: Path = Path("./storage/uploads")
    LOCAL_OUTPUT_DIR: Path = Path("./storage/outputs")
    LOCAL_SCHEMAS_DIR: Path = Path("./storage/schemas")

    # S3 / Cloudflare R2 (Phase 3+)
    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[str] = None
    AWS_REGION: str = "us-east-1"
    S3_BUCKET: Optional[str] = None
    S3_ENDPOINT_URL: Optional[str] = None  # For Cloudflare R2

    # ── Redis / Celery (Phase 4) ───────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    # ── CORS ──────────────────────────────────────────────────────────────────
    # Accepts either name. Production sets CORS_ORIGINS; the codebase has
    # always declared ALLOWED_ORIGINS, and pydantic's extra="ignore" meant the
    # mismatch was silent — the variable looked set and did nothing.
    #
    # Typed as a plain STRING on purpose. pydantic-settings JSON-decodes a
    # list-typed field straight from the environment, BEFORE any validator
    # runs, so `CORS_ORIGINS=https://app.example.com` raises SettingsError at
    # import and the service never boots. Parsing happens in `cors_origins`.
    ALLOWED_ORIGINS: str = Field(
        default="*",
        validation_alias=AliasChoices("ALLOWED_ORIGINS", "CORS_ORIGINS"),
    )

    @property
    def cors_origins(self) -> list[str]:
        """Allowed origins as a list. Accepts a JSON array, a comma-separated
        string, or a single origin. Never raises: a malformed value falls back
        to the permissive default rather than stopping the service."""
        raw = (self.ALLOWED_ORIGINS or "").strip()
        if not raw:
            return ["*"]
        if raw.startswith("["):
            try:
                import json as _json
                parsed = _json.loads(raw)
                if isinstance(parsed, list) and parsed:
                    return [str(x).strip() for x in parsed if str(x).strip()]
            except Exception:
                pass
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        return parts or ["*"]

    # ── File Limits ───────────────────────────────────────────────────────────
    # Accepts either name, for the same reason as ALLOWED_ORIGINS above:
    # production sets MAX_FILE_SIZE_MB and the code read MAX_UPLOAD_SIZE_MB, so
    # the production value was ignored and the code default happened to match.
    MAX_UPLOAD_SIZE_MB: int = Field(
        default=50,
        validation_alias=AliasChoices("MAX_UPLOAD_SIZE_MB", "MAX_FILE_SIZE_MB"),
    )
    MAX_PDF_PAGES: int = 200
    MAX_IMAGE_PIXELS: int = 50_000_000
    MAX_FILES_PER_BATCH: int = 100

    @field_validator("MAX_UPLOAD_SIZE_MB", "MAX_PDF_PAGES",
                     "MAX_IMAGE_PIXELS", mode="before")
    @classmethod
    def _safe_positive_upload_limits(cls, value, info):
        defaults = {
            "MAX_UPLOAD_SIZE_MB": 50,
            "MAX_PDF_PAGES": 200,
            "MAX_IMAGE_PIXELS": 50_000_000,
        }
        try:
            parsed = int(value)
            return parsed if parsed > 0 else defaults[info.field_name]
        except (TypeError, ValueError):
            return defaults[info.field_name]

    # ── Demo accounts ─────────────────────────────────────────────────────────
    # A comma-separated list of client_ids that get the investor-demo
    # behaviour. EMPTY BY DEFAULT, which is what makes every demo rule OFF for
    # everyone until someone sets the variable: the gate is membership in this
    # list, read from the JWT's own client_id, never a role or a username.
    DEMO_CLIENT_IDS: str = ""
    #: Per-file upload ceiling for a demo client, in megabytes. Separate from
    #: MAX_UPLOAD_SIZE_MB, which still applies to everyone.
    DEMO_MAX_MB: int = 10
    #: How many extraction jobs a demo user may ever start, counted from the
    #: jobs already on their account. A demo is not a subscription.
    DEMO_MAX_UPLOADS: int = 20
    #: Kill switch for the demo's own upload door. TRUE by default, so the
    #: shipped behaviour is unchanged; set it false to run a demo off the
    #: sample documents alone — mid-demo, without a deploy. It does NOT touch
    #: the sample-document endpoints, and it does not apply to anyone whose
    #: client_id is not a demo tenant.
    DEMO_UPLOADS_ENABLED: bool = True
    #: Hide everything a demo account did BEFORE this moment: an ISO-8601
    #: datetime, read as UTC. Unset (the default) hides nothing, and an
    #: unparseable value is ignored with a warning rather than hiding
    #: everything or nothing in silence. It is a VIEW, not a delete: no row is
    #: touched, and a non-demo tenant never sees this filter at all.
    DEMO_HISTORY_CUTOFF: str = ""

    # ── Cost control ──────────────────────────────────────────────────────────
    #: Pages per firm per calendar month (UTC); 0 = unlimited. A firm's own
    #: schema may override it with `monthly_page_limit: N` (core/usage.py).
    TENANT_MONTHLY_PAGE_LIMIT: int = 0

    # ── Retention ─────────────────────────────────────────────────────────────
    #: Days after a job finishes before a daily task hard-deletes it (files,
    #: results; the job record stays, marked deleted). 0 = off (core/retention.py).
    DATA_RETENTION_DAYS: int = 0

    # ── Google Drive ──────────────────────────────────────────────────────────
    #: The ONE firm (client_id) the server's Google Drive credential belongs
    #: to. Drive is a single server-wide OAuth token, so whoever can browse it
    #: sees that Drive: every Drive route, Drive job and watch folder is closed
    #: to every other firm. EMPTY BY DEFAULT = Drive closed to everyone.
    DRIVE_TENANT: str = ""

    # ── Proxies ───────────────────────────────────────────────────────────────
    #: How many proxies in front of the app each APPEND one X-Forwarded-For
    #: entry (Railway's edge = 1). The login limiter trusts the entry the
    #: farthest of them appended — the N-th from the right — and ignores every
    #: entry before it, which the caller wrote. 0 = trust no header (the TCP
    #: peer). Fewer entries than N also falls back to the peer.
    TRUSTED_PROXY_COUNT: int = 1

    # ── Additional options ────────────────────────────────────────────────────
    #: Model calls the options may make per job (the written summary; the
    #: categorization fallback asks once per table). Each also counts as one
    #: page toward the firm's monthly limit (core/usage.py).
    OPTION_MAX_CALLS_PER_JOB: int = 20

    # ── Shutdown ──────────────────────────────────────────────────────────────
    #: Seconds a SIGTERM gives running jobs to finish the file they are on
    #: (app/core/lifecycle.py); also uvicorn's --timeout-graceful-shutdown.
    #: Keep it below the platform's own stop timeout.
    GRACEFUL_SHUTDOWN_SECONDS: int = 60

    # ── Logs ──────────────────────────────────────────────────────────────────
    #: "text" (default) or "json" — one JSON object per line for a log drain
    #: (app/core/observability.py). Every record carries the request id.
    LOG_FORMAT: str = "text"

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @field_validator("ENVIRONMENT", mode="before")
    @classmethod
    def _normalise_environment(cls, v):
        """ONE spelling of ENVIRONMENT, decided here (Review-3 F8).

        `Production` and ` production ` passed the strict checks — which
        lower-cased and stripped their own copy — while `is_production` and
        the HSTS header compared the raw string, so a deployment could be
        validated as production and then serve as something else. The value
        is stripped and lower-cased once, `dev`/`prod` are spelled out, and
        the normalised value is what is stored.

        Unknown values refuse to start (the value is never echoed: a mistyped
        variable can hold anything). Unset or empty means development on a
        workstation, and refuses to start on a hosting platform."""
        env = "" if v is None else str(v).strip().lower()
        env = _ENV_ALIASES.get(env, env)
        if not env:
            marker = _hosted()
            if marker:
                raise ValueError(
                    f"ENVIRONMENT is not set, and this is a hosted deployment "
                    f"({marker} is set): set ENVIRONMENT to production or staging "
                    f"(or development, deliberately). See docs/ENVIRONMENTS.md.")
            return "development"
        if env not in ENVIRONMENTS:
            raise ValueError(f"ENVIRONMENT must be development, staging or production "
                             f"(got an unknown value of {len(env)} characters)")
        return env

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    @model_validator(mode="after")
    def _validate_for_environment(self):
        """FAIL FAST on a deployment that is missing something it needs
        (Part 2.4). ENVIRONMENT selects strictness:

          development (alias dev)  nothing refused — a fresh checkout runs
          staging, production      every rule below; one message lists every
                                   problem, naming the SETTING, never its value

        Rules: SECRET_KEY at least 32 characters and not a shipped
        placeholder; DATABASE_URL set, not SQLite and not the shipped
        localhost default; STORAGE_BACKEND=s3 needs S3_BUCKET and both
        credentials; the primary model provider's key (gemini) set; explicit
        CORS origins (not empty, not "*"); TRUSTED_PROXY_COUNT between 0 and 5.
        Local storage in production is WARNED, not refused: it works, and loses
        uploads at every deploy (docs/OPERATIONS.md).

        DECISION (Part 2.4): the key length is now enforced in staging and
        production, reversing the earlier warn-only choice — check the live
        key's length before deploying (docs/RELEASE-CHECKLIST.md)."""
        env = self.ENVIRONMENT                   # normalised by its validator
        if env == "development":
            return self
        problems = []
        key = (self.SECRET_KEY or "").strip()
        if len(key) < 32 or key.casefold() in _PLACEHOLDER_SECRETS \
                or "change" in key.casefold():
            problems.append("SECRET_KEY must be at least 32 characters and not a "
                            "placeholder (openssl rand -hex 32)")
        db = (self.DATABASE_URL or "").strip()
        if not db or db.startswith("sqlite") or "localhost" in db or "127.0.0.1" in db:
            problems.append("DATABASE_URL must point at the deployment's PostgreSQL "
                            "(not SQLite, not localhost)")
        if (self.STORAGE_BACKEND or "local") == "s3":
            missing = [n for n in ("S3_BUCKET", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY")
                       if not str(getattr(self, n, "") or "").strip()]
            if missing:
                problems.append("STORAGE_BACKEND=s3 needs " + ", ".join(missing))
        elif env == "production":
            import warnings
            warnings.warn("STORAGE_BACKEND=local in production: uploaded files are "
                          "lost at every deploy (docs/OPERATIONS.md)", stacklevel=2)
        if str(self.PRIMARY_LLM or "gemini").strip().lower() == "gemini" \
                and not str(self.GEMINI_API_KEY or "").strip():
            problems.append("GEMINI_API_KEY must be set (PRIMARY_LLM=gemini)")
        origins = (self.ALLOWED_ORIGINS or "").strip()
        if not origins or origins == "*" or "*" in [o.strip() for o in origins.split(",")]:
            problems.append("ALLOWED_ORIGINS (or CORS_ORIGINS) must list the frontend's "
                            "origin(s) explicitly")
        names = {str(self.PRIMARY_LLM or "").strip().lower()} | {
            n.strip().lower() for n in str(self.LLM_FALLBACKS or "").split(",")}
        if "stub" in names:
            problems.append("PRIMARY_LLM/LLM_FALLBACKS names the 'stub' provider, "
                            "which is for development only")
        try:
            tpc = int(self.TRUSTED_PROXY_COUNT)
        except (TypeError, ValueError):
            tpc = -1
        if not 0 <= tpc <= 5:
            problems.append("TRUSTED_PROXY_COUNT must be a whole number from 0 to 5")
        if problems:
            raise ValueError(f"ENVIRONMENT={env} cannot start:\n  - " + "\n  - ".join(problems)
                             + "\nSee docs/ENVIRONMENTS.md.")
        return self

    @model_validator(mode="after")
    def _refuse_stub_outside_development(self):
        """The fake model provider (PRIMARY_LLM / LLM_FALLBACKS = stub,
        engine/connectors/stub_client.py) answers from the document text with
        no model at all. It exists for offline demos and UI tests; in staging
        or production it would hand clients made-up extractions, so the app
        refuses to start (Part A1)."""
        names = {str(self.PRIMARY_LLM or "").strip().lower()} | {
            n.strip().lower() for n in str(self.LLM_FALLBACKS or "").split(",")}
        env = self.ENVIRONMENT
        if "stub" in names and env in ("staging", "production"):
            raise ValueError(
                "PRIMARY_LLM/LLM_FALLBACKS names the 'stub' provider, which is "
                f"for development only, and ENVIRONMENT={env}. Remove it.")
        return self

    @model_validator(mode="after")
    def _refuse_to_run_production_on_a_known_key(self):
        """A production deployment must not boot on a published signing key.

        SECRET_KEY signs every JWT. It has a default so that a fresh checkout
        runs, and that default is in this repository — so a production deploy
        that forgets the variable signs tokens with a key anyone can read, and
        anyone can then mint an admin token. Nothing in the app's behaviour
        would look wrong.

        This fires at import, not at request time, and only when
        ENVIRONMENT=production. Development and tests are untouched: a missing
        key there is a convenience, not a vulnerability.

        Deliberately NOT enforcing a minimum length. A short key is weaker than
        a long one, but a length rule could refuse a deployment that is
        currently working and secret, which is a worse failure than the one it
        prevents. Weak-but-secret is warned about; published is refused.
        """
        if not self.is_production:
            return self
        key = (self.SECRET_KEY or "").strip()
        if not key or key.casefold() in _PLACEHOLDER_SECRETS \
                or "change-me" in key.casefold() or "changeme" in key.casefold():
            raise ValueError(
                "SECRET_KEY is missing or is the placeholder shipped in this "
                "repository, and ENVIRONMENT=production.\n"
                "Every JWT would be signed with a key that is public, so "
                "anyone could mint an admin token.\n"
                "Set a real one:  SECRET_KEY=$(openssl rand -hex 32)"
            )
        if len(key) < 32:
            import warnings
            warnings.warn(
                f"SECRET_KEY is only {len(key)} characters. HS256 keys should "
                f"be at least 32 (openssl rand -hex 32). Not refused, because "
                f"it may be secret and in use — but it should be rotated.",
                stacklevel=2,
            )
        return self

    def ensure_storage_dirs(self):
        """Create local storage directories if they don't exist."""
        self.LOCAL_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        self.LOCAL_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        self.LOCAL_SCHEMAS_DIR.mkdir(parents=True, exist_ok=True)
        Path("./storage/schemas/clients").mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
