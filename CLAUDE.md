# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

**Companion documents — read these too:**
- `docs/DECISION-LOG.md` — why the engine is the way it is, what was rejected, and what each decision cost. Read before changing extraction behaviour.
- `tests/README.md` — the accuracy harness: gold labels, scorer, runner, cache.
- `docs/TEMPLATE-SHAPE-FUTURE-WORK.md` — the declared-shape migration, deliberately deferred.
- `docs/DEPLOY-RUNBOOK.md` — deployment procedure.
- `docs/ENGINE-RESULT-CONTRACT.md` — the result dict every engine record returns, key by key.
- `docs/OCR-READER-SEAM-DESIGN.md` — scanned pages, the OCR reader seam, the review gates and the reason codes (§12).

**Engine detail docs (moved from this file):**
- `docs/ENGINE-SLOT-EXTRACTION.md` — slot extraction rationale, confidence rules, grounding detail, one-file-many-docs splitting, one region per band
- `docs/ENGINE-TEXT-LAYER.md` — text layer geometry, wrapped-value repair, join rule (D9), inference column reading (I5)
- `docs/ENGINE-ROW-GATES.md` — every gate that drops a row, I4 detail
- `docs/ENGINE-COVERAGE-GATE.md` — R6 coverage gate rationale and rule table
- `docs/ENGINE-MEASURED-LIMITS.md` — accuracy numbers, run A history, known limits
- `docs/ENGINE-MICR.md` — MICR parsing detail
- `docs/ENGINE-NAMING.md` — naming rules, section detection
- `docs/TEST-HARNESS-NOTES.md` — fixture archaeology, known_bug markers
- `docs/BACKEND-MODULES.md` — full backend module descriptions (startup, config, models, storage, auth, LLM routing)

---

## Project Overview

DocAgent v2.0 is a multi-tenant AI-powered document extraction SaaS. PDFs are uploaded, a spreadsheet template's cells are enumerated as addressed slots, Gemini fills each slot and quotes the span it read it from, the spans are verified against pdfplumber text, and the result is written back into the template as Excel. Multi-tenant with `client_id` isolation on every data table, JWT auth, PostgreSQL.

**Production URL**: `https://loving-grace-production.up.railway.app`

---

## Commands

### Backend
```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
# copy .env.example .env and fill in DATABASE_URL, GEMINI_API_KEY, SECRET_KEY
alembic upgrade head          # run DB migrations (only needed on first setup)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend
```powershell
cd frontend
npm install
# create .env.local with: NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev        # dev server on :3000
npm run build      # production build
npm run lint       # ESLint
npm run type-check # TypeScript check (tsc --noEmit)
```

### Docker (PostgreSQL + backend)
```powershell
docker-compose up -d   # PostgreSQL (:5432) + backend (:8000); hot-reload via volume mount
```

### Tests
```powershell
# offline suite (replays cached LLM responses) — all green
backend\.venv\Scripts\python.exe -m pytest

# accuracy run over the 10 labeled gold documents
backend\.venv\Scripts\python.exe -m tests.harness.runner --mode replay
backend\.venv\Scripts\python.exe -m tests.harness.runner --mode replay --no-template
backend\.venv\Scripts\python.exe -m tests.harness.runner --mode record            # live, costs money
backend\.venv\Scripts\python.exe -m tests.harness.runner --mode record --repeat 3 # stability
```

See `docs/TEST-HARNESS-NOTES.md` for fixture archaeology, `known_bug` / `xfail` conventions, and the scenario suite rationale.

### Poppler (required for pdf2image on Windows)
```powershell
winget install poppler   # or add bin/ from https://github.com/oschwartz10612/poppler-windows to PATH
```

---

## THE EXTRACTION ENGINE — READ THIS FIRST

There is **ONE pipeline**:

```
template grid ──> shape ──> slot-directed extraction ──> slot writer
                   ▲
                   └── no template? infer a grid first, then the same path
