"""
DocAgent v2 — Template Routes
GET    /api/templates          — list templates
POST   /api/templates          — create template
GET    /api/templates/{id}     — get single template
PUT    /api/templates/{id}     — update template
DELETE /api/templates/{id}     — delete template
"""

import json
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.core.demo import is_demo_user
from app.core.permissions import can, require
from app.models import get_db, User, ColumnTemplate
from app.schemas.schemas import TemplateCreate, TemplateUpdate, TemplateResponse, TemplateColumn

router = APIRouter(prefix="/api/templates", tags=["templates"])


@router.get("", response_model=list[TemplateResponse])
def list_templates(
    document_type: str = None,
    q: str = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # A platform admin sees everything
    if can(current_user, "tenant.all"):
        query = db.query(ColumnTemplate)
    else:
        # User sees:
        # 1. Their own templates
        # 2. Default system templates (is_default=True)
        # 3. Shared templates from THEIR OWN company only
        #
        # EXCEPT on a demo account, which sees (1) and (3) and no system
        # defaults it does not own. `is_default` is a visible-to-everyone flag,
        # so every template anyone ever marked default would otherwise turn up
        # in the demo's picker — our own test fixtures in an investor's screen
        # share. A default the demo client OWNS still shows, through (1).
        visible = ColumnTemplate.user_id == current_user.id
        if current_user.client_id:
            # No tenant shares nothing: a None client_id would otherwise match
            # every super-admin template, which also has none.
            visible = visible | ((ColumnTemplate.is_shared == True)
                                 & (ColumnTemplate.client_id == current_user.client_id))
        if not is_demo_user(current_user):
            visible = visible | (ColumnTemplate.is_default == True)
        query = db.query(ColumnTemplate).filter(visible)

    if document_type:
        query = query.filter(ColumnTemplate.document_type == document_type)
    if q:
        query = query.filter(func.lower(ColumnTemplate.name).contains(q.lower()))
    found = query.order_by(ColumnTemplate.created_at.desc()).all()
    used = _usage(db, current_user, [t.id for t in found])
    return [_to_response(t, used.get(str(t.id))) for t in found]


def _usage(db, user, ids) -> dict:
    """RUN T16: {template id: (times used, last time)} from the jobs of the
    user's OWN firm (a shared default used elsewhere says nothing here)."""
    from app.models import ExtractionJob
    if not ids:
        return {}
    q = db.query(ExtractionJob.schema_id, func.count(ExtractionJob.id), func.max(ExtractionJob.created_at)).filter(
        ExtractionJob.schema_id.in_([str(i) for i in ids]))
    if not can(user, "tenant.all"):
        q = q.filter(ExtractionJob.client_id == user.client_id)
    return {s: (n, last) for s, n, last in q.group_by(ExtractionJob.schema_id).all()}


@router.get("/{template_id}", response_model=TemplateResponse)
def get_template(
    template_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tpl = db.query(ColumnTemplate).filter(ColumnTemplate.id == template_id).first()
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found")

    # super-admin, owner, shared inside the same company, or a default (not
    # to a demo account, whose picker is limited to its own and its client's)
    if can(current_user, "template.view", tpl):
        return _to_response(tpl)
    # Another firm's template answers exactly like a missing one, so its ids
    # cannot be probed (tests/http/test_tenant_isolation_all_routes.py).
    raise HTTPException(status_code=404, detail="Template not found")


@router.post("/shape")
def preview_shape(payload: dict, current_user: User = Depends(get_current_user)):
    """Return the shape the engine derives from a grid, without saving it.

    The editor calls this so the cells it highlights are exactly the cells the
    engine will fill — no more, no less. Re-implementing the rule in the
    frontend would give two answers to the same question, which is what
    removing `extractTarget` was about; this keeps ONE implementation and lets
    the editor show its result.

    Returns the cells as "row,col" keys, matching the grid's own addressing.
    """
    grid = payload.get("grid") if isinstance(payload, dict) else None
    if isinstance(grid, str):
        try:
            grid = json.loads(grid)
        except Exception:
            grid = None
    asked = grid
    if isinstance(grid, dict) and isinstance(grid.get("sheets"), list):
        import app.services.paths  # noqa: F401  (engine on sys.path)
        from template_sheets import flatten, sheets_of
        grid = flatten(grid) if sheets_of(grid) else None      # RUN T16: every sheet
    if not (isinstance(grid, dict) and isinstance(grid.get("cells"), dict)):
        return {"field_cells": [], "band_cells": [], "field_count": 0,
                "band_count": 0, "summary": "", "coverage": {},
                "usable": False, "error": "not a grid"}

    try:
        from app.api.routes.extract import _compute_shape_for_grid
        shape = _compute_shape_for_grid(grid) or {}
        from template_shape import choose_path, is_usable, one_table
    except Exception as e:
        print(f"[TEMPLATE] shape preview failed: {type(e).__name__}", flush=True)
        return {"field_cells": [], "band_cells": [], "field_count": 0,
                "band_count": 0, "summary": "", "coverage": {},
                "usable": False, "error": str(e)[:200]}

    field_cells = [f"{f['row']},{f['col']}" for f in shape.get("field_slots") or []]
    band_cells, bands = [], []
    for b in shape.get("repeat_bands") or []:
        if b.get("orientation") == "columns":
            # Transposed: the fillable cells are the record COLUMNS, one row
            # per declared field. The heading column stays static.
            band_cells.extend(
                f"{f['row']},{c}"
                for f in b.get("fields") or []
                for c in range(b["start_col"], b["end_col"] + 1))
            headers = [f["header"] for f in b.get("fields") or []]
        elif b.get("record_rows"):                # RUN T18: a record of several rows
            band_cells.extend(f"{b['start_row'] + c['dr']},{c['col']}" for c in b["columns"])
            headers = [c["header"] for c in b["columns"]]
        else:
            band_cells.extend(
                f"{r},{c['col']}"
                for r in range(b["start_row"], b["end_row"] + 1)
                for c in b["columns"])
            headers = [c["header"] for c in b["columns"]]
        bands.append({"name": b["name"], "header_row": b.get("header_row", 0),
                      "start_row": b["start_row"], "end_row": b["end_row"],
                      "orientation": b.get("orientation", "rows"),
                      "declared": bool(b.get("declared")),
                      **({"record_rows": b["record_rows"]} if b.get("record_rows") else {}),
                      "c1": min([c["col"] for c in b.get("columns") or []], default=b.get("header_col", 0)),
                      "c2": max([c["col"] for c in b.get("columns") or []], default=b.get("end_col", 0)),
                      "columns": headers})
    return {
        "field_cells": field_cells,
        "band_cells": band_cells,
        "field_count": len(field_cells),
        "band_count": len(band_cells),
        "bands": bands,
        "required_columns": shape.get("required_columns", 0),
        "summary": shape.get("summary", ""),
        # RUN T17: several documents become one continuous table
        "one_table": one_table(grid, shape),
        # R6 — what the engine understood and what it had to leave behind, so
        # the editor can refuse a save the engine cannot act on and warn about
        # a partial one. The numbers are the ENGINE's; re-deriving them in
        # TypeScript would give two answers to the same question, which is what
        # retiring `extractTarget` was about.
        "coverage": shape.get("coverage") or {},
        "usable": is_usable(shape),
        "error": None if is_usable(shape) else choose_path(shape).get("error"),
        # Run D, D13: regions the engine may misread, in plain words. Shown in
        # the editor when saving; a save is never blocked by them.
        "template_warnings": _warnings_for(grid, shape),
        # RUN T18: the same things, each beside the cell it is about
        "notes": _notes_for(asked),
        # RUN T16: tables the sheet looks like it has, for the editor's card
        "suggestions": _suggestions_for(grid),
        # RUN T19 (0B): typed cells that look like one document's data; they
        # are not copied into results unless the person keeps them
        "looks_like_data": _data_cells_for(asked),
    }


def _data_cells_for(grid) -> list:
    """`template_structure.data_cells` of every sheet, as [{sheet, key, text}];
    never raising."""
    try:
        from app.services.template_structure import data_cells
        from template_sheets import sheets_of
        return [{"sheet": i, "key": k, "text": str(v)[:80]}
                for i, (_n, g) in enumerate(sheets_of(grid)) for k, v in data_cells(g).items()]
    except Exception as e:
        print(f"[TEMPLATE] data cells unavailable ({type(e).__name__})", flush=True)
        return []


@router.post("/import")
def import_template(file: UploadFile = File(...),
                    keep: bool = Form(False),
                    current_user: User = Depends(require("template.create"))):
    """RUN T16, phase 4: the template a client's own Excel or CSV file would
    make, for the preview. Nothing is saved and the file is not kept. A file
    that holds data gives its labels and headings only (RUN T18); `keep`
    leaves every cell as it is typed."""
    from app.services.template_import import MAX_BYTES, ImportRefused, import_file
    data = file.file.read(MAX_BYTES + 1)
    try:
        return import_file(file.filename or "", data, keep=keep)
    except ImportRefused as e:
        raise HTTPException(status_code=422, detail=str(e), headers={"X-Error-Code": f"template_import_{e.code}"})
    except Exception as e:
        print(f"[TEMPLATE] import failed: {type(e).__name__}", flush=True)
        raise HTTPException(status_code=422, detail=(
            "This file could not be read as a template. Please save it again in Excel as .xlsx, or start blank."))


@router.post("/preview")
def preview_findings(payload: dict, current_user: User = Depends(get_current_user)):
    """RUN T16: what a grid will do, one plain sentence each (the import
    preview asks again after "this is wrong")."""
    grid = payload.get("grid") if isinstance(payload, dict) else None
    if not isinstance(grid, dict):
        raise HTTPException(status_code=422, detail="not a template grid")
    from app.services.template_import import findings
    try:
        return {"findings": findings(grid)}
    except Exception as e:
        print(f"[TEMPLATE] preview failed: {type(e).__name__}", flush=True)
        raise HTTPException(status_code=422, detail="the template could not be checked")


@router.post("/analyze")
def analyze_template(payload: dict, current_user: User = Depends(get_current_user)):
    """RUN T7: what each cell of a template grid IS - label, slot, table
    header, table body, section title, static - which regions are tables and
    which are forms (with a confidence and the reason in plain words), and
    the problems the user can fix. Computed from the engine's own shape
    (`template_shape.compute_shape`), never a second rule. A multi-sheet grid
    is answered sheet by sheet. Reads nothing stored."""
    grid = payload.get("grid") if isinstance(payload, dict) else None
    if isinstance(grid, str):
        try:
            grid = json.loads(grid)
        except Exception:
            grid = None
    ok = isinstance(grid, dict) and (isinstance(grid.get("cells"), dict)
                                     or isinstance(grid.get("sheets"), list))
    if not ok:
        raise HTTPException(status_code=422, detail="not a template grid")
    try:
        import app.services.paths  # noqa: F401  (engine on sys.path)
        from template_analysis import analyze
        return analyze(grid)
    except Exception as e:
        print(f"[TEMPLATE] analyze failed: {type(e).__name__}", flush=True)
        raise HTTPException(status_code=422, detail="the grid could not be analysed")


def _suggestions_for(grid) -> list:
    """`table_suggest.suggestions`, never raising."""
    try:
        from table_suggest import suggestions, written
        return written(grid, suggestions(grid))
    except Exception as e:
        print(f"[TEMPLATE] suggestions unavailable ({type(e).__name__})", flush=True)
        return []


def _notes_for(grid) -> list:
    """`template_shape.cell_notes` of every sheet, never raising."""
    try:
        from template_shape import cell_notes
        from template_sheets import sheets_of
        return [{**n, "sheet": i} for i, (_n, g) in enumerate(sheets_of(grid)) for n in cell_notes(g)]
    except Exception as e:
        print(f"[TEMPLATE] notes unavailable ({type(e).__name__})", flush=True)
        return []


def _warnings_for(grid, shape) -> list:
    """`template_shape.template_warnings`, never raising."""
    try:
        from template_shape import template_warnings
        return template_warnings(grid, shape)
    except Exception as e:
        print(f"[TEMPLATE] warnings unavailable ({type(e).__name__})", flush=True)
        return []


@router.post("", response_model=TemplateResponse, status_code=201)
def create_template(
    payload: TemplateCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require("template.create")),
):
    existing = db.query(ColumnTemplate).filter(
        ColumnTemplate.user_id == current_user.id,
        ColumnTemplate.name == payload.name,
        ColumnTemplate.document_type == payload.document_type,
    ).first()
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Template '{payload.name}' already exists for {payload.document_type}",
        )
    _refuse_unrunnable_rules(payload.description)
    _refuse_bad_sheets(payload.description)

    columns_with_order = [
        {"name": col.name, "type": col.type, "order": i}
        for i, col in enumerate(payload.columns)
    ]

    tpl = ColumnTemplate(
        user_id=current_user.id,
        client_id=current_user.client_id,      # Tag template with creator's company
        name=payload.name,
        document_type=payload.document_type,
        description=payload.description,
        columns_json=json.dumps(columns_with_order),
        column_order_json=None,
        is_shared=payload.is_shared and can(current_user, "template.share"),
    )
    db.add(tpl)
    db.commit()
    db.refresh(tpl)
    return _to_response(tpl)


