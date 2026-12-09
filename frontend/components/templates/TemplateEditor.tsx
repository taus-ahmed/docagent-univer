"use client";

import { useState, useEffect, useMemo, useRef, useCallback } from "react";
import { useRouter } from "next/navigation";
import { gateDecision, loginUrl } from "@/lib/session-gate";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { gridSignature, leaveWarning, validateTemplate, type FieldError } from "@/lib/templateForm";
import { formatRules, parseRules, type CategoryRule } from "@/lib/categoryRules";
import { templatesApi, type TemplateColumn, type ColumnTemplate,
         type ShapePreview } from "@/lib/api";
import { useAuthStore } from "@/lib/auth-store";
import { can, seesAdminArea } from "@/lib/permissions";
import { checkText, clearDraft, dataCellsText, emptyDataCells, keepDataCells, readDraft, sheetsOf,
         type CellNote, type DataCell } from "@/lib/templateGrid";
import toast from "react-hot-toast";
import Link from "next/link";
import type { SheetSaveData } from "@/components/templates/DocAgentSpreadsheet";

const DOC_TYPES = [
  { value: "invoice",        label: "Invoice" },
  { value: "receipt",        label: "Receipt" },
  { value: "purchase_order", label: "Purchase Order" },
  { value: "bank_statement", label: "Bank Statement" },
  { value: "contract",       label: "Contract" },
  { value: "other",          label: "Other..." },
];

interface Props { templateId?: number; fromDraft?: boolean; check?: boolean }