```

### What was deleted, and must not come back

Phases 2d–3 removed ~2,524 lines. These are gone and must not return:

| Deleted | Where it was | Why it went |
|---|---|---|
| `USE_NEW_EXTRACTOR` flag | `extract.py` | It was a bare `except Exception` that caught *any* engine error, logged one line, and silently completed the request on a different engine producing a different spreadsheet — with nothing recording which engine ran |
| the legacy inline pipeline | `extract.py` | replaced by slot extraction |
| layout / field / CBM extraction routes | `extractor.py` | replaced by slot extraction |
| the three-layer engine (L1/L2/L3) | `extractor.py` | replaced by slot extraction |
| `compute_binding_map` (8-neighbour cell roles) | `extract.py` | replaced by `template_shape.compute_shape` |
| `_understand_template` + `ColumnTemplate.cell_binding_map` | `extract.py`, `templates.py` | a synchronous Gemini call of up to ~300 s inside a template-save HTTP request |
| `ColumnTemplate.shape_json` | `models.py` | a stored copy can silently disagree with a grid that changed |
| `_VALUE_KW` (16 English keywords) | `template_shape.py` | misrouted any template whose value column was headed `2024`, `USD`, `Q4`, a currency symbol, a non-English word, or nothing |

The reasoning for each is in `docs/DECISION-LOG.md`.

### The files that matter

| File | Role |
|---|---|
| `backend/engine/extractor.py` | the single entry point: preprocess → infer if no template → route → `run_slot_extraction`; per-page OCR gates |
| `backend/engine/template_shape.py` | grid → shape; declared regions; `choose_path` (the arithmetic router) |
| `backend/engine/slot_extractor.py` | slot enumeration, the prompt, grounding, confidence, the result contract |
| `backend/engine/shape_inference.py` | no-template: document → inferred template → grid → same path |
| `backend/engine/text_layer.py` | positional evidence: words with x/y; wrapped-value repair; column bands; placement; record spans; AcroForm state |
| `backend/engine/doc_boundaries.py` | one file → many documents, deterministically |
| `backend/engine/form_fields.py` | Run B: fillable-form widgets as labelled entries; slots filled from them are machine-read (DECISION-LOG §25) |
| `backend/engine/aliases.py` | Run B: template labels matched by meaning — small alias table, prompt wording hints, label-wording diagnostics |
| `backend/engine/format_rules.py` | Run B: last-4 must be a printed account suffix; money/date type checks (flag, never coerce) |
| `backend/engine/core/preprocessor.py` | PDF/image → page texts, word lines and per-page origin (native / OCR); selective OCR |
| `backend/engine/ocr_source.py` | the OCR reader seam (Tesseract today) behind the same word-list contract |
| `backend/engine/validators.py` | per-family check registry; `cheque_`, `invoice_`, `bank_`, `payslip_validators.py` register into it |
| `backend/engine/micr.py`, `cheque_regions.py`, `cheque_amounts.py` | cheque-specific MICR parsing, region crops and amount-in-words checks |
| `backend/app/api/routes/extract.py` | the extraction routes (upload, jobs, results, edits, cancel, hard delete, export); re-exports everything below |
| `backend/app/services/*.py` | split out of `extract.py` verbatim (round 13): `job_worker` (the job thread), `excel_slot` / `excel_legacy` / `excel_cells` (**all Excel writers**), `template_parsing`, `vision_prompts`, `result_processing`, `uploads`, `edits`, `prompt_registry` |
| `backend/app/core/permissions.py` | `can(user, action, resource)`: the role matrix as data (platform_admin derived, tenant_admin, company_admin, reviewer, user) |

`extract.py` is **no longer an extraction engine** — it is the routes; job thread and writers live in `app/services/`. Tests that steer the job thread patch `app.services.job_worker`.

### THE ONE RULE (shape)

```
a cell with text in it  =  a STATIC label
an empty cell           =  a SLOT
```

`extractTarget` is read for migration reporting only and never affects the
shape. There is no second way to mark a cell extractable, so there is nothing
that can disagree.

**"Empty" means empty, not absent-from-the-dict (R1).** The editor saves a
SPARSE grid — `applyStyle` writes an entry for every cell in the selection, and
nothing writes one for a cell you leave alone — so presence in `grid["cells"]`
was an artefact of bookkeeping, and *drawing a border was what made a template
extractable*. `_used_range` is the bounding box of cells carrying **text**
(widened to cover declared regions and merges); inside it, absent and empty are
the same thing. **Styling deliberately does not extend the box.** A one-column
box is widened by one, because a label column implies a value column and nothing
else explains a template that is only labels.

**Merges come from `grid["merges"]` (R4).** A covered cell is neither label nor
slot but part of its parent, so a heading merged across `A1:E1` cannot mint a
phantom slot. Per-cell `mergeParent`/`mergeSpan` are still *read* for grids
saved by older editors and are no longer *written* — `bank_statement_101`
carries them under one of its two merges and not the other, which is why the
top-level list has to be the authority.

`compute_shape(grid)` returns:

```python
{"version": 1,
 "header_rows": [9], "label_columns": [0], "value_columns": [1],
 "repeat_bands": [{name, header_row, start_row, end_row, columns, section}],
 "field_slots": [{slot_id, ref, row, col, row_label, col_header, section}],
 "required_columns": 6,        # the widest band — what a path must serve
 "coverage": {...},            # see docs/ENGINE-COVERAGE-GATE.md
 "summary": "…"}               # human line, computed HERE, never in TypeScript
```

**Bands.** A repeating band is **≥2 adjacent static cells with empty rows
beneath**; a two-column band is a label/value pair by construction; a band at
the very bottom of the grid with ≥3 columns is treated as a band and expanded by
the writer, while 2 columns stays ambiguous and is **skipped out loud**.

A band **ends (R3)** at the first row below its header that fills at least **half** its columns or is **trailing** (no blank row follows). Anything else is a row label *inside* the band. Both halves load-bearing — see DECISION-LOG.

**Field slots are decided by COLUMN ROLE (R2), not a left-to-right scan.** A column is a *label column* if some body row has text in it, a *value column* if none does. Three constraints:

- **A value column must be justified** — named by the block's heading row, or immediately right of a label column.
- **The owner is fixed by geometry** — the nearest label column to the left, which must then hold text on that row.
- **A block's heading row** is its first row when it has text in strictly more columns than any row beneath it (matrix signature, not key/value list).

**A field slot has no detectable section.** A section title is either **merged across columns** or **a lone static on the line directly above**; a row that titles a band is not also a field in it.

### R6 — coverage

See `docs/ENGINE-COVERAGE-GATE.md` for the full gate rationale and rule table.

Key standing rules: **shape is never stored** — recomputed every run, costs ~0.2 ms. `POST /api/templates/shape` returns `coverage`, `usable`, `error`; the editor blocks on `coverage["blocking"]` and warns on `coverage["warnings"]`. Do not re-derive the rule in TypeScript — ask the server.

### Declared regions — a template declaring its own tables

`grid["regions"]` (set in the editor by selecting a range and marking it a
table) is read by `_declared_bands` **before** detection; detection then covers
everything undeclared, so the 19 production templates that declare nothing are
unaffected.

- `orientation: "rows"` — headings across the region's first row, one record per row.
- `orientation: "columns"` — headings down the first column, one record per column (**transposed**). Detection cannot express this shape at all: it finds no empty rows beneath and reads the headings as unrelated single fields, silently.

**A declared table needs two columns, in both orientations (R5).** The rows
branch tested `c2 < c1`, true only for a region of NEGATIVE width, so a
one-column region passed and built a single unnamed value column with no label
column to anchor it — the model was asked for one value per row with nothing
saying what the value was, and returned cover-page text. The transposed branch
had always checked `c2 <= c1`. A refused region is reported in
`coverage["skipped"]`, not just logged.

⚠ Regions are absolute `(r1,c1,r2,c2)`. The editor can only edit cells in place
today, so a declaration cannot go stale. **Anyone adding row/column insertion
must shift declarations in the same commit** — the exact arithmetic is in the
box comment in `template_shape.py`. A stale declaration is worse than none: it
points confidently at the wrong cells.

### Path selection is arithmetic, not vocabulary

`choose_path(shape, doc_type, slot_doc_types)` asks one question: how many
columns does this template need (`required_columns`), and can the path serve
that many.

```python
PATH_CAPACITY = {"layout": 2, "field": None, "slot": None}
```

`_SLOT_DOC_TYPES = None` in `extractor.py` means **all document types go to the
slot path**. The `layout`/`field` branches in `choose_path` are unreachable
today and kept only as the capacity argument. `choose_path` returning `error`
means no path fits — the document **fails loudly** with a message saying what to
change, never a blank or partial sheet.

### Slot-directed extraction (`slot_extractor.py`)

See `docs/ENGINE-SLOT-EXTRACTION.md` for full detail on row identity, grounding mechanics, the I11 scalar-prose rule, and the stricter-span rule that was rejected.

**Confidence vocabulary** — defined once in `app/core/confidence.py`. Read that docstring before touching any level:

| level | claim |
|---|---|
| `high` | grounded **and** the USER authored the slot's label. Templated only. |
| `grounded` | grounded, but the MODEL named the slot. The most no-template extraction can honestly claim. |
| `unverified` | no text layer existed — image upload, scanned PDF. Not a measurement. |
| `low` | checked and failed. |
| `edited` | a human typed it in the results grid. |
| `derived` | not printed; total equals column sum, checked by arithmetic. |

**Standing rules:**
- `high` and `grounded` are both "confident" (`CONFIDENT_LEVELS`) — **test membership in that tuple, never `== "high"`**
- Grounding is mandatory; ungrounded ⇒ marked `low` and flagged, never presented as fact
- A number must equal a whole printed number, differing only in notation (whitespace, symbol, separators, parentheses-as-minus). `0.04` does not ground against `$0.04116`
- Document-level gate: >30% low ⇒ whole document flagged for review
- A dropped row raises a `flagged_fields` entry carrying the row's own content; silent deletion is worse than a duplicate

### One file can be many documents (`engine/doc_boundaries.py`)

See `docs/ENGINE-SLOT-EXTRACTION.md` §"One file can be many documents" for the signal-ranking table and measurement details.

Key rule: the splitter **under-splits by construction** — over-splitting loses pages silently, under-splitting is visible. `find_starts(..., report={})` returns `uncertain` for undecided splits (flagged with `possible_multiple_documents`), never guesses.

### One region per band (round-2 I1)

See `docs/ENGINE-SLOT-EXTRACTION.md` §"One region per band" for full detail.

Key rules: pages are stamped at read time as the **FILE page** (`read_page` → `stamp_page`); use `line_page` for any positional check that must not reach across a page (record spans, wrapped values, overprints).

### Every gate that drops a row says so (I4)

See `docs/ENGINE-ROW-GATES.md` for full detail.

Key rules: every row drop raises a `flagged_fields` entry carrying the row's content; ⚠ **gate rule A fires only on DECLARED regions** — detected bands silently drop unheaded columns before they reach the gate.

### A record is not a line

A row's cells were verified against the ONE line the model quoted, which is
right for a table and wrong for a form. `FORM-W2-2023` lays each employee across
four printed lines, the model quotes the first two, and the values on the others
were reported ungrounded — correct, and marked `low`. `record_span` runs from
the line this row was read from to the line the NEXT row was read from, so a
cell can be checked against its own record and **can never reach into a
neighbouring one**. Capped at 8 lines.

### Declared rules — a family's checks as data (Part 3.1, `engine/rules.py`)

A template may carry `rules` (on its grid): `sum_equals`, `equals`,
`product`, `range`, `regex`, `id_type`, `date_order`, `count_matches`,
`currency_same`, `required_if`, naming values by the template's own labels
(`Subtotal`, `items.Amount`, `-Discount`, `Tax?`). They run through the
validator registry under `ANY` and obey the same three outcomes as coded checks;
reasons `rule_failed:<name>` / `rule_unreadable:<name>` (`reason_text` strips
the name into the label). An ambiguous amount or date is UNREADABLE; a value
with NO digit in a sum (`aaaaaa`) FAILS. A wrongly stated rule is UNREADABLE
at run time and **blocks the template save** (`coverage.blocking`); the editor
carries `rules` through a save it cannot edit. Guide: `docs/ADDING-A-DOCUMENT-FAMILY.md`.

⚠ **A `regex` must be in the SAFE SUBSET** (`engine/safe_regex.py`): no varying quantifier inside a repeated group, no alternation inside one, no backreference/lookaround, at most 3 variable-length quantifiers, ≤1,000 RE2 instructions; values over 512 chars are UNREADABLE. Every match runs on **RE2** (`google-re2`) — never a fallback to `re`. The 2 s per-rule budget is SOFT (overruns by at most one value). RE2's `\d`/`\w`/`\b` are ASCII.

`tolerance`/`min`/`max` must be finite; a tolerance must be 0–1000. A rule
that raises is UNREADABLE on its own; the others still run.

### Stamps and painted-over regions (Part 3.4, `engine/marks.py`)

A stamp LINE (VOID, SPECIMEN, SAMPLE, TEST ONLY, NON-NEGOTIABLE, CANCELLED,
DUPLICATE, COPY) puts `void_marker` on every value; PAID puts `paid_marker`.
The record keeps every value and goes to review — never hidden. A dark
filled rectangle on a native page is a redaction bar: values read from words
beneath it are BLANKED and every empty slot carries `redacted_or_obscured`; a
near-black or grey-washed scan page does the same. ⚠ A blank WHITE page is
not obscured (found by `scripts/run_local_corpus.py`). ⚠ **A bar on a SCAN is
not detected**: two pixel rules for it flagged 6 of 60 test images, all real
cheque photos.

### Selection state (D7)

A field offering options is only answerable if something says which is chosen.
Three cases, and they are not the same:

| the marker is… | behaviour |
|---|---|
| **printed** (`[X]` / `[ ]`) | correct — 9/9, not one unselected option reported |
| **an AcroForm widget** | **recovered from the file.** `acroform_widgets` reads `/AS` (falling back to `/V`) off every `/FT /Btn` widget and `inject_markers` writes `[X]`/`[ ]` into the text at the widget's own x, so it lands before its option. 8/8 |
| **neither** (flattened/scanned; the tick is vector graphics) | **not recoverable.** A prompt rule takes it from 3/7 to 6/7 and costs nothing elsewhere, but a prompt rule is a request, not a guarantee |

Zero of the 60 corpus PDFs carry AcroForm fields, so the fixture is built by
`tests/fixtures/make_fillable_form.py` — committed as a script as well as a PDF
so it can be read and argued with.

### The text layer carries geometry (`engine/text_layer.py`)

See `docs/ENGINE-TEXT-LAYER.md` for full detail on I10/I7 (font-size word grouping), shredded-text detection, wrapped-value repair, the join rule (D9), placement checks (D6), and the inference column-reading rule (I5).

Key standing rules:
- Use `line_page` for any positional check that must not reach across a page — pages are stamped at read time as FILE pages
- **Text a page holds but does not show is never read, by any download** (covered, clipped, white on white; `engine/hidden_text.py`, owner decision N2, RUN T21). Tests that need such text read with `tests/harness/all_glyphs.py`
- **A page needing no repair is returned VERBATIM** — rebuilding untouched pages changes the prompt and invalidates cached answers for nothing
- A misplaced value is kept, not dropped — trading a visible wrong cell for an invisible missing one is not an improvement
- `canonical_value` re-derives the join from the word positions; a value matching no run is returned unchanged (a MICR field, a reformatted number)
- `inferred_label_provenance` is a property of (label, DOCUMENT), never the schema — stored on the schema, batch reuse hands the second statement the first one's quoted lines (DECISION-LOG §19)

### Export style, widths, and notation (D13 / D14 / D8)

- **Style travels with every cell** (D13) — `_apply_cell_style` runs for value cells too; borders/merges/fills carry through. ⚠ **A merge crossing a band is SKIPPED** — the writer expands bands to actual row count, so a merge would land on wrong rows.
- **Column widths run after the writer** (D14) — `_fit_columns` after `ws.max_column` is known; user-set widths win; unset columns fitted to longest cell, clamped 8–60 chars.
- **Number format derived from source string** (D8) — cell holds `7750.0`, displays `$7,750.00`; accounting parentheses survive; identifier text gets no format (routing number is not a quantity).

### Result contract (`DocumentExtractionResult.extracted_data`)

```python
{"document_type", "overall_confidence", "extraction_method": "slot_directed",
 "extracted_fields": {cell_ref: value},          # what the writer places
 "field_provenance": {cell_ref: {source, page, grounded}},  # I2
 "extracted_data":   {row_label: {value, confidence, ref}},
 "slot_map": {"fields": [...], "tables": [...]}, # geometry for the writer
 "<band name>_rows": [ {col_key: value, "_confidence": "high",
                        "_source": quote, "_page": file_page,
                        "_ungrounded": [col_key, ...]} ],        # I2
 "validation": {flagged_count, flagged_fields, confidence_map,
                ungrounded_count, misplaced_count, dropped_row_count,
                empty_row_count, off_schema_key_count,
                regions, unbound_row_count,
                low_confidence_ratio,
                document_needs_review, grounded_count},
 "validation_notes": [...], "needs_review": bool,
 "template_type": "slot",                        # authoritative export routing
 "inferred_template", "inferred_grid", "shape_signature",  # no-template only
 "inferred_label_provenance": {cell_ref: {source, page}},  # I5, no-template only
 "layout_sections": {}, "table_rows": []}        # kept empty for legacy readers
```

⚠ **A band named `table` writes its rows to `table_rows`**, overwriting the empty legacy key. Four of the ten gold templates do this — any reader that skips `table_rows` as "legacy" misses their rows.

⚠ **`flagged_fields` is a list of `{ref, value, reason}` dicts** — one shape from every producer. `_flag_summary` in `extract.py` still tolerates old shapes (a summary line must never be why a document is lost).

See `docs/ENGINE-RESULT-CONTRACT.md` for the full per-key contract.

### No template: inference, not a second engine (`shape_inference.py`)

`_infer_template_data` makes ONE Gemini call that *designs a template*
(`document_type`, `title`, `fields[]`, `tables[{name, columns[], row_count}]`,
`totals[]`). `build_grid` renders it as the same `SheetSaveData` grid the editor
saves, and from there **nothing downstream can tell the difference** — same
`compute_shape`, same `run_slot_extraction`, same writer.

- `signature(inferred)` = sha256 of the casefolded type / fields / table columns
  / totals. Documents with the same signature share ONE sheet and stack;
  different signatures each get their own sheet (`_write_inferred_sheets`).
- `saveable_template()` produces exactly the payload `POST /api/templates`
  accepts. `GET /api/jobs/{id}/inferred-templates` offers it as "save this as a
  template", one entry per distinct shape. Nothing is auto-saved, and nothing is
  auto-reused on a later job.
- An **empty** template (a grid with no labelled cells) is treated as no
  template at all.
- Inference failing is a hard failure with a message, not a silent fallback.

**Batch schema reuse (Phase 8).** `run_extraction(..., batch_schemas=dict)` caches one inferred schema per document type per job; reused schema must fill ≥40% of slots or the document re-infers. Nothing persisted beyond the job.

⚠ **Inference is not fully reproducible** at `temperature=0` — Gemini gives no reproducibility guarantee (no seed). See `docs/ENGINE-MEASURED-LIMITS.md`.

### Images go through the same engine, with one fallback

`_is_image_file` (JPG/PNG/WEBP/TIFF/BMP) routes to `run_extraction` like a PDF:
the preprocessor OCRs the image through the reader seam, so it keeps word
geometry and a page origin of `ocr`, and every value is at most `unverified`
with review required (`docs/OCR-READER-SEAM-DESIGN.md`). **Only when every
engine record fails** does the job fall back to `_extract_image_with_template`,
the older `_build_vision_prompt` → `_process_vision_result` path with
`prompt_registry.py`, which marks every value `unverified` and always sets
`needs_review=True`; that result does not follow the engine result contract
(`docs/ENGINE-RESULT-CONTRACT.md` §5). `_analyse_template_regions`,
`prompt_registry.py` and the form/mixed/table writers exist for that fallback
and for re-exporting legacy jobs.

### Export writers (all in `app/services/excel_*.py`, re-exported by `extract.py`)

`_write_excel` routes on the `template_type` persisted in `extraction_json`:

| `template_type` | writer |
|---|---|
| `slot` | `_write_slot_excel` — the current pipeline, always |
| `structural` | `_write_layout_excel` — legacy jobs only |
| `labeled` / `mixed` | `_write_form_excel` / `_write_mixed_excel` / `_write_table_excel` by `primary_mode` — legacy jobs and the image path |
| absent (pre-`template_type` jobs) | falls back to layout-detection on `layout_sections` |

No template ⇒ `_write_inferred_sheets`, one sheet per distinct `shape_signature`.

`GET /api/jobs/{id}/export` (single workbook) and `/export/zip` (per-file) are
the endpoints. `export.py` additionally serves `POST /api/export/combined` and
`/api/export/perfile`, both openpyxl directly — never the engine's `excel_writer.py`.

**Key rules:** Provenance (audit trail) written only with `?include_audit=true`; fills, comments and the Legend always travel. Each document is a block with a header strip, compacted actual row count. **An export never presents an unresolved value as clean** — unverified/low/flagged cells get fill + comment; `Review status` column; `Legend` sheet on every export; no API switch to disable marks.

### Measured limits

See `docs/ENGINE-MEASURED-LIMITS.md`. Current headline: **98.7% / 98.2%** (templated / no-template), **100%** structure fidelity, **0** invented values, **0** misfiled, **0.0%** defect rate.

⚠ "invented 0" is a measurement of ten documents, not a property of the system — grounding catches values absent from the PDF, but cannot catch a real neighbouring value answering an absent field.

### The MICR band is parsed, not prompted (`engine/micr.py`)

See `docs/ENGINE-MICR.md` for full detail. Key standing rules:

⚠ **Quantity words WIN over identifier words** — `Account Balance` and `Invoice Total` are money; `Account No` and `Invoice Number` are not. A rule that turns quantities into text breaks every sum.

⚠ **Identifiers are not quantities.** A bare digit run with a leading zero, or longer than any amount written without separators, stays **text**. A 6–8 digit identifier in a cell whose label says nothing is read as a number — the label is the only evidence there is.

### Naming: the page first, then the canonical vocabulary

See `docs/ENGINE-NAMING.md` for vocabulary mechanics and section-detection rationale. Four rules, in order:

1. **The document's own printed label wins.** An invoice headed `Bill To:` has a Bill To field.
2. No printed label → take the name from the registry list.
3. Printed label ambiguous about *which* value → prefer the list's precise term.
4. Otherwise `other: <label>`, stripped before it reaches a sheet. Currently 1% of labels.

⚠ The list fixes what things are CALLED, never what gets reported — a closed list with a hole loses the missing value.

### Sections and their totals are computed, not asked for

See `docs/ENGINE-NAMING.md` §"Sections". Still open: per-client schema persistence.

---

## Backend Architecture

See `docs/BACKEND-MODULES.md` for full module descriptions. Key standing rules below.

**Startup order:** `init_db()` → `_run_migrations()` → `ensure_storage_dirs()` → `_bootstrap_admin()` → `_seed_demo_schema()` → `_materialise_schemas()` → `_release_stranded_jobs()`.

⚠ `_release_stranded_jobs()` fails any job left `pending`/`processing`. Assumes ONE instance — Phase 4 Celery reworks this.
⚠ **Schemas must be materialised at boot.** `main.py::_materialise_schemas()` writes them from the DB idempotently. Do not remove it.
⚠ `_run_migrations()` runs idempotent DDL on every boot and **fails loudly** on `ENVIRONMENT=production`. On non-PostgreSQL dialects it logs SKIPPED, not success.

See `docs/BACKEND-MODULES.md` for the full settings table, models detail, auth internals, and LLM routing.

Key settings: `DATABASE_URL` (PostgreSQL in prod), `SECRET_KEY` (placeholder fails production boot), `GEMINI_API_KEY`, `GEMINI_MODEL` (default `gemini-2.5-flash`; replay cache on `gemini-2.5-flash-lite`), `STORAGE_BACKEND` (`local`/`s3`), `ENVIRONMENT` (`production` hardens boot).

Models (`backend/app/models/models.py`): 6 tables — `users`, `extraction_jobs` (status: pending/processing/completed/partial/failed/cancelled), `document_results` (use `get_extracted_data()` / `set_extracted_data()` for `extraction_json`), `column_templates` (stores no derived structure), `watch_folders`, `client_schemas`.

**Auth:** Tenant and template identity come from the JWT, never the request body. Rate limiter: 5 failed attempts = 15 min lockout, in-memory per (IP, username).

**Storage:** key namespace `clients/{client_id}/jobs/{job_id}/…`. ⚠ Reads of missing file return `None`. ⚠ Exports are never stored — rebuilt on every download.

**sys.path:** Always start uvicorn from the `backend/` directory. `LLMRouter.extract()` is the single LLM chokepoint; the test harness installs its record/replay cache there.

---

## Templates

`ColumnTemplate.description` stores the full spreadsheet grid as JSON;
`columns_json` stores `[{name, type, order}, ...]` for simple CRUD. When
`description` parses as a dict with `"cells"`, it is the grid.

### Spreadsheet editor component stack

The template editor is a **custom-built spreadsheet** in
`DocAgentSpreadsheet.tsx`; it uses no spreadsheet library.

- `DocAgentSpreadsheet.tsx` — the active implementation (50×26 canvas grid, custom renderer)
- `TemplateEditor.tsx` — page wrapper: loads the spreadsheet dynamically (SSR-safe), manages name/doc type, calls `POST /api/templates/shape` to show the engine's own shape summary
- `TemplatePreview.tsx` — read-only mini-grid on the Extract page

`SheetSaveData` is the contract between editor and backend:

```typescript
interface TableRegion { type: "table"; r1: number; c1: number; r2: number; c2: number;
                        orientation: "rows" | "columns"; name?: string }
interface SheetSaveData {
  cells: Record<string, Cell>;          // "row,col" → Cell
  colWidths: number[];
  merges: Record<string, { rows, cols }>;
  repeatRows: number[];                 // DERIVED from regions, not authored
  regions?: TableRegion[];              // declared tables
}
```

Serialized to `ColumnTemplate.description` on save, deserialized on load. The
editor deliberately does **not** re-derive the shape in TypeScript — it asks the
server, so the rule has exactly one implementation.

---

## Frontend Architecture

### Routing and pages

Next.js 15 App Router (React 19; dynamic route `params` are a Promise):
- `/login` — auth form → `authApi.login()` → Zustand store + localStorage
- `/extract` — template picker + options + file dropzone + AG Grid results + InsightsPanel
- `/history` — job list with status badges, line-item expansion, download buttons
- `/templates` — create/edit templates with the spreadsheet editor
- `/admin` — user management + system stats; admin only
- `/analytics` — cost/usage charts; admin only

### Auth / API / Extract

- **Auth** (`frontend/lib/auth-store.ts`): Zustand; `da_token` + `da_token_exp` in localStorage; auto-redirect on 401; Analytics + Admin show only for `role === "admin"`.
- **API client** (`frontend/lib/api.ts`): typed axios; `Authorization: Bearer` auto-added; `"graphs"` **filtered out** before request — frontend-only (inline SVG).
- **API proxy** (`app/api/proxy/[...path]/route.ts`): proxies to `BACKEND_URL/api/{path}`; multipart as blob (fetch sets boundary); 502 on error.
- **Extract page**: template picker optional (`startExtract(undefined)`); React Query polling `refetchInterval: 2000ms` while pending/processing.
- **ResultsGrid**: AG Grid; edits `PATCH /api/jobs/{job_id}/results/{doc_id}`; `ConfidenceCell`, `StatusCell`, `TableRowsPanel`.
- **Design tokens** (`app/globals.css`): `--accent #4f46e5`, `--bg #f5f6f8`, `--surface #ffffff`, `--green #059669`, `--amber #d97706`, `--red #dc2626`, `--sidebar-bg #1e2130`; Excel header fill `PatternFill(fgColor="4F46E5")`.

---

## Database Schema Notes

- **`DocumentResult.extraction_json`** — TEXT (JSON string), not a native JSON column, for PostgreSQL/SQLite parity. Always use `get_extracted_data()` / `set_extracted_data()`.
- **`ColumnTemplate.description`** — dual use: legacy description text OR the full grid JSON (current). Valid JSON starting `{` with a `cells` key is the grid. `_parse_template()` detects which.
- **`ClientSchema.yaml_content`** — raw YAML in the DB *and* on disk via `storage.save_schema()`; kept in sync on upload.
- **`WatchFolder.processed_file_ids`** — JSON list of Drive file IDs already processed; prevents re-processing.

---

## Google Drive Integration (`backend/app/api/routes/drive.py`)

Routes: `/api/drive/auth`, `/callback`, `/folders`, `/files`, `/api/watch/*`. `_get_drive()` imports `gdrive.py` via `sys.path`. `_do_watch_check()` uses `FakeDB` to bridge v2 models to legacy `drive_watcher.py`. Watch folders poll every `poll_interval_minutes` (default 5).

---

## Deployment Workflow

Railway (backend) and Vercel (frontend) auto-deploy from `main`, so a change
reaches `main` only after the backend suite (`python -m pytest`), the frontend
type-check and build, and — when extraction behaviour changed — both harness
modes have been run. The procedure, checks and rollback are in
`docs/DEPLOY-RUNBOOK.md`.

---

## Deployment Infrastructure

Railway: `Dockerfile.backend` (`python:3.11-slim`; `uvicorn app.main:app --host 0.0.0.0 --port 8000`); config in dashboard. Vercel: `Dockerfile.frontend` (`node:20-alpine`) or Git integration. Docker Compose (local): PostgreSQL `postgres:14-alpine` + hot-reload volume; Phase 4 Redis/Celery commented out.

---

## Phase Roadmap

- **Phase 1 (current)**: FastAPI + Next.js + PostgreSQL + local storage; background threads for async extraction.
- **Phase 2**: Additional frontend pages — mostly complete.
- **Phase 3**: S3/R2 storage — set `STORAGE_BACKEND=s3` + credentials, no route changes needed.
- **Phase 4**: Celery + Redis — `_run_extraction_sync()` becomes a Celery task; `threading.Thread(...)` becomes `run_extraction.delay(...)`.
- **Phase 5**: Full production deploy.

(Extraction-engine phases 1–7 in this file and `docs/DECISION-LOG.md` are a separate numbering.)

---

## Firms: isolation, onboarding, cost, retention (round 14)

- **Every route is in `tests/http/test_tenant_isolation_all_routes.py`** —
  `ROUTES` (how firm B attacks it with firm A's ids) or `ALLOWLIST` (why it
  holds no firm's data). A new route without a case FAILS the suite. Another
  firm's id must answer exactly like a missing id (404, same body).
- A firm id is used **verbatim** as its storage prefix or refused
  (`storage._tenant_segment`, `schemas.CLIENT_ID_PATTERN`).
- Google Drive is one server-wide credential: `DRIVE_TENANT` names its firm;
  empty = off.
- Firms are created by `scripts/create_tenant.py` or `POST /api/admin/tenants`
  (`core/tenants.py`); the first admin gets a **one-time password** (an `otp$`
  marker on the hash — no column); `get_current_user` refuses everything but
  `/me`, change-password and logout until it is changed.
- `TENANT_MONTHLY_PAGE_LIMIT` / a firm YAML's `monthly_page_limit`
  (`core/usage.py`, the job's `pages` mark); `DATA_RETENTION_DAYS`
  (`core/retention.py`). Both 0 = off. The login limiter keys on (last
  X-Forwarded-For entry, username).
- Operator docs: `docs/OPERATIONS.md`, `docs/ONBOARDING-A-CLIENT.md`,
  `docs/HANDOVER.md`, `docs/CLIENT-DATA-FAQ.md`. Every Settings field must be
  named in OPERATIONS.md (`prepush_check.py` checks).

---

## Common Gotchas

- **Scans and digital documents share ONE layout stage.** Reading is the only scan-specific part: OCR, deskew, confidence, the reading ladder. Once a page's words, lines, rules and pictures are known, the same code builds rows, columns, headings, merges and filters for both. A layout rule may not test `origin == "ocr"`, `page["ocr"]` or `style_unknown`; if a scan lacks an input the rule needs, the READER must provide it (size in em, rules and strokes from pixels, picture areas). Every layout change is checked on both members of the twin pairs (`tests/test_twin_parity.py`); structure differences between twins are faults, reading differences are listed. Ratchets: `tests/test_layout_ocr_lint.py`, `tests/fixtures/twins/ratchet.json`. Detail: `docs/SCAN-PARITY-RULE.md`.

- **Say UTF-8 out loud in every measurement script.** `locale.getpreferredencoding()` is cp1252 here — a bare `open()`, `Path.read_text()`, `subprocess.run(..., text=True)` mangles en/em dashes into U+FFFD. This happened twice and produced false before/after diffs. Use `capture_output=True` + `.stdout.decode("utf-8")` or `encoding="utf-8"`.
- **OCR page images are `PackedImage` (lossless PNG), not PIL images** (`core/preprocessor.py`). `doc.ocr_images[n] = (packed, dpi)`. `OCR_MEMORY_LIMIT_MB` (3072) fails remaining pages once that much memory is added (~34 MB/page).
- **Poppler not installed**: `pdf2image` fails silently; text-based PDFs still work, image-based don't. `winget install poppler` on Windows.
- **"No module named 'extractor'"**: uvicorn must be started from `backend/`, not the project root.
- **A grid from the editor is SPARSE.** Only cells that were typed, styled, merged or pasted are in `grid["cells"]`. Never treat presence as meaning — use `_used_range`.
- **Do not store derived template structure.** Shape is recomputed every run on purpose. `cell_binding_map` and `shape_json` are actively dropped at boot.
- **Do not add a bare `except` fallback around extraction.** That was the `USE_NEW_EXTRACTOR` bug: it turned a visible failure into a silently different spreadsheet. A failure must be a failure.
- **Declared regions are absolute coordinates.** Adding row/column insertion without shifting them in the same commit produces confidently wrong extractions.
- **Template `description`**: if authored in the editor it is JSON, not prose. Do not render it as a description string.
- **Graphs option**: never send `"graphs"` to the backend — it is filtered client-side.
- **Rate limiter is in-memory**: resets on restart; multi-instance deploys need Redis.
- **JWT is stateless**: logout has no server effect; short `ACCESS_TOKEN_EXPIRE_MINUTES` is the only invalidation.
- **`columns_json` format**: can be `["field1", ...]` (legacy) or `[{name, type, order}]` (current). `_parse_columns()` handles both.
- **Alembic is manual**: startup migrations cover additive/idempotent DDL only. New tables and renames need `alembic revision --autogenerate` + `upgrade head`.
- **`company_admin` role**: exists in the DB and RBAC logic, but `UserCreate` only allows `admin|client` — it must be set via `UserUpdate` or SQL.
- **Doc type naming**: the frontend uses `"invoice"` where the prompt registry expects `"sales_invoice"`. Map carefully when adding types.
- **Gold labels are never regenerated from engine output.** If the engine's output shape changes, change `tests/harness/adapter.py` — never `tests/gold/labels/`.