@router.put("/{template_id}", response_model=TemplateResponse)
def update_template(
    template_id: int,
    payload: TemplateUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tpl = _get_template_or_403(template_id, current_user, db)

    if payload.name is not None:
        tpl.name = payload.name
    if payload.document_type is not None:
        tpl.document_type = payload.document_type
    if payload.description is not None:
        _refuse_unrunnable_rules(payload.description)
        _refuse_bad_sheets(payload.description)
        tpl.description = payload.description
    if payload.columns is not None:
        columns_with_order = [
            {"name": col.name, "type": col.type, "order": i}
            for i, col in enumerate(payload.columns)
        ]
        tpl.columns_json = json.dumps(columns_with_order)
    if payload.is_shared is not None:
        tpl.is_shared = payload.is_shared and can(current_user, "template.share")

    tpl.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(tpl)
    return _to_response(tpl)


@router.delete("/{template_id}")
def delete_template(
    template_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tpl = _get_template_or_403(template_id, current_user, db)
    db.delete(tpl)
    db.commit()
    return {"message": "Template deleted", "id": template_id}


# ── Helpers ───────────────────────────────────────────────────────────────────

def template_shape_of(tpl: ColumnTemplate):
    """The template's shape, computed FRESH from its grid.

    Nothing is stored: shape is a pure function of the grid, costs ~0.2 ms, and
    a stored copy could disagree with a grid that changed. Never raises.
    """
    try:
        raw = json.loads(tpl.description) if tpl.description else None
        if not (isinstance(raw, dict) and ("cells" in raw or isinstance(raw.get("sheets"), list))):
            return None
        if "cells" not in raw:
            import app.services.paths  # noqa: F401  (engine on sys.path)
            from template_sheets import flatten
            raw = flatten(raw)
        from app.api.routes.extract import _compute_shape_for_grid
        shape = _compute_shape_for_grid(raw)
        if isinstance(shape, dict):
            shape = {**shape, "template_warnings": _warnings_for(raw, shape)}
        return shape
    except Exception as e:
        print(f"[TEMPLATE] shape unavailable ({type(e).__name__})", flush=True)
        return None




#: the error code a save refused for its rules carries (detail and header)
RULES_INVALID = "template_rules_invalid"


def template_rule_problems(description) -> list[str]:
    """Every problem with the declared rules (engine/rules.py) and category
    rules (engine/categorize.py) a template's grid carries ([] = fine, or no
    grid at all).

    Review-3 F5: `rule_problems` ran only in the shape PREVIEW, which the
    editor consults and an API caller need not — so a rule naming nothing, a
    pattern that can hang the worker or a NaN tolerance could be saved, and
    every document extracted with it then went to review "not checked".
    """
    try:
        grid = json.loads(description) if description else None
    except (TypeError, ValueError):
        return []
    import app.services.paths  # noqa: F401  (engine on sys.path)
    if isinstance(grid, dict) and isinstance(grid.get("sheets"), list):
        from template_sheets import flatten, sheets_of
        if not sheets_of(grid):
            return ["the template has no sheet"]
        grid = flatten(grid)
    if not (isinstance(grid, dict) and "cells" in grid):
        return []
    problems: list[str] = []
    if grid.get("rules") not in (None, [], ""):
        from app.api.routes.extract import _compute_shape_for_grid
        from rules import rule_problems
        from slot_extractor import slots_from_shape
        try:
            sl = slots_from_shape(_compute_shape_for_grid(grid) or {})
        except Exception:
            sl = {"fields": [], "tables": []}
        problems += rule_problems(grid.get("rules"), sl.get("fields") or [],
                                  sl.get("tables") or [])
    if grid.get("categories") not in (None, [], ""):
        from categorize import validate_rules
        problems += [f"category {p}" for p in validate_rules(grid.get("categories"))]
    return problems


def _refuse_bad_sheets(description):
    """RUN T16: a template of several sheets is saved as it is
    (docs/ADR_multisheet_templates.md); one with no readable sheet, too many,
    or a sheet longer than the engine addresses is refused in words."""
    try:
        raw = json.loads(description) if isinstance(description, str) else None
    except Exception:
        raw = None
    if not (isinstance(raw, dict) and isinstance(raw.get("sheets"), list)):
        return
    import app.services.paths  # noqa: F401  (engine on sys.path)
    from template_sheets import MAX_SHEETS, STRIDE, sheets_of
    if len(raw["sheets"]) > MAX_SHEETS:
        raise HTTPException(status_code=422, detail=f"A template can have at most {MAX_SHEETS} sheets.")
    if not sheets_of(raw):
        raise HTTPException(status_code=422, detail="This template has no sheet to fill in.")
    for name, g in sheets_of(raw):
        if any(str(k).split(",")[0].isdigit() and int(str(k).split(",")[0]) >= STRIDE for k in g["cells"]):
            raise HTTPException(status_code=422, detail=f"Sheet '{name}' has more than {STRIDE} rows.")


def _refuse_unrunnable_rules(description):
    """422 `template_rules_invalid` naming every problem, before anything is
    written. Called by every route that writes a template's grid: create
    (which Duplicate and "save the inferred template" also use) and update."""
    problems = template_rule_problems(description)
    if problems:
        raise HTTPException(
            status_code=422,
            detail=(f"This template's rules cannot run ({RULES_INVALID}): "
                    + "; ".join(problems[:10])
                    + (f"; and {len(problems) - 10} more" if len(problems) > 10 else "")),
            headers={"X-Error-Code": RULES_INVALID})


def _get_template_or_403(template_id: int, current_user: User, db: Session) -> ColumnTemplate:
    tpl = db.query(ColumnTemplate).filter(ColumnTemplate.id == template_id).first()
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found")
    # super-admin; the owner (if the role may make templates); an admin or
    # company_admin within their company — permissions.can("template.edit")
    if can(current_user, "template.edit", tpl):
        return tpl
    # One the caller cannot even see (another firm's, another user's private
    # one) is missing; one it can see but not change is forbidden.
    if not can(current_user, "template.view", tpl):
        raise HTTPException(status_code=404, detail="Template not found")
    raise HTTPException(status_code=403, detail="Not your template")


def _parse_columns(tpl: ColumnTemplate) -> list[TemplateColumn]:
    try:
        raw = json.loads(tpl.columns_json) if tpl.columns_json else []
    except Exception:
        return []

    columns = []
    for i, item in enumerate(raw):
        if isinstance(item, str):
            columns.append(TemplateColumn(name=item, type="Text", order=i))
        elif isinstance(item, dict):
            columns.append(TemplateColumn(
                name=item.get("name", ""),
                type=item.get("type", "Text"),
                order=item.get("order", i),
            ))
    return sorted(columns, key=lambda c: c.order)


def _to_response(t: ColumnTemplate, used=None) -> TemplateResponse:
    return TemplateResponse(
        id=t.id,
        name=t.name,
        document_type=t.document_type,
        description=t.description,
        columns=_parse_columns(t),
        is_default=t.is_default,
        is_shared=t.is_shared,
        created_at=t.created_at,
        shape=template_shape_of(t),
        used_count=used[0] if used else 0,
        last_used_at=used[1] if used else None,
    )