export default function TemplateEditor({ templateId, fromDraft, check }: Props) {
  const router = useRouter();
  const qc = useQueryClient();
  // A7: field-level errors and the unsaved-changes guard (lib/templateForm.ts)
  const [fieldErrors, setFieldErrors] = useState<FieldError[]>([]);
  const [dirty, setDirty] = useState(false);
  // A2: this template's category rules, one per line: "Category: word, phrase"
  const [categoryRules, setCategoryRules] = useState<CategoryRule[]>([]);
  const [rulesText, setRulesText] = useState("");
  const baselineRef = useRef<string>(gridSignature(null));
  const { user, isAuthenticated, initialized, logout, initializeFromStorage } = useAuthStore();
  // RUN T16: a template made from an Excel file or a sample document, not yet saved
  const [draft] = useState(() => fromDraft && typeof window !== "undefined" ? readDraft() : null);
  const [name, setName] = useState(draft?.name ?? "");
  const [docType, setDocType] = useState("invoice");
  const [customDocType, setCustomDocType] = useState("");
  const [mounted, setMounted] = useState(false);
  const [SheetComp, setSheetComp] = useState<React.ComponentType<any> | null>(null);
  const [sheetReady, setSheetReady] = useState(false);

  // sheetDataRef holds the latest data from the spreadsheet.
  // It is pre-populated from existingLayout when the template data arrives
  // so that save works even if the user hasn't interacted with the sheet yet.
  const sheetDataRef = useRef<SheetSaveData | null>(null);

  // THE SAVE GATE. The engine's own verdict on the current grid, pushed up by
  // the spreadsheet. `slotCount` was already computed and rendered inside that
  // component and was simply unreachable from here, so a template the engine
  // cannot fill saved without complaint and failed later, per document, with
  // its real reason landing in a field the UI never read.
  //
  // The numbers are NOT re-derived in TypeScript. That would be a second
  // implementation of the rule, which is what retiring `extractTarget` was
  // about; the editor asks the server and shows what it says.
  const [shape, setShape] = useState<ShapePreview | null>(null);
  // RUN T18: what a save left to look at, shown beside the cells. `saved`:
  // the template is stored (false: these stop it from being saved).
  const [toCheck, setToCheck] = useState<{ notes: CellNote[]; at: number; saved: boolean } | null>(null);
  const verdictRef = useRef<ShapePreview | null>(null);
  // RUN T19 (0B): typed cells of a saved template that look like one
  // document's data. They are not copied into results; the person empties
  // them or keeps them. Either answer replaces the loaded grid (`override`)
  // and reopens the sheet on it.
  const [dataCells, setDataCells] = useState<DataCell[]>([]);
  const [override, setOverride] = useState<any>(null);
  const [overrideN, setOverrideN] = useState(0);
  const nameRef = useRef("");
  const autoNameRef = useRef("Template-1");

  useEffect(() => { nameRef.current = name; }, [name]);
  useEffect(() => { setMounted(true); }, []);

  // Load the spreadsheet component dynamically (only on client)
  // AUTH-ADJACENT (lib/session-gate.ts): decide only once the stored
  // session has been read, so a reload stays on the editor.
  useEffect(() => {
    if (!initialized) initializeFromStorage();
  }, [initialized]);
  const gate = gateDecision(initialized, isAuthenticated);
  useEffect(() => {
    if (!mounted) return;
    if (gate === "wait") return;
    if (gate === "redirect") {
      router.replace(loginUrl(window.location.pathname, window.location.search));
      return;
    }
    import("@/components/templates/DocAgentSpreadsheet")
      .then(m => setSheetComp(() => m.default))
      .catch(console.error);
  }, [mounted, gate]);

  // Fetch all templates to generate auto-name for new templates
  const { data: allTemplates } = useQuery({
    queryKey: ["templates"],
    queryFn: () => templatesApi.list(),
    // also when editing: a rename is checked against the other names (A7)
  });

  // Auto-generate default name for new templates
  useEffect(() => {
    if (templateId) return;
    if (name) return;
    const existingNums = (allTemplates ?? [])
      .map((t: any) => { const m = t.name?.match(/^Template-(\d+)$/); return m ? parseInt(m[1]) : 0; })
      .filter((n: number) => n > 0);
    const nextNum = existingNums.length > 0 ? Math.max(...existingNums) + 1 : 1;
    const defaultName = `Template-${nextNum}`;
    setName(defaultName);
    nameRef.current = defaultName;
    autoNameRef.current = defaultName;
  }, [allTemplates, templateId]);

  // Fetch existing template when editing
  const { data: existing } = useQuery<ColumnTemplate>({
    queryKey: ["template", templateId],
    queryFn: () => templatesApi.get(templateId!),
    enabled: !!templateId,
    // Keep data fresh — this ensures it's available when SheetComp loads
    staleTime: 0,
  });

  // Populate name and doc type from existing template
  useEffect(() => {
    if (!existing) return;
    setName(existing.name);
    nameRef.current = existing.name;
    const isStandard = DOC_TYPES.some(t => t.value === existing.document_type && t.value !== "other");
    if (isStandard) { setDocType(existing.document_type); }
    else { setDocType("other"); setCustomDocType(existing.document_type); }
  }, [existing]);
  useEffect(() => {
    const t = (draft?.document_type ?? "").trim().toLowerCase().replace(/[^a-z0-9]+/g, "_");
    if (!t) return;
    if (DOC_TYPES.some(x => x.value === t)) setDocType(t);
    else { setDocType("other"); setCustomDocType(t); }
  }, [draft]);

  // Parse existing template's saved layout from description field
  const wholeGrid = useMemo<any>(() => {
    if (override) return override;
    if (draft) return draft.grid;
    if (!existing?.columns) return null;
    try {
      const desc = (existing as any).description;
      if (desc) return JSON.parse(desc);
    } catch {}
    return null;
  }, [existing, draft, override]);
  // RUN T19 (0B): ask the server which typed cells of a SAVED template look like data
  useEffect(() => {
    if (!existing || !wholeGrid || override || wholeGrid.structureOnly) return;
    let live = true;
    templatesApi.shape(wholeGrid).then(v => { if (live) setDataCells(v.looks_like_data ?? []); }).catch(() => {});
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [existing, wholeGrid, override]);
  const answerDataCells = (how: "empty" | "keep") => {
    const next = how === "empty" ? emptyDataCells(wholeGrid, dataCells) : keepDataCells(wholeGrid, dataCells);
    sheetDataRef.current = null;
    kept.current = {};
    setDataCells([]);
    setOverride(next);
    setOverrideN(n => n + 1);
    setDirty(true);
  };
  // RUN T16: a template may have several sheets; one is edited at a time, and
  // what was typed on the others is kept until Save.
  const multi = Array.isArray(wholeGrid?.sheets);
  const parts = useMemo(() => sheetsOf(wholeGrid), [wholeGrid]);
  const [tab, setTab] = useState(0);
  const kept = useRef<Record<number, SheetSaveData>>({});
  const existingLayout: SheetSaveData | null = multi ? (kept.current[tab] ?? parts[tab]?.data ?? null) : wholeGrid;
  const openSheet = (i: number) => {
    if (sheetDataRef.current) kept.current[tab] = sheetDataRef.current;
    sheetDataRef.current = null;
    // opening a sheet is not an edit of it
    baselineRef.current = gridSignature((kept.current[i] ?? parts[i]?.data ?? null) as any);
    setShape(null);
    setTab(i);
  };

  const showNote = (notes: CellNote[], at: number, saved: boolean) => {
    setToCheck({ notes, at, saved });
    if (multi && notes[at].sheet !== tab) openSheet(notes[at].sheet);
  };
  // just saved as a new template: opened again on what there is to look at
  const askedOnce = useRef(!check);
  useEffect(() => {
    if (askedOnce.current || !existing || !wholeGrid) return;
    askedOnce.current = true;
    templatesApi.shape(wholeGrid).then(v => { if (v.notes?.length) showNote(v.notes, 0, true); }).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [existing, wholeGrid]);

  useEffect(() => {
    const r = wholeGrid?.categories;
    if (Array.isArray(r)) { setCategoryRules(r); setRulesText(formatRules(r)); }
  }, [JSON.stringify(wholeGrid?.categories ?? null)]);  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (existingLayout) baselineRef.current = gridSignature(existingLayout); },
            // eslint-disable-next-line react-hooks/exhaustive-deps
            [JSON.stringify(existingLayout ?? null)]);

  // FIX 1: Pre-populate sheetDataRef from existingLayout as soon as it's available.
  // This means save works immediately when the user opens an existing template
  // even before they interact with the spreadsheet.
  useEffect(() => {
    if (existingLayout && sheetDataRef.current === null) {
      sheetDataRef.current = existingLayout;
    }
  }, [existingLayout]);

  // FIX 2: Track when the sheet component has called onSheetsChange at least once.
  // We use this to show a ready indicator and to know the ref is populated.
  const handleSheetsChange = useCallback((data: SheetSaveData) => {
    sheetDataRef.current = data;
    setSheetReady(true);
    // dirty = the grid's CONTENT differs from what was loaded (or from an
    // empty grid for a new template). The sheet may report only on change, so
    // its first report cannot be the baseline (found by the browser test).
    if (gridSignature(data) !== baselineRef.current) { setDirty(true); setToCheck(null); }
  }, []);

  // Leaving with unsaved edits asks first: the browser's own prompt on reload
  // or close, and a confirm on the editor's own Cancel / Templates links.
  useEffect(() => {
    const h = (e: BeforeUnloadEvent) => {
      if (!leaveWarning(dirty)) return;
      e.preventDefault(); e.returnValue = "";
    };
    window.addEventListener("beforeunload", h);
    return () => window.removeEventListener("beforeunload", h);
  }, [dirty]);
  const leave = () => {
    const w = leaveWarning(dirty);
    if (w && !window.confirm(w)) return;
    router.push("/templates");
  };

  // FIX 3: When SheetComp loads and we have existingLayout, wait for the sheet
  // to fully initialize before allowing saves. We do this by setting a short
  // timeout that marks the sheet as ready if no onSheetsChange has fired yet.
  useEffect(() => {
    if (!SheetComp) return;
    const timer = setTimeout(() => {
      // If the sheet component loaded but never called onSheetsChange
      // (can happen with empty new templates), still allow saving
      setSheetReady(true);
      // Also ensure ref is populated for existing templates
      if (sheetDataRef.current === null && existingLayout) {
        sheetDataRef.current = existingLayout;
      }
    }, 800);
    return () => clearTimeout(timer);
  }, [SheetComp, existingLayout]);

  const saveMutation = useMutation({
    mutationFn: async () => {
      const n = nameRef.current.trim();
      const errs = validateTemplate({
        name: n, docType, customDocType,
        cells: Object.assign({}, ...parts.map((p, i) => (kept.current[i] ?? p.data)?.cells ?? {}),
                             ((sheetDataRef.current ?? existingLayout) as any)?.cells ?? {}),
        locale: ((sheetDataRef.current ?? existingLayout) as any)?.locale ?? null,
        existingNames: (allTemplates ?? []).filter((t: any) => t.id !== templateId).map((t: any) => t.name),
      });
      setFieldErrors(errs);
      if (errs.length) throw new Error(errs[0].message);

      const finalDocType = docType === "other"
        ? (customDocType.trim() || "other")
        : docType;

      // FIX: Use existingLayout as fallback if sheetDataRef is still null.
      // This handles the case where the user opens a template and immediately
      // clicks Save without interacting with the spreadsheet.
      const edited = sheetDataRef.current ?? existingLayout;

      if (!edited) {
        throw new Error("The template is still loading. Please wait a moment and try again.");
      }
      const sheets = multi ? parts.map((p, i) => ({ name: p.name, ...(i === tab ? edited : kept.current[i] ?? p.data) })) : null;
      const whole: any = sheets ? { ...wholeGrid, sheets } : edited;
      // the flat list of names below is built from every sheet, one under another
      const sheetData: any = sheets ? {
        cells: Object.assign({}, ...sheets.map((s, i) => Object.fromEntries(Object.entries(s.cells ?? {})
          .map(([k, v]) => { const [r, c] = k.split(",").map(Number); return [`${r + 1000 * i},${c}`, v]; })))),
        repeatRows: sheets.flatMap((s, i) => (s.repeatRows ?? []).map((r: number) => r + 1000 * i)),
      } : edited;
      // RUN T17: `shape` follows the typing by most of a second: a quick Save
      // was refused over an answer about the sheet as it was before
      const verdict = sheets ? await templatesApi.shape(whole)
        : await templatesApi.shape(whole).catch(() => shape);
      verdictRef.current = verdict ?? null;
      setToCheck(null);

      // Check if there are any cells with content
      const hasCells = Object.values(sheetData.cells ?? {}).some((c: any) => c?.value?.trim());
      if (!hasCells) throw new Error("Type at least one heading before saving.");

      // BLOCK a template the engine cannot fill, carrying ITS message rather
      // than a paraphrase. `shape` is null only when the preview call failed,
      // and a save is not the moment to guess — let it through, and let
      // extraction report honestly if it really is unusable.
      if (verdict && verdict.usable === false) {
        throw new Error("There is nothing to fill in yet. Leave a cell empty next to a label, "
          + "or put headings in a row and leave the rows under them empty.");
      }

      // BLOCK on something the engine could act on but could not DESCRIBE —
      // a table with no column headings at all. `usable` is true for it
      // (there are plenty of cells to fill), so this is a separate question
      // from "is there anywhere to put anything", and it has its own list.
      // Only rules that fired on none of the repo's real templates are in it.
      if (verdict?.coverage?.blocking?.length) {
        const stops = (verdict.notes ?? []).filter(x => x.blocks);
        if (stops.length) showNote(stops, 0, false);
        throw new Error(verdict.coverage.blocking[0]);
      }

      // Declared rules (engine/rules.py) have no editor of their own yet: they
      // are written through the API and must survive an edit here. The
      // spreadsheet's preview does not carry them, so ask the engine once
      // more WITH them — a rule naming a label just renamed blocks the save.
      const declaredRules = wholeGrid?.rules;
      if (Array.isArray(declaredRules) && declaredRules.length) {
        const checked = await templatesApi.shape({ ...whole, rules: declaredRules });
        if (checked?.coverage?.blocking?.length) {
          throw new Error(checked.coverage.blocking[0]);
        }
      }

      // Build the columns list from the one rule (Phase 2a): a slot is an empty
      // cell, and its name is the nearest label to its left (then above). The
      // server derives the authoritative shape from the same grid; this list is
      // only the flat column summary the template API stores alongside it.
      let cols: TemplateColumn[] = [];

      const cellsMap: Record<string, any> = sheetData.cells ?? {};
      const txt = (r: number, c: number) => (cellsMap[`${r},${c}`]?.value ?? "").trim();
      let boxR = -1, boxC = -1;
      Object.entries(cellsMap).forEach(([k, cell]: any) => {
        if (!cell?.value?.trim()) return;
        const [r, c] = k.split(",").map(Number);
        if (r > boxR) boxR = r;
        if (c > boxC) boxC = c;
      });
      const repeatRows = new Set<number>(sheetData.repeatRows ?? []);
      const slotCols: TemplateColumn[] = [];
      for (let r = 0; r <= boxR; r++) {
        for (let c = 0; c <= boxC; c++) {
          if (!(`${r},${c}` in cellsMap) || txt(r, c)) continue;
          let label = "";
          for (let dc = 1; dc <= 3 && !label; dc++) label = txt(r, c - dc);
          if (!label) for (let dr = 1; dr <= 3 && !label; dr++) label = txt(r - dr, c);
          if (!label) continue;
          slotCols.push({
            name: label,
            type: "Text" as const,
            order: slotCols.length,
            extraction_type: repeatRows.has(r) ? "lineitem" : "header",
          });
        }
      }

      if (slotCols.length > 0) {
        cols = slotCols;
      } else {
        const cellEntries = Object.entries(sheetData.cells ?? {});
        const allNamedCells = cellEntries
          .filter(([, cell]: any) => cell?.value?.trim())
          .map(([key, cell]: any) => {
            const [r, c] = key.split(",").map(Number);
            return { r, c, value: cell.value.trim() };
          })
          .sort((a: any, b: any) => a.r - b.r || a.c - b.c);

        cols = allNamedCells.map((cell: any, i: number) => ({
          name: cell.value,
          type: "Text" as const,
          order: i,
          extraction_type: "header" as const,
        }));
      }

      if (!cols.length) throw new Error("Type at least one heading before saving.");

      // Save full grid layout in description field for perfect restore
      const fullLayout = {
        ...whole,
        ...(Array.isArray(declaredRules) && declaredRules.length ? { rules: declaredRules } : {}),
        docType: finalDocType,
        savedAt: new Date().toISOString(),
      };

      const payload = {
        name: n,
        document_type: finalDocType,
        columns: cols,
        description: JSON.stringify({ ...fullLayout, categories: categoryRules }),
      };

      return templateId
        ? templatesApi.update(templateId, payload as any)
        : templatesApi.create(payload as any);
    },
    onSuccess: (done: any) => {
      qc.invalidateQueries({ queryKey: ["templates"] });
      clearDraft();
      toast.success("Template saved");
      setDirty(false);
      // RUN T18: what there is to look at is shown beside its cell, so the
      // editor stays open on it. WARN, do not block: a column nobody fills in
      // is a legitimate thing to draw.
      const notes = verdictRef.current?.notes ?? [];
      if (notes.length) {
        if (templateId) { baselineRef.current = gridSignature(sheetDataRef.current ?? existingLayout); showNote(notes, 0, true); }
        else router.replace(`/templates/edit?id=${done.id}&check=1`);
        return;
      }
      router.push("/templates");
    },
    onError: (e: Error) => toast.error(e.message),
  });

  // FIX: Don't render SheetComp until we have existing data for edit mode.
  // This prevents the blank sheet flash — we wait for the data before
  // mounting the spreadsheet so it initializes with the correct content.
  const canRenderSheet = SheetComp && (
    !templateId ||           // new template: render immediately
    existing !== undefined   // edit template: wait for data
  );

  if (!mounted || !isAuthenticated) return null;

  const initials = user?.display_name?.split(" ").map((w: string) => w[0]).slice(0, 2).join("").toUpperCase() ?? "U";

  return (
    <div style={{ display:"flex", height:"100vh", overflow:"hidden", background:"#f3f4f6", fontFamily:"'Segoe UI',system-ui,sans-serif" }}>
      {/* SIDEBAR */}
      <aside style={{ width:220, background:"#1e2130", display:"flex", flexDirection:"column", flexShrink:0 }}>
        <div style={{ padding:"16px", borderBottom:"1px solid rgba(255,255,255,0.06)", display:"flex", alignItems:"center", gap:10 }}>
          <div style={{ width:32, height:32, background:"#4f46e5", borderRadius:8, display:"grid", placeItems:"center", fontSize:15, fontWeight:700, color:"#fff", flexShrink:0 }}>D</div>
          <span style={{ fontSize:15, fontWeight:700, color:"#e2e5f0" }}>DocAgent</span>
        </div>
        <nav style={{ padding:"10px 8px", flex:1 }}>
          <div style={{ fontSize:10, fontWeight:700, textTransform:"uppercase" as const, letterSpacing:"0.08em", color:"#555a7a", padding:"4px 10px 8px" }}>Workspace</div>
          {[
            { href:"/extract",   label:"Extract"   },
            { href:"/history",   label:"History"   },
            { href:"/templates", label:"Templates", active:true },
          ].map(item => (
            <Link key={item.href} href={item.href}
              style={{ display:"flex", alignItems:"center", gap:8, padding:"8px 10px", borderRadius:6, fontSize:13,
                color:(item as any).active ? "#818cf8" : "#8b90ae",
                background:(item as any).active ? "rgba(79,70,229,0.2)" : "transparent",
                marginBottom:2, textDecoration:"none",
                fontWeight:(item as any).active ? 500 : 400 }}>
              {item.label}
            </Link>
          ))}
          {seesAdminArea(user) && (
            <>
              <div style={{ fontSize:10, fontWeight:700, textTransform:"uppercase" as const, letterSpacing:"0.08em", color:"#555a7a", padding:"12px 10px 8px" }}>Admin</div>
              {[{ href:"/analytics", label:"Analytics" }, { href:"/admin", label:"Admin" }].map(item => (
                <Link key={item.href} href={item.href}
                  style={{ display:"flex", alignItems:"center", gap:8, padding:"8px 10px", borderRadius:6, fontSize:13, color:"#8b90ae", marginBottom:2, textDecoration:"none" }}>
                  {item.label}
                </Link>
              ))}
            </>
          )}
        </nav>
        <div style={{ padding:"12px 14px", borderTop:"1px solid rgba(255,255,255,0.06)", display:"flex", alignItems:"center", gap:8 }}>
          <div style={{ width:28, height:28, background:"rgba(99,102,241,0.3)", borderRadius:"50%", display:"grid", placeItems:"center", fontSize:11, color:"#818cf8", fontWeight:600, flexShrink:0 }}>{initials}</div>
          <div style={{ flex:1, minWidth:0 }}>
            <div style={{ fontSize:12, fontWeight:600, color:"#e2e5f0", overflow:"hidden", textOverflow:"ellipsis", whiteSpace:"nowrap" }}>{user?.display_name}</div>
            <div style={{ fontSize:10, color:"#8b90ae" }}>{user?.role}</div>
          </div>
          <button onClick={() => { logout(); router.replace("/login"); }}
            style={{ background:"transparent", border:"none", color:"#8b90ae", cursor:"pointer", fontSize:11, padding:4 }}>
            Sign out
          </button>
        </div>
      </aside>

      {/* MAIN */}
      <div style={{ flex:1, display:"flex", flexDirection:"column", overflow:"hidden", minWidth:0 }}>
        {/* TOP BAR */}
        <div style={{ flexShrink:0, background:"#fff", borderBottom:"1px solid #e5e7eb", height:56, display:"flex", alignItems:"center", padding:"0 20px", gap:10, boxShadow:"0 1px 3px rgba(0,0,0,0.05)" }}>
          <button type="button" onClick={leave}
            style={{ fontSize:13, color:"#6b7280", cursor:"pointer", whiteSpace:"nowrap", flexShrink:0,
                     background:"none", border:"none", padding:0, fontFamily:"inherit" }}>
            Templates
          </button>
          <span style={{ color:"#d1d5db", flexShrink:0 }}>›</span>
          <input
            value={name}
            onChange={e => { setName(e.target.value); setDirty(true); setFieldErrors(f => f.filter(x => x.field !== "name")); }}
            placeholder="Untitled template"
            aria-label="Template name"
            aria-invalid={fieldErrors.some(f => f.field === "name")}
            aria-describedby="tpl-name-error"
            onKeyDown={e => e.stopPropagation()}
            onKeyUp={e => e.stopPropagation()}
            style={{ flex:1, minWidth:0, fontSize:15, fontWeight:600, color:"#111", background:"transparent", border:"none", outline:"none", fontFamily:"inherit" }}
          />
          <div style={{ display:"flex", alignItems:"center", gap:8, flexShrink:0 }}>
            <span style={{ fontSize:12, color:"#6b7280", whiteSpace:"nowrap" }}>Document type:</span>
            <select
              value={docType}
              onChange={e => { setDocType(e.target.value); if (e.target.value !== "other") setCustomDocType(""); }}
              style={{ padding:"5px 8px", border:"1px solid #e5e7eb", borderRadius:6, fontSize:12, background:"#f9fafb", color:"#374151", outline:"none", cursor:"pointer", fontFamily:"inherit" }}>
              {DOC_TYPES.map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
            </select>
            {docType === "other" && (
              <input
                value={customDocType}
                onChange={e => setCustomDocType(e.target.value)}
                placeholder="e.g. pay_order"
                onKeyDown={e => e.stopPropagation()}
                onKeyUp={e => e.stopPropagation()}
                style={{ padding:"5px 10px", border:"1px solid #a5b4fc", borderRadius:6, fontSize:12, background:"#f0f0ff", color:"#374151", outline:"none", fontFamily:"inherit", width:150 }}
              />
            )}
            <button
              onClick={leave}
              style={{ padding:"6px 14px", borderRadius:7, border:"1px solid #e5e7eb", background:"#fff", fontSize:13, fontWeight:500, cursor:"pointer", color:"#6b7280", fontFamily:"inherit" }}>
              Cancel
            </button>
            {can(user, "template.create") && <button
              onClick={() => saveMutation.mutate()}
              disabled={saveMutation.isPending}
              style={{ padding:"7px 18px", borderRadius:7, border:"none", background:"#4f46e5", fontSize:13, fontWeight:600,
                cursor:saveMutation.isPending ? "not-allowed" : "pointer",
                color:"#fff", fontFamily:"inherit", display:"flex", alignItems:"center", gap:6,
                boxShadow:"0 1px 3px rgba(79,70,229,0.3)", opacity:saveMutation.isPending ? 0.7 : 1 }}>
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                <path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/>
                <polyline points="17 21 17 13 7 13 7 21"/>
                <polyline points="7 3 7 8 15 8"/>
              </svg>
              {saveMutation.isPending ? "Saving..." : "Save template"}
            </button>}
          </div>
        </div>

        {/* A7: errors next to what they are about, in plain words */}
        {fieldErrors.length > 0 && (
          <div role="alert" id="tpl-name-error"
            style={{ flexShrink:0, background:"#fef2f2", borderBottom:"1px solid #fecaca",
                     padding:"7px 20px", fontSize:12, color:"#991b1b" }}>
            {fieldErrors.map((f, i) => (
              <div key={i}><strong>{{ name: "Name", docType: "Document type", grid: "Template", locale: "Language" }[f.field]}:</strong> {f.message}</div>
            ))}
          </div>
        )}

        {/* A2: category rules for the categorization option */}
        <details style={{ flexShrink:0, background:"#fff", borderBottom:"1px solid #e5e7eb", padding:"6px 20px", fontSize:12 }}>
          <summary style={{ cursor:"pointer", color:"#374151" }}>
            Category rules ({categoryRules.length}) — used when "Categorize" is on; checked before the firm's and the default lists
          </summary>
          <label htmlFor="tpl-cat-rules" style={{ display:"block", color:"#6b7280", margin:"6px 0 4px" }}>
            One rule per line: <code>Category: keyword, another phrase, /regex/</code>. A row matching rules of two categories stays "Uncategorized" and is flagged.
          </label>
          <textarea id="tpl-cat-rules" rows={4} value={rulesText}
            onChange={e => {
              setRulesText(e.target.value); setDirty(true);
              const { rules, problems } = parseRules(e.target.value);
              setCategoryRules(rules);
              setFieldErrors(f => [...f.filter(x => !x.message.startsWith("Category rule")),
                ...problems.map(p => ({ field: "grid" as const, message: `Category rule ${p}` }))]);
            }}
            onKeyDown={e => e.stopPropagation()}
            style={{ width:"100%", fontFamily:"var(--font-mono, monospace)", fontSize:12, border:"1px solid #e5e7eb", borderRadius:6, padding:6 }} />
        </details>

        {/* HINT BAR */}
        <div style={{ flexShrink:0, background:"#fffbeb", borderBottom:"1px solid #fde68a", padding:"7px 20px", fontSize:12, color:"#92400e", display:"flex", alignItems:"center", gap:6 }}>
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#d97706" strokeWidth="2">
            <circle cx="12" cy="12" r="10"/>
            <line x1="12" y1="8" x2="12" y2="12"/>
            <line x1="12" y1="16" x2="12.01" y2="16"/>
          </svg>
          <span>Type a label and leave the cell next to it <strong style={{ color:"#15803d" }}>empty</strong>: it is filled in from each document (green).
          For a table, type the headings in a row and leave the rows under them empty: a new row is filled in for every record (blue).
          {shape?.one_table && <> <strong>This template is one table:</strong> run on several documents, Download Excel writes all their rows
          in one continuous table, with columns saying which document, page and line each row comes from.</>}</span>
        </div>

        {/* TEMPLATE CHECK (Run D, D13) — regions the engine may misread, in
            the engine's own words. Information only: saving is never blocked. */}
        {!!shape?.template_warnings?.length && (
          <div role="status" aria-label="Template check"
               style={{ flexShrink:0, background:"#fffbeb", borderBottom:"1px solid #fde68a", padding:"6px 20px", fontSize:11.5, color:"#92400e" }}>
            <div style={{ fontWeight:600, marginBottom:2 }}>
              Template check — {shape.template_warnings.length} thing{shape.template_warnings.length === 1 ? "" : "s"} to look at:
            </div>
            <ul style={{ margin:0, paddingLeft:18 }}>
              {shape.template_warnings.map((w, i) => <li key={i}>{w}</li>)}
            </ul>
          </div>
        )}

        {dataCells.length > 0 && (
          <div role="status" aria-label="Looks like data" style={{ flexShrink:0, display:"flex", alignItems:"center", gap:10, flexWrap:"wrap", background:"#eff6ff", borderBottom:"1px solid #bfdbfe", padding:"8px 20px", fontSize:12.5, color:"#1e3a8a" }}>
            <span style={{ flex:"1 1 320px" }} title={dataCells.slice(0, 12).map(c => c.text).join(" · ")}>{dataCellsText(dataCells.length)}</span>
            <button type="button" onClick={() => answerDataCells("empty")} style={{ padding:"4px 12px", borderRadius:6, border:"none", background:"#1d4ed8", color:"#fff", fontWeight:600, cursor:"pointer", fontSize:12, fontFamily:"inherit" }}>Empty them</button>
            <button type="button" onClick={() => answerDataCells("keep")} style={{ padding:"4px 12px", borderRadius:6, border:"1px solid #bfdbfe", background:"#fff", cursor:"pointer", fontSize:12, fontFamily:"inherit" }}>Keep them</button>
          </div>
        )}
        {toCheck && (
          <div role="status" aria-label="To check" style={{ flexShrink:0, display:"flex", alignItems:"center", gap:10, flexWrap:"wrap", background:"#fff7ed", borderBottom:"1px solid #fdba74", padding:"8px 20px", fontSize:12.5, color:"#7c2d12" }}>
            <span style={{ flex:"1 1 320px" }}><strong>{toCheck.saved ? checkText(toCheck.notes) : "Not saved yet:"}</strong> {toCheck.notes[toCheck.at].text}</span>
            {toCheck.notes.length > 1 && <button type="button" onClick={() => showNote(toCheck.notes, (toCheck.at + 1) % toCheck.notes.length, toCheck.saved)}
              style={{ padding:"4px 12px", borderRadius:6, border:"1px solid #fdba74", background:"#fff", cursor:"pointer", fontSize:12, fontFamily:"inherit" }}>Show the next one</button>}
            {toCheck.saved
              ? <button type="button" onClick={() => router.push("/templates")} style={{ padding:"4px 12px", borderRadius:6, border:"none", background:"#c2410c", color:"#fff", fontWeight:600, cursor:"pointer", fontSize:12, fontFamily:"inherit" }}>It is fine as it is</button>
              : <button type="button" onClick={() => setToCheck(null)} style={{ padding:"4px 12px", borderRadius:6, border:"1px solid #fdba74", background:"#fff", cursor:"pointer", fontSize:12, fontFamily:"inherit" }}>Close</button>}
          </div>
        )}
        {multi && parts.length > 1 && (
          <div role="tablist" aria-label="Sheets" style={{ flexShrink:0, display:"flex", gap:4, padding:"8px 14px 0", overflowX:"auto" }}>
            {parts.map((p, i) => (
              <button key={i} role="tab" aria-selected={i === tab} onClick={() => i !== tab && openSheet(i)}
                style={{ padding:"5px 14px", borderRadius:"7px 7px 0 0", border:"1px solid #e5e7eb", borderBottom:"none", fontSize:12, fontFamily:"inherit", cursor:"pointer",
                  background: i === tab ? "#4f46e5" : "#fff", color: i === tab ? "#fff" : "#374151", fontWeight: i === tab ? 600 : 400 }}>{p.name}</button>
            ))}
          </div>
        )}
        {/* SPREADSHEET */}
        <div style={{ flex:1, minHeight:0, padding:14, overflow:"hidden", display:"flex", flexDirection:"column" }}>
          <div style={{ flex:1, minHeight:0, border:"1px solid #e5e7eb", borderRadius:10, overflow:"hidden", boxShadow:"0 1px 8px rgba(0,0,0,0.06)", background:"#fff" }}>
            {canRenderSheet ? (
              <SheetComp
                key={`${tab}:${overrideN}`}
                initialColumns={existing?.columns ?? []}
                initialData={existingLayout}
                onSheetsChange={handleSheetsChange}
                onShapeChange={setShape}
                openNote={toCheck && (!multi || toCheck.notes[toCheck.at].sheet === tab) ? toCheck.notes[toCheck.at] : null}
                height="100%"
              />
            ) : (
              <div style={{ height:"100%", display:"flex", alignItems:"center", justifyContent:"center", background:"#f9fafb" }}>
                <div style={{ textAlign:"center" }}>
                  <div style={{ width:28, height:28, border:"3px solid #e5e7eb", borderTopColor:"#4f46e5", borderRadius:"50%", margin:"0 auto 10px", animation:"spin 0.7s linear infinite" }} />
                  <p style={{ fontSize:13, color:"#9ca3af" }}>
                    {!SheetComp ? "Loading spreadsheet..." : "Loading template data..."}
                  </p>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
