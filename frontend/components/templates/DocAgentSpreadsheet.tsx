"use client";

import { memo, useState, useRef, useCallback, useEffect, useLayoutEffect, useMemo } from "react";
import { templatesApi, type ShapePreview } from "@/lib/api";
import { editKey, gridOwnsKey, selectKey } from "@/lib/gridKeys";
import { acrossCells, boxKey, cardText, exampleCells, fromClipboard, kindOfText, legend, nextCard, preview, shown, type Box, type CellNote, type ShapeLike } from "@/lib/templateGrid";

interface CellStyle {
  bold?: boolean; italic?: boolean; underline?: boolean; strike?: boolean;
  fontSize?: number; fontFamily?: string; fontColor?: string; bgColor?: string;
  align?: "left" | "center" | "right"; wrap?: boolean;
  borderAll?: boolean; borderOuter?: boolean;
  /** RUN T16: an uploaded Excel file's own borders and number format */
  borders?: Record<string, string>; numberFormat?: string;
}
interface Cell {
  value: string;
  style: CellStyle;
  /** LEGACY. A merge is a RANGE, and `SheetSaveData.merges` is the one place
   *  it lives. These stamped the same fact onto the covered cells and the
   *  anchor, giving three copies that nothing kept in step — the committed
   *  bank_statement_101 template carries `mergeParent` under one of its two
   *  merges and not the other. Read (see `mergeCover`, and
   *  `template_shape._merge_cover` on the server) so grids saved before this
   *  still render; never written. */
  mergeParent?: [number, number];
  mergeSpan?: { rows: number; cols: number };
  /** LEGACY. Written by the old "Repeat row" control, read by nothing: no
   *  backend module ever looked at repeatRows, and `extraction_type:
   *  "lineitem"` (derived from it) is declared in the API schema and never
   *  consumed. It is left on the type so old saved grids still parse; the
   *  editor no longer writes or renders it. Tables are declared instead. */
  repeatRow?: boolean;
}
/** A region the TEMPLATE declares, rather than one the engine has to guess.
 *  Coordinates are inclusive and include the heading line, so the region is
 *  visually identical to the table the user selected.
 *
 *  orientation "rows"    headings across the FIRST ROW, one record per row.
 *  orientation "columns" headings down the FIRST COLUMN, one record per
 *                        column — a transposed table, which the detector
 *                        cannot see at all.
 *
 *  ⚠ These are ABSOLUTE coordinates. Adding insert/delete row or column MUST
 *  shift them in the same change, or a declaration silently points at the
 *  wrong cells. See the matching note in backend/engine/template_shape.py
 *  (_declared_bands) for the exact rules. */
export interface TableRegion {
  type: "table";
  r1: number; c1: number; r2: number; c2: number;
  orientation: "rows" | "columns";
  name?: string;
  /** RUN T16: columns of the table with no heading are gaps, not columns */
  skipBlank?: boolean;
}
/** RUN T16: what a sheet holds beside its words, all optional. */
export interface SheetMore {
  /** sample values, shown grey, never written to the Excel file */
  examples: Record<string, string>;
  /** kept as formulas in the Excel file, never filled in */
  formulas: Record<string, string>;
  /** "this is not a table" */
  notTables: Box[];
  /** empty cells the person said to leave empty */
  noFill: string[];
}
export interface SheetSaveData extends Partial<SheetMore> {
  cells: Record<string, Cell>;
  colWidths: number[];
  merges: Record<string, { rows: number; cols: number }>;
  repeatRows: number[];
  regions?: TableRegion[];
}

/** Every slice of editor state an undo has to restore. */
interface Snapshot {
  cells: Record<string, Cell>;
  merges: Record<string, { rows: number; cols: number }>;
  colWidths: number[];
  regions: TableRegion[];
  more: SheetMore;
}

interface Props {
  initialColumns?: { name: string; type: string; order: number }[];
  initialData?: SheetSaveData | null;
  onSheetsChange?: (data: SheetSaveData) => void;
  /** The shape the ENGINE derived, lifted so the page wrapper can gate Save on
   *  it. The count that should have blocked a zero-slot save was already on
   *  screen in this component and simply unreachable from the save path. */
  onShapeChange?: (shape: ShapePreview | null) => void;
  /** The note shown open, beside its cell (after a save). */
  openNote?: CellNote | null;
  height?: number | string;
}

const moreOf = (d?: Partial<SheetMore> | null): SheetMore => ({
  examples: d?.examples ?? {}, formulas: d?.formulas ?? {}, notTables: d?.notTables ?? [], noFill: d?.noFill ?? [] });
const OWN_KEYS = new Set(["cells", "colWidths", "merges", "repeatRows", "regions", "examples", "formulas", "notTables", "noFill"]);
/** The keys of a saved sheet this editor does not edit: kept as they are. */
const restOf = (d?: object | null): Record<string, unknown> =>
  d ? Object.fromEntries(Object.entries(d).filter(([k]) => !OWN_KEYS.has(k)))
    // a template drawn in this editor: tables it can tell are tables are read as tables
    : { readTables: 2 };
/** How many rows and columns the grid shows: what is used, and room to type. */
const sizeOf = (d?: Partial<SheetSaveData> | null): [number, number] => {
  let R = 0, C = 0;
  [d?.cells, d?.examples, d?.formulas].forEach(m => Object.keys(m ?? {}).forEach(k => {
    const [r, c] = k.split(",").map(Number); R = Math.max(R, r); C = Math.max(C, c); }));
  return [Math.min(1000, Math.max(50, R + 25)), Math.min(100, Math.max(26, C + 5))];
};
const DCW = 120, DRH = 26, RHW = 52, CHH = 26;
const FONTS = ["Arial", "Calibri", "Segoe UI", "Times New Roman", "Georgia", "Courier New", "Verdana"];
const SIZES = [8, 9, 10, 11, 12, 14, 16, 18, 20, 22, 24, 28, 32, 36, 48, 72];
const COLORS = [
  "#000000","#434343","#666666","#999999","#b7b7b7","#cccccc","#d9d9d9","#ffffff",
  "#ff0000","#ff4500","#ff9900","#ffff00","#00ff00","#00ffff","#4a86e8","#0000ff",
  "#9900ff","#ff00ff","#ea9999","#f9cb9c","#ffe599","#b6d7a8","#a2c4c9","#a4c2f4",
  "#4285f4","#34a853","#fbbc05","#ea4335","#c27ba0","#674ea7","#e06666","#f6b26b",
];
const ck = (r: number, c: number) => `${r},${c}`;
const cl = (i: number) => { let r = "", n = i; do { r = String.fromCharCode(65 + (n % 26)) + r; n = Math.floor(n / 26) - 1; } while (n >= 0); return r; };

const IconUndo = () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M3 10h10a8 8 0 0 1 8 8v2"/><path d="M3 10l6-6M3 10l6 6"/></svg>;
const IconRedo = () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M21 10H11a8 8 0 0 0-8 8v2"/><path d="M21 10l-6-6m6 6l-6 6"/></svg>;
const IconBold = () => <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M6 4h8a4 4 0 0 1 4 4 4 4 0 0 1-4 4H6z"/><path d="M6 12h9a4 4 0 0 1 4 4 4 4 0 0 1-4 4H6z"/></svg>;
const IconItalic = () => <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="19" y1="4" x2="10" y2="4"/><line x1="14" y1="20" x2="5" y2="20"/><line x1="15" y1="4" x2="9" y2="20"/></svg>;
const IconUnderline = () => <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M6 3v7a6 6 0 0 0 6 6 6 6 0 0 0 6-6V3"/><line x1="4" y1="21" x2="20" y2="21"/></svg>;
const IconStrike = () => <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="4" y1="12" x2="20" y2="12"/><path d="M17.5 7C17.5 5.067 15.538 3.5 13 3.5c-2.538 0-4.5 1.567-4.5 3.5"/></svg>;
const IconAlignL = () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="15" y2="12"/><line x1="3" y1="18" x2="18" y2="18"/></svg>;
const IconAlignC = () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="3" y1="6" x2="21" y2="6"/><line x1="6" y1="12" x2="18" y2="12"/><line x1="4" y1="18" x2="20" y2="18"/></svg>;
const IconAlignR = () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="3" y1="6" x2="21" y2="6"/><line x1="9" y1="12" x2="21" y2="12"/><line x1="6" y1="18" x2="21" y2="18"/></svg>;
const IconBorderAll = () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"><rect x="3" y="3" width="18" height="18" rx="1"/><line x1="3" y1="9" x2="21" y2="9"/><line x1="3" y1="15" x2="21" y2="15"/><line x1="9" y1="3" x2="9" y2="21"/><line x1="15" y1="3" x2="15" y2="21"/></svg>;
const IconBorderOut = () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="3" width="18" height="18" rx="1"/></svg>;
const IconWrap = () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="3" y1="6" x2="21" y2="6"/><path d="M3 12h15a3 3 0 0 1 0 6H8"/><polyline points="10 15 7 18 10 21"/></svg>;
const IconRepeat = () => <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="17 1 21 5 17 9"/><path d="M3 11V9a4 4 0 0 1 4-4h14"/><polyline points="7 23 3 19 7 15"/><path d="M21 13v2a4 4 0 0 1-4 4H3"/></svg>;
const IconFx = () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M5 19h6m2 0h6M9 4l-4 8 4 8m6-16l4 8-4 8"/></svg>;

export default function DocAgentSpreadsheet({ initialColumns = [], initialData, onSheetsChange, onShapeChange, openNote, height = 500 }: Props) {
  const [[ROWS, COLS], setSize] = useState<[number, number]>(() => sizeOf(initialData));
  const [more, setMore] = useState<SheetMore>(() => moreOf(initialData));
  const rest = useRef<Record<string, unknown>>(restOf(initialData));
  const [answered, setAnswered] = useState<Set<string>>(new Set());   // cards already answered
  const opened = useRef(!initialData);       // an existing template's tables are not asked about
  const [showPreview, setShowPreview] = useState(false);
  const initCells = (): Record<string, Cell> => {
    if (initialData?.cells) return initialData.cells;
    const c: Record<string, Cell> = {};
    initialColumns.forEach((col, i) => {
      if (i < COLS) c[ck(0, i)] = { value: col.name, style: { bold: true, fontSize: 11 } };
    });
    return c;
  };

  const [cells, setCells] = useState<Record<string, Cell>>(initCells);
  // A WIDTH THE USER DID NOT SET IS NOT A WIDTH.
  //
  // `colWidths` was initialised to Array(COLS).fill(DCW) and saved verbatim, so
  // every template arrived at the server declaring an explicit width for all 26
  // columns. The exporter honours a stored width as "the width the user
  // dragged" and auto-fits only where there is none — so auto-fit never ran on
  // any real template, every column came out 17 characters wide, and long
  // labels were truncated. Every fixture in the repo has `colWidths: []`, which
  // is why the export test and the harness both passed.
  //
  // The array still has to be dense for RENDERING, so what changes is what is
  // PERSISTED: a column the user never dragged is saved as 0, which the
  // exporter reads as "no stored width, fit it".
  const hydrate = (w?: number[]) =>
    Array.from({ length: Math.max(COLS, w?.length ?? 0) }, (_, i) => (w?.[i] ?? 0) > 0 ? (w as number[])[i] : DCW);
  const sizedFrom = (w?: number[]) =>
    new Set<number>((w ?? []).map((v, i) => (v > 0 && v !== DCW ? i : -1)).filter(i => i >= 0));

  const [colWidths, setColWidths] = useState<number[]>(() => hydrate(initialData?.colWidths));
  // Which columns the user actually dragged. A legacy grid saved by the old
  // editor reads as "none of them", which is exactly what it means.
  const sizedCols = useRef<Set<number>>(sizedFrom(initialData?.colWidths));
  const [merges, setMerges] = useState<Record<string, { rows: number; cols: number }>>(() => initialData?.merges ?? {});
  const [regions, setRegions] = useState<TableRegion[]>(() => initialData?.regions ?? []);

  // FIX: Sync state when initialData arrives after mount.
  // useState initializer only runs once — if initialData is null on first render
  // (API still loading) and arrives later, cells/merges/colWidths never update.
  // We use a ref to track the last initialData we loaded so we only sync once
  // per unique initialData object (identified by savedAt timestamp).
  const loadedTimestampRef = useRef<string | null>(null);
  useEffect(() => {
    if (!initialData) return;
    // Use savedAt as a unique identifier for this version of the template
    const savedAt = (initialData as any).savedAt ?? JSON.stringify(Object.keys(initialData.cells ?? {}).slice(0, 3));
    if (loadedTimestampRef.current === savedAt) return; // already loaded this version
    loadedTimestampRef.current = savedAt;
    setCells(initialData.cells ?? {});
    setMerges(initialData.merges ?? {});
    setColWidths(hydrate(initialData.colWidths));
    sizedCols.current = sizedFrom(initialData.colWidths);
    setRegions(initialData.regions ?? []);
    setMore(moreOf(initialData));
    rest.current = restOf(initialData);
    opened.current = false;
    setSize(sizeOf(initialData));
    // Notify parent so sheetDataRef is populated — but only with the loaded data
    // NOT called again after user edits (notify is called by upd/markExtract etc.)
    onSheetsChange?.(initialData);
  }, [initialData]); // eslint-disable-line react-hooks/exhaustive-deps
  const [selR, setSelR] = useState(0);
  const [selC, setSelC] = useState(0);
  const [rng, setRng] = useState({ r1: 0, c1: 0, r2: 0, c2: 0 });
  const [ctrlSel, setCtrlSel] = useState<Set<string>>(new Set()); // Ctrl+click multi-select
  const [editR, setEditR] = useState<number | null>(null);
  const [editC, setEditC] = useState<number | null>(null);
  const [editVal, setEditVal] = useState("");
  // UNDO COVERS ALL FOUR SLICES OF EDITOR STATE.
  // History used to hold `cells` alone, so undoing a merge restored the cell
  // values and left the merge itself in place, and undoing a declared table
  // was not possible at all — the region list was never snapshotted. A
  // snapshot is the whole editable state or it is not an undo.
  const [hist, setHist] = useState<Snapshot[]>([]);
  const [redoStack, setRedoStack] = useState<Snapshot[]>([]);
  const [fcp, setFcp] = useState(false);
  const [bcp, setBcp] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const mouseDown = useRef(false);
  const clipboard = useRef<Record<string, Cell> | null>(null);
  const gridRef = useRef<HTMLDivElement>(null);

  const buildSaveData = useCallback((c: Record<string, Cell>, m: Record<string, { rows: number; cols: number }>, cw: number[], rg: TableRegion[], mo: SheetMore): SheetSaveData => {
    // THE ONE RULE (Phase 2a): a cell with text is a static label, an empty
    // cell is a slot. There is no separate "extract here" marker any more —
    // it was a second way of saying the same thing, and the two could
    // disagree. The server derives the template's shape from this grid alone.
    //
    // `repeatRows` is now derived from the DECLARED tables rather than from a
    // per-cell flag, so it still describes the line-item rows for anything
    // reading the saved shape — but there is only one place that decides what
    // a table is.
    const rows = new Set<number>();
    rg.forEach(g => {
      if (g.orientation !== "rows") return;
      for (let r = Math.min(g.r1, g.r2) + 1; r <= Math.max(g.r1, g.r2); r++) rows.add(r);
    });
    return { ...rest.current, cells: c,
             colWidths: cw.map((w, i) => (sizedCols.current.has(i) ? w : 0)),
             merges: m,
             repeatRows: [...rows].sort((a, b) => a - b), regions: rg,
             ...(Object.keys(mo.examples).length ? { examples: mo.examples } : {}),
             ...(Object.keys(mo.formulas).length ? { formulas: mo.formulas } : {}),
             ...(mo.notTables.length ? { notTables: mo.notTables } : {}),
             ...(mo.noFill.length ? { noFill: mo.noFill } : {}) };
  }, []);

  const notify = useCallback((c: Record<string, Cell>, m: Record<string, { rows: number; cols: number }>, cw: number[], mo?: SheetMore) => {
    onSheetsChange?.(buildSaveData(c, m, cw, regions, mo ?? more));
  }, [onSheetsChange, buildSaveData, regions, more]);

  /** "r,c" of every cell a merge covers, excluding each merge's own anchor.
   *
   *  `merges` is the ONE source of truth for what is merged. The editor used
   *  to also stamp `mergeParent` onto each covered cell and `mergeSpan` onto
   *  the anchor, so the same fact lived in three places and nothing kept them
   *  in step — the committed bank_statement_101 template has `mergeParent` on
   *  the cells under one of its two merges and not the other. Legacy grids are
   *  still read here so they render, but nothing writes those fields any more.
   *  `template_shape._merge_cover` does exactly this on the server. */
  const mergeCover = useMemo(() => {
    const out = new Set<string>();
    Object.entries(merges).forEach(([k, span]) => {
      const [r, c] = k.split(",").map(Number);
      for (let rr = r; rr < r + (span?.rows ?? 1); rr++)
        for (let cc = c; cc < c + (span?.cols ?? 1); cc++)
          if (rr !== r || cc !== c) out.add(ck(rr, cc));
    });
    Object.entries(cells).forEach(([k, cell]) => {   // legacy grids
      const mp = cell?.mergeParent;
      if (mp && ck(mp[0], mp[1]) !== k) out.add(k);
    });
    return out;
  }, [merges, cells]);

  const cs: CellStyle = useMemo(() => cells[ck(selR, selC)]?.style ?? {}, [cells, selR, selC]);
  const curCell = useMemo(() => cells[ck(selR, selC)], [cells, selR, selC]);

  const snap = useCallback((): Snapshot => ({
    cells: { ...cells }, merges: { ...merges },
    colWidths: [...colWidths], regions: [...regions], more,
  }), [cells, merges, colWidths, regions, more]);

  const ph = useCallback(() => {
    setHist(h => [...h.slice(-49), snap()]);
    setRedoStack([]);
  }, [snap]);

  const restore = useCallback((p: Snapshot) => {
    setCells(p.cells); setMerges(p.merges);
    setColWidths(p.colWidths); setRegions(p.regions); setMore(p.more);
    onSheetsChange?.(buildSaveData(p.cells, p.merges, p.colWidths, p.regions, p.more));
  }, [onSheetsChange, buildSaveData]);

  const upd = useCallback((next: Record<string, Cell>, nm?: Record<string, { rows: number; cols: number }>, ncw?: number[], mo?: SheetMore) => {
    setCells(next);
    const m = nm ?? merges, cw = ncw ?? colWidths;
    if (nm) setMerges(nm);
    if (mo) setMore(mo);
    notify(next, m, cw, mo);
  }, [merges, colWidths, notify]);

  const applyStyle = useCallback((patch: Partial<CellStyle>) => {
    ph();
    const r1 = Math.min(selR, rng.r2), r2 = Math.max(selR, rng.r2);
    const c1 = Math.min(selC, rng.c2), c2 = Math.max(selC, rng.c2);
    const next = { ...cells };
    for (let r = r1; r <= r2; r++) for (let c = c1; c <= c2; c++) {
      const k = ck(r, c);
      next[k] = { ...(next[k] ?? { value: "", style: {} }), style: { ...(next[k]?.style ?? {}), ...patch } };
    }
    upd(next);
  }, [cells, selR, selC, rng, ph, upd]);

  // All currently selected cell keys — range union ctrl-clicked cells
  const allSelectedKeys = useMemo(() => {
    const keys = new Set<string>(ctrlSel);
    const r1 = Math.min(rng.r1, rng.r2), r2 = Math.max(rng.r1, rng.r2);
    const c1 = Math.min(rng.c1, rng.c2), c2 = Math.max(rng.c1, rng.c2);
    for (let r = r1; r <= r2; r++)
      for (let c = c1; c <= c2; c++)
        keys.add(ck(r, c));
    return keys;
  }, [rng, ctrlSel]);

  // ── DECLARING A TABLE ──────────────────────────────────────────────────────
  // This replaces "Repeat row", which wrote a `repeatRow` flag across all 26
  // columns of a row that no part of the extraction pipeline ever read — a
  // second, silent source of truth about what a table is.
  //
  // A declaration is the table AS SELECTED, heading line included, plus which
  // way its records run. The engine reads it instead of inferring; everything
  // not declared is still inferred, so nothing that works today changes.

  const setRegionsAndNotify = useCallback((next: TableRegion[]) => {
    ph();
    setRegions(next);
    onSheetsChange?.(buildSaveData(cells, merges, colWidths, next, more));
  }, [cells, merges, colWidths, more, onSheetsChange, buildSaveData, ph]);

  const regionAt = useCallback((r: number, c: number) =>
    regions.findIndex(g => r >= Math.min(g.r1, g.r2) && r <= Math.max(g.r1, g.r2)
                        && c >= Math.min(g.c1, g.c2) && c <= Math.max(g.c1, g.c2)),
    [regions]);

  const selBox = useMemo(() => ({
    r1: Math.min(rng.r1, rng.r2), r2: Math.max(rng.r1, rng.r2),
    c1: Math.min(rng.c1, rng.c2), c2: Math.max(rng.c1, rng.c2),
  }), [rng]);

  const markTable = useCallback((orientation: "rows" | "columns") => {
    const { r1, r2, c1, c2 } = selBox;
    // A one-line selection cannot be a table: rows-orientation needs a heading
    // row plus data rows beneath, columns-orientation a heading column plus
    // record columns beside it. Refuse rather than declare something empty.
    if (orientation === "rows" ? r2 <= r1 : c2 <= c1) return;
    // Replace any region the selection overlaps — one declaration per area.
    const kept = regions.filter(g =>
      Math.max(g.r1, g.r2) < r1 || Math.min(g.r1, g.r2) > r2 ||
      Math.max(g.c1, g.c2) < c1 || Math.min(g.c1, g.c2) > c2);
    setRegionsAndNotify([...kept, { type: "table", r1, c1, r2, c2, orientation }]);
  }, [selBox, regions, setRegionsAndNotify]);

  const clearTable = useCallback(() => {
    const i = regionAt(selR, selC);
    if (i < 0) return;
    setRegionsAndNotify(regions.filter((_, j) => j !== i));
  }, [regionAt, selR, selC, regions, setRegionsAndNotify]);

  const doUndo = useCallback(() => {
    if (!hist.length) return;
    setRedoStack(r => [...r, snap()]);
    setHist(h => h.slice(0, -1));
    restore(hist[hist.length - 1]);
  }, [hist, snap, restore]);

  const doRedo = useCallback(() => {
    if (!redoStack.length) return;
    setHist(h => [...h, snap()]);
    setRedoStack(r => r.slice(0, -1));
    restore(redoStack[redoStack.length - 1]);
  }, [redoStack, snap, restore]);

  // The engine's answer for this sheet (declared here: an edit needs it).
  const [shape, setShape] = useState<ShapePreview | null>(null);
  const exampleKeys = useMemo(() => exampleCells(shape as ShapeLike), [shape]);
  /** The text a cell shows: the template's words, a formula, or an example. */
  const textAt = useCallback((k: string) => cells[k]?.value || more.formulas[k] || more.examples[k] || "", [cells, more]);
  /** One cell's text, put where it belongs (words, formula, example). */
  const placeText = (k: string, text: string, next: Record<string, Cell>, mo: SheetMore) => {
    const kind = kindOfText(text, k, exampleKeys);
    const keep = more.examples[k] !== undefined && text.trim() && kind === "label";   // an example stays one
    delete mo.examples[k]; delete mo.formulas[k];
    if (kind === "formula") mo.formulas[k] = text.trim();
    else if (kind === "example" || keep) mo.examples[k] = text.trim();
    next[k] = { ...(next[k] ?? { style: {} }), value: kind === "label" && !keep ? text : "" };
  };
  const copyMore = (): SheetMore => ({ ...more, examples: { ...more.examples }, formulas: { ...more.formulas } });

  // commitEdit with direction — SINGLE source of navigation after edit
  const commitEdit = useCallback((dr: number = 0, dc: number = 0) => {
    if (editR === null || editC === null) return;
    const k = ck(editR, editC);
    const next = { ...cells }, mo = copyMore();
    if (editVal !== textAt(k)) { ph(); placeText(k, editVal, next, mo); }
    const savedR = editR, savedC = editC;
    setEditR(null); setEditC(null); setEditVal("");
    if (editVal !== textAt(k)) upd(next, undefined, undefined, mo);
    if (dr !== 0 || dc !== 0) {
      const nr = Math.max(0, Math.min(ROWS - 1, savedR + dr));
      const nc = Math.max(0, Math.min(COLS - 1, savedC + dc));
      setSelR(nr); setSelC(nc); setRng({ r1: nr, c1: nc, r2: nr, c2: nc });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [editR, editC, editVal, cells, more, exampleKeys, textAt, ph, upd, ROWS, COLS]);

  // The cell input unmounts when an edit ends; focus would fall to the page
  // body and every key after it would be lost. Give it back to the grid.
  // SYNCHRONOUS: a Tab pressed right after another must find the grid
  // focused (the browser test typed faster than a deferred focus). The
  // input's blur that this causes must not commit a second time.
  const skipBlur = useRef(false);
  const refocusGrid = () => {
    skipBlur.current = true;
    gridRef.current?.focus({ preventScroll: true });
    setTimeout(() => { skipBlur.current = false; }, 0);
  };
  const cancelEdit = () => { setEditR(null); setEditC(null); setEditVal(""); refocusGrid(); };
  const onEditKey = (e: React.KeyboardEvent, inCell: boolean) => {
    e.stopPropagation();
    const a = editKey({ key: e.key, shift: e.shiftKey });
    if (a.kind === "commit") { e.preventDefault(); commitEdit(inCell ? a.dr : 0, a.dc); refocusGrid(); }
    else if (a.kind === "cancel") { e.preventDefault(); cancelEdit(); }
  };
  const onEditBlur = () => { if (!skipBlur.current) commitEdit(0, 0); };

  // Keys typed between "start editing" and the cell input taking focus (one
  // render) used to be lost or restart the edit: "Total" typed fast after Tab
  // came out "Ttal" (found by the browser test). They are appended instead.
  const editStarting = useRef(false);
  const startEdit = useCallback((r: number, c: number, initChar?: string) => {
    editStarting.current = true;
    setEditR(r); setEditC(c);
    setEditVal(initChar !== undefined ? initChar : textAt(ck(r, c)));
    editCaretEnd.current = initChar !== undefined;
  }, [textAt]);

  // Focus the cell input in the SAME commit that mounts it (a layout effect),
  // so the very next key press — Enter, Tab, another letter — lands in it.
  const editCaretEnd = useRef(false);
  useLayoutEffect(() => {
    if (editR === null) return;
    const inp = inputRef.current;
    editStarting.current = false;
    if (inp && document.activeElement !== inp) {
      inp.focus();
      const l = inp.value.length;
      inp.setSelectionRange(editCaretEnd.current ? l : 0, l);
    }
  }, [editR, editC]);

  const nav = useCallback((dr: number, dc: number) => {
    const nr = Math.max(0, Math.min(ROWS - 1, selR + dr));
    const nc = Math.max(0, Math.min(COLS - 1, selC + dc));
    setSelR(nr); setSelC(nc); setRng({ r1: nr, c1: nc, r2: nr, c2: nc });
  }, [selR, selC, ROWS, COLS]);

  useEffect(() => {
    const el = gridRef.current;
    if (!el) return;
    const cw = el.clientWidth;
    const ch = el.clientHeight;
    // Pixel offset of selected cell from container top-left (before scroll)
    const cellTop    = CHH + selR * DRH;
    const cellLeft   = RHW + colWidths.slice(0, selC).reduce((a, b) => a + b, 0);
    const cellBottom = cellTop + DRH;
    const cellRight  = cellLeft + (colWidths[selC] ?? DCW);
    // Scroll vertically — account for sticky column header (CHH)
    if (cellTop - CHH < el.scrollTop) {
      el.scrollTop = cellTop - CHH;
    } else if (cellBottom > el.scrollTop + ch) {
      el.scrollTop = cellBottom - ch;
    }
    // Scroll horizontally — account for sticky row header (RHW)
    if (cellLeft - RHW < el.scrollLeft) {
      el.scrollLeft = cellLeft - RHW;
    } else if (cellRight > el.scrollLeft + cw) {
      el.scrollLeft = cellRight - cw;
    }
  }, [selR, selC, colWidths]);

  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (editStarting.current && e.key.length === 1 && !e.ctrlKey && !e.metaKey) {
        e.preventDefault(); setEditVal(v => v + e.key); return;
      }
      const a = document.activeElement as HTMLElement;
      // A7: the grid takes keys only when focus is IN it and no dialog sits on
      // top (lib/gridKeys.ts). It used to take them from the whole window.
      const grid = gridRef.current;
      const focusInGrid = !!grid && !!a && (a === grid || grid.contains(a));
      const dialogOpen = !!document.querySelector('[role="dialog"], [aria-modal="true"]');
      if (!gridOwnsKey({ focusInGrid, dialogOpen, editing: editR !== null })) return;
      if (a && (a.tagName === "INPUT" || a.tagName === "SELECT" || a.tagName === "TEXTAREA") && !a.dataset.grid) return;
      const t = selectKey({ key: e.key, shift: e.shiftKey, col: selC, cols: COLS });
      if (t.kind === "move") { e.preventDefault(); nav(t.dr, t.dc); setCtrlSel(new Set()); return; }
      if (t.kind === "leave") return;     // let focus leave the grid: no trap

      if (e.ctrlKey || e.metaKey) {
        if (e.key === "z") { e.preventDefault(); doUndo(); return; }
        if (e.key === "y") { e.preventDefault(); doRedo(); return; }
        if (e.key === "b") { e.preventDefault(); applyStyle({ bold: !cs.bold }); return; }
        if (e.key === "i") { e.preventDefault(); applyStyle({ italic: !cs.italic }); return; }
        if (e.key === "u") { e.preventDefault(); applyStyle({ underline: !cs.underline }); return; }
        if (e.key === "c") {
          e.preventDefault();
          const r1 = Math.min(selR, rng.r2), r2 = Math.max(selR, rng.r2);
          const c1 = Math.min(selC, rng.c2), c2 = Math.max(selC, rng.c2);
          const copied: Record<string, Cell> = {};
          for (let r = r1; r <= r2; r++) for (let c = c1; c <= c2; c++) {
            const k = ck(r, c); if (cells[k]) copied[ck(r - r1, c - c1)] = JSON.parse(JSON.stringify(cells[k]));
          }
          clipboard.current = copied;
          return;
        }
        if (e.key === "x") {
          e.preventDefault();
          const r1 = Math.min(selR, rng.r2), r2 = Math.max(selR, rng.r2);
          const c1 = Math.min(selC, rng.c2), c2 = Math.max(selC, rng.c2);
          const copied: Record<string, Cell> = {};
          for (let r = r1; r <= r2; r++) for (let c = c1; c <= c2; c++) {
            const k = ck(r, c); if (cells[k]) copied[ck(r - r1, c - c1)] = JSON.parse(JSON.stringify(cells[k]));
          }
          clipboard.current = copied;
          ph();
          const next = { ...cells };
          for (let r = r1; r <= r2; r++) for (let c = c1; c <= c2; c++) {
            const k = ck(r, c); if (next[k]) next[k] = { ...next[k], value: "" };
          }
          upd(next);
          return;
        }
        if (e.key === "v" && clipboard.current) {
          e.preventDefault(); ph();
          const copied = clipboard.current;
          const next = { ...cells };
          Object.entries(copied).forEach(([relKey, cell]) => {
            const [dr, dc] = relKey.split(",").map(Number);
            const tr = selR + dr, tc = selC + dc;
            if (tr < ROWS && tc < COLS) {
              const k = ck(tr, tc);
              next[k] = JSON.parse(JSON.stringify(cell));
              delete next[k].mergeParent; delete next[k].mergeSpan;
            }
          });
          upd(next);
          return;
        }
        return;
      }

      // Arrow navigation — with Ctrl and Shift modifiers
      if (["ArrowUp","ArrowDown","ArrowLeft","ArrowRight"].includes(e.key)) {
        e.preventDefault();
        const dr = e.key === "ArrowUp" ? -1 : e.key === "ArrowDown" ? 1 : 0;
        const dc = e.key === "ArrowLeft" ? -1 : e.key === "ArrowRight" ? 1 : 0;

        if (e.ctrlKey || e.metaKey) {
          // Ctrl+Arrow — jump to edge of data (like Excel)
          let r = selR + dr, c = selC + dc;
          // Find last cell with content in this direction
          while (r >= 0 && r < ROWS && c >= 0 && c < COLS) {
            if (cells[ck(r, c)]?.value) {
              // Continue while there's content
              const nextR = r + dr, nextC = c + dc;
              if (nextR < 0 || nextR >= ROWS || nextC < 0 || nextC >= COLS || !cells[ck(nextR, nextC)]?.value) break;
              r = nextR; c = nextC;
            } else break;
          }
          r = Math.max(0, Math.min(ROWS - 1, r));
          c = Math.max(0, Math.min(COLS - 1, c));
          if (e.shiftKey) {
            // Ctrl+Shift+Arrow — extend selection to edge
            setRng(p => ({ ...p, r2: r, c2: c }));
          } else {
            setSelR(r); setSelC(c);
            setRng({ r1: r, c1: c, r2: r, c2: c });
            setCtrlSel(new Set());
          }
        } else if (e.shiftKey) {
          // Shift+Arrow — extend selection by one cell
          setRng(p => ({
            ...p,
            r2: Math.max(0, Math.min(ROWS - 1, p.r2 + dr)),
            c2: Math.max(0, Math.min(COLS - 1, p.c2 + dc)),
          }));
        } else {
          // Normal arrow — move selection
          nav(dr, dc);
          setCtrlSel(new Set());
        }
        return;
      }

      else if (e.key === "Enter") { e.preventDefault(); nav(1, 0); }
      else if (e.key === "F2") { e.preventDefault(); startEdit(selR, selC); }
      else if (e.key === "Delete" || e.key === "Backspace") {
        e.preventDefault(); ph();
        const r1 = Math.min(selR, rng.r2), r2 = Math.max(selR, rng.r2);
        const c1 = Math.min(selC, rng.c2), c2 = Math.max(selC, rng.c2);
        const next = { ...cells }, mo = copyMore();
        for (let r = r1; r <= r2; r++) for (let c = c1; c <= c2; c++) {
          const k = ck(r, c); if (next[k]) next[k] = { ...next[k], value: "" };
          delete mo.examples[k]; delete mo.formulas[k];
        }
        upd(next, undefined, undefined, mo);
      }
      else if (e.key.length === 1 && !e.ctrlKey && !e.metaKey) {
        e.preventDefault();
        startEdit(selR, selC, e.key);
      }
    };
    window.addEventListener("keydown", h);
    // Text copied from Excel (or anywhere): its rows and columns land on cells.
    const p = (e: ClipboardEvent) => {
      const grid = gridRef.current, a = document.activeElement;
      if (editR !== null || clipboard.current || !grid || !a || !(a === grid || grid.contains(a))) return;
      const rows = fromClipboard(e.clipboardData?.getData("text/plain") ?? "");
      if (!rows.length) return;
      e.preventDefault(); ph();
      const next = { ...cells }, mo = copyMore();
      rows.forEach((row, i) => row.forEach((t, j) => {
        if (selR + i < ROWS && selC + j < COLS && t.trim()) placeText(ck(selR + i, selC + j), t.trim().slice(0, 500), next, mo);
      }));
      upd(next, undefined, undefined, mo);
    };
    window.addEventListener("paste", p);
    return () => { window.removeEventListener("keydown", h); window.removeEventListener("paste", p); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [editR, selR, selC, rng, cells, more, cs, nav, startEdit, applyStyle, doUndo, doRedo, ph, upd, ROWS, COLS]);

  const mergeCells = useCallback(() => {
    const r1 = Math.min(selR, rng.r2), r2 = Math.max(selR, rng.r2);
    const c1 = Math.min(selC, rng.c2), c2 = Math.max(selC, rng.c2);
    if (r1 === r2 && c1 === c2) return; ph();
    const nm = { ...merges, [ck(r1, c1)]: { rows: r2 - r1 + 1, cols: c2 - c1 + 1 } };
    const next = { ...cells };
    for (let r = r1; r <= r2; r++) for (let c = c1; c <= c2; c++) {
      if (r !== r1 || c !== c1) next[ck(r, c)] = { ...(next[ck(r, c)] ?? { style: {} }), value: "" };
    }
    next[ck(r1, c1)] = { ...(next[ck(r1, c1)] ?? { style: {} }), value: next[ck(r1, c1)]?.value ?? "" };
    setSelR(r1); setSelC(c1); setRng({ r1, c1, r2: r1, c2: c1 }); upd(next, nm);
  }, [selR, selC, rng, cells, merges, ph, upd]);

  const splitCells = useCallback(() => {
    const k = ck(selR, selC); if (!merges[k]) return; ph();
    const { rows, cols } = merges[k]; const nm = { ...merges }; delete nm[k];
    const next = { ...cells };
    for (let r = selR; r < selR + rows; r++) for (let c = selC; c < selC + cols; c++) {
      if (r !== selR || c !== selC) { const nc = { ...(next[ck(r, c)] ?? { style: {} }) }; delete nc.mergeParent; next[ck(r, c)] = nc; }
    }
    const nc = { ...(next[k] ?? { value: "", style: {} }) }; delete nc.mergeSpan; next[k] = nc; upd(next, nm);
  }, [selR, selC, cells, merges, ph, upd]);

  const startColResize = useCallback((e: React.MouseEvent, c: number) => {
    e.preventDefault(); e.stopPropagation();
    const sx = e.clientX, sw = colWidths[c];
    const mv = (ev: MouseEvent) => {
      const nw = Math.max(30, sw + ev.clientX - sx);
      setColWidths(p => { const n = [...p]; n[c] = nw; return n; });
    };
    const up = (ev: MouseEvent) => {
      document.removeEventListener("mousemove", mv);
      document.removeEventListener("mouseup", up);
      // Notify parent with updated colWidths so the new width is saved
      const nw = Math.max(30, sw + ev.clientX - sx);
      sizedCols.current.add(c);
      setColWidths(p => {
        const n = [...p]; n[c] = nw;
        notify(cells, merges, n);
        return n;
      });
    };
    document.addEventListener("mousemove", mv);
    document.addEventListener("mouseup", up);
  }, [colWidths, cells, merges, notify]);

  // WHICH CELLS ARE FILLED IN is answered by the engine, not re-derived here:
  // one implementation (template_shape.compute_shape), so what is shown is
  // what will be filled. Asked 400 ms after the last change; a slower answer
  // to an older question is cancelled.
  const [showSlots, setShowSlots] = useState(true);
  useEffect(() => {
    const stop = new AbortController();
    const t = setTimeout(async () => {
      try {
        const d = await templatesApi.shape(buildSaveData(cells, merges, colWidths, regions, more), stop.signal);
        if (stop.signal.aborted) return;
        if (!opened.current) {
          // an existing template: its tables are not asked about
          opened.current = true;
          setAnswered(new Set([...(d.suggestions ?? []).filter(s => s.sure).map(s => boxKey(s)),
            ...(d.bands ?? []).map(b => boxKey({ r1: b.header_row, c1: b.c1 ?? 0, r2: b.end_row, c2: b.c2 ?? 0 }))]));
        }
        setShape(d);
        onShapeChange?.(d);
      } catch {
        // On failure show NOTHING rather than guessing: a wrong mark tells the
        // user a cell will be filled when it will not. The wrapper is told too.
        if (!stop.signal.aborted) { setShape(null); onShapeChange?.(null); }
      }
    }, 400);
    return () => { stop.abort(); clearTimeout(t); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cells, merges, regions, more]);

  const fillKeys = useMemo(() => new Set([...(shape?.field_cells ?? []), ...(shape?.band_cells ?? [])]), [shape]);
  const tableCells = useMemo(() => new Set(shape?.band_cells ?? []), [shape]);
  /** "r,c" of every table heading, whoever said it is a table. */
  const headKeys = useMemo(() => {
    const out = new Set<string>();
    (shape?.bands ?? []).forEach(b => {
      if (b.orientation === "columns") return;
      for (let c = b.c1 ?? 0; c <= (b.c2 ?? -1); c++) out.add(ck(b.header_row, c));
    });
    return out;
  }, [shape]);
  const newRowRows = useMemo(() => new Set((shape?.bands ?? []).filter(b => b.orientation !== "columns").map(b => b.start_row)), [shape]);
  const isSlot = useCallback((r: number, c: number) => fillKeys.has(ck(r, c)), [fillKeys]);
  const curRegion = useMemo(() => {
    const i = regionAt(selR, selC);
    return i < 0 ? null : regions[i];
  }, [regionAt, selR, selC, regions]);
  const across = useMemo(() => acrossCells(shape as ShapeLike), [shape]);
  const notes = useMemo(() => {
    const out: Record<string, string> = {};
    for (const n of shape?.notes ?? []) { const k = ck(n.row, n.col); out[k] = out[k] ? `${out[k]} ${n.text}` : n.text; }
    return out;
  }, [shape]);
  const openKey = openNote ? ck(openNote.row, openNote.col) : "";
  useEffect(() => {
    if (!openNote) return;
    const { row, col } = openNote;
    setSelR(row); setSelC(col); setRng({ r1: row, c1: col, r2: row, c2: col });
    gridRef.current?.querySelector(`td[data-cell="${row},${col}"]`)?.scrollIntoView({ block: "center", inline: "nearest" });
  }, [openNote]);
  const explained = legend(shape as ShapeLike, Object.values(cells).filter(c => c?.value?.trim()).length,
                           Object.keys(more.examples).length, Object.keys(more.formulas).length);

  // ── ONE QUESTION AT A TIME (lib/templateGrid.ts) ─────────────────────────
  const ask = useMemo(() => nextCard(shape as ShapeLike, regions, more.notTables, cells, answered),
                      [shape, regions, more.notTables, cells, answered]);
  const answer = (how: "yes" | "no" | "across") => {
    if (!ask) return;
    setAnswered(p => new Set(p).add(ask.key));
    if (ask.kind === "example") {
      if (how !== "yes") return;
      ph();
      const next = { ...cells }, mo = copyMore();
      ask.cells.forEach(k => { mo.examples[k] = (next[k]?.value ?? "").trim(); next[k] = { ...next[k], value: "" }; });
      upd(next, undefined, undefined, mo);
      return;
    }
    if (how === "no") {
      ph();
      const { r1, c1, r2, c2 } = ask.region;
      upd(cells, undefined, undefined, { ...more, notTables: [...more.notTables, { r1, c1, r2, c2 }] });
      return;
    }
    setRegionsAndNotify([...regions, how === "across" ? { ...ask.region, orientation: "columns" } : ask.region]);
  };
  const toggleExample = () => {
    ph();
    const next = { ...cells }, mo = copyMore();
    const keys = [...allSelectedKeys].filter(k => textAt(k));
    const back = keys.length > 0 && keys.every(k => mo.examples[k] !== undefined);
    keys.forEach(k => {
      const t = textAt(k);
      delete mo.examples[k]; delete mo.formulas[k];
      if (!back) mo.examples[k] = t;
      next[k] = { ...(next[k] ?? { style: {} }), value: back ? t : "" };
    });
    upd(next, undefined, undefined, mo);
  };
  const toggleFill = () => {
    ph();
    const keys = [...allSelectedKeys].filter(k => !textAt(k));
    const off = new Set(more.noFill);
    const all = keys.length > 0 && keys.every(k => off.has(k));
    keys.forEach(k => (all ? off.delete(k) : off.add(k)));
    upd(cells, undefined, undefined, { ...more, noFill: [...off] });
  };

  const tb = (active = false): React.CSSProperties => ({
    display: "flex", alignItems: "center", justifyContent: "center",
    padding: "3px 7px", minWidth: 28, height: 28,
    borderRadius: 5, border: `1px solid ${active ? "#4f46e5" : "transparent"}`,
    background: active ? "#ede9fe" : "transparent",
    color: active ? "#4f46e5" : "#374151",
    cursor: "pointer", userSelect: "none" as const, transition: "all 0.1s", fontSize: 12, fontFamily: "inherit",
  });
  const word: React.CSSProperties = { minWidth: "auto", padding: "3px 9px", fontSize: 11, fontWeight: 600, border: "1px solid #e5e7eb", whiteSpace: "nowrap" };
  const sep: React.CSSProperties = { width: 1, height: 20, background: "#e5e7eb", margin: "0 3px", flexShrink: 0 };

  const ColorPicker = ({ onPick, onClose }: { onPick: (c: string) => void; onClose: () => void }) => (
    <div onClick={e => e.stopPropagation()} style={{ position: "absolute", top: 34, left: 0, zIndex: 300, background: "#fff", border: "1px solid #e5e7eb", borderRadius: 8, padding: 8, boxShadow: "0 4px 16px rgba(0,0,0,0.12)", display: "grid", gridTemplateColumns: "repeat(8,22px)", gap: 3, width: 208 }}>
      <div onClick={() => { onPick(""); onClose(); }} style={{ width: 22, height: 22, background: "#fff", border: "1px solid #ddd", borderRadius: 3, cursor: "pointer", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 10, color: "#999" }}>x</div>
      {COLORS.map(c => (
        <div key={c} onClick={() => { onPick(c); onClose(); }}
          style={{ width: 22, height: 22, background: c, borderRadius: 3, cursor: "pointer", border: c === "#ffffff" ? "1px solid #ddd" : "none" }}
          onMouseEnter={e => (e.currentTarget.style.transform = "scale(1.2)")}
          onMouseLeave={e => (e.currentTarget.style.transform = "scale(1)")}
        />
      ))}
    </div>
  );

  const formulaVal = editR !== null ? editVal : textAt(ck(selR, selC));
  const previewRows = useMemo(() => showPreview ? preview(cells, shape as ShapeLike, more.examples, more.formulas) : [],
                              [showPreview, cells, shape, more]);

  // Handlers the rows call, behind one stable object: a row is redrawn when
  // ITS cells change, not on every key typed somewhere else (200 x 30 sheets).
  const act = useRef<RowActions>(null!);
  act.current = {
    click: (e, r, c) => {
      if (e.ctrlKey || e.metaKey) {
        setCtrlSel(prev => { const n = new Set(prev), k = ck(r, c); if (n.has(k)) n.delete(k); else n.add(k); return n; });
      } else if (e.shiftKey) setRng(p => ({ ...p, r2: r, c2: c }));
      else { setSelR(r); setSelC(c); setRng({ r1: r, c1: c, r2: r, c2: c }); setCtrlSel(new Set()); }
    },
    down: (e, r, c) => {
      if (e.button !== 0 || e.shiftKey || e.ctrlKey || e.metaKey) return;
      mouseDown.current = true; setSelR(r); setSelC(c); setRng({ r1: r, c1: c, r2: r, c2: c });
    },
    enter: (r, c) => { if (mouseDown.current) setRng(p => ({ ...p, r2: r, c2: c })); },
    edit: (r, c) => startEdit(r, c),
    row: r => { setSelR(r); setSelC(0); setRng({ r1: r, c1: 0, r2: r, c2: COLS - 1 }); },
    change: v => setEditVal(v), blur: onEditBlur, key: e => onEditKey(e, true),
  };
  const box = { r1: Math.min(selR, rng.r2), r2: Math.max(selR, rng.r2), c1: Math.min(selC, rng.c2), c2: Math.max(selC, rng.c2) };
  const ctrlRows = useMemo(() => {
    const out = new Map<number, string>();
    ctrlSel.forEach(k => { const [r, c] = k.split(",").map(Number); out.set(r, (out.get(r) ?? "") + `,${c},`); });
    return out;
  }, [ctrlSel]);
  const view = useMemo<SheetView>(() => ({ cells, more, merges, mergeCover, colWidths, cols: COLS, fill: showSlots ? fillKeys : new Set(),
    table: tableCells, heads: headKeys, off: new Set(more.noFill), across, notes, openKey, openText: openNote?.text ?? "" }),
    [cells, more, merges, mergeCover, colWidths, COLS, showSlots, fillKeys, tableCells, headKeys, across, notes, openKey, openNote]);

  return (
    <div
      style={{ height, display: "flex", flexDirection: "column", background: "#fff", userSelect: "none", fontSize: 12, fontFamily: "Segoe UI,system-ui,sans-serif" }}
      onClick={() => { setFcp(false); setBcp(false); }}
    >
      {/* TOOLBAR */}
      <div style={{ flexShrink: 0, background: "#f8f9fb", borderBottom: "1px solid #e5e7eb", padding: "4px 8px", display: "flex", alignItems: "center", gap: 2, flexWrap: "wrap", minHeight: 38 }}>
        <button style={tb()} onClick={doUndo} title="Undo (Ctrl+Z)"><IconUndo /></button>
        <button style={tb()} onClick={doRedo} title="Redo (Ctrl+Y)"><IconRedo /></button>
        <div style={sep} />
        <select value={cs.fontFamily ?? "Arial"} onChange={e => applyStyle({ fontFamily: e.target.value })}
          style={{ height: 28, border: "1px solid #e5e7eb", borderRadius: 5, fontSize: 12, padding: "0 4px", background: "#fff", cursor: "pointer", fontFamily: cs.fontFamily ?? "Arial", minWidth: 100 }}>
          {FONTS.map(f => <option key={f} style={{ fontFamily: f }}>{f}</option>)}
        </select>
        <select value={cs.fontSize ?? 11} onChange={e => applyStyle({ fontSize: parseInt(e.target.value) })}
          style={{ height: 28, width: 54, border: "1px solid #e5e7eb", borderRadius: 5, fontSize: 12, padding: "0 4px", background: "#fff", cursor: "pointer" }}>
          {SIZES.map(s => <option key={s}>{s}</option>)}
        </select>
        <div style={sep} />
        <button style={tb(!!cs.bold)} onClick={() => applyStyle({ bold: !cs.bold })} title="Bold (Ctrl+B)"><IconBold /></button>
        <button style={tb(!!cs.italic)} onClick={() => applyStyle({ italic: !cs.italic })} title="Italic (Ctrl+I)"><IconItalic /></button>
        <button style={tb(!!cs.underline)} onClick={() => applyStyle({ underline: !cs.underline })} title="Underline (Ctrl+U)"><IconUnderline /></button>
        <button style={tb(!!cs.strike)} onClick={() => applyStyle({ strike: !cs.strike })} title="Strikethrough"><IconStrike /></button>
        <div style={sep} />
        <div style={{ position: "relative" }} onClick={e => e.stopPropagation()}>
          <button style={{ ...tb(), flexDirection: "column", gap: 1 }} onClick={() => { setFcp(v => !v); setBcp(false); }} title="Font color">
            <span style={{ fontSize: 13, fontWeight: 700, color: cs.fontColor ?? "#000", lineHeight: 1 }}>A</span>
            <div style={{ width: 16, height: 3, background: cs.fontColor ?? "#000", borderRadius: 1 }} />
          </button>
          {fcp && <ColorPicker onPick={c => applyStyle({ fontColor: c || undefined })} onClose={() => setFcp(false)} />}
        </div>
        <div style={{ position: "relative" }} onClick={e => e.stopPropagation()}>
          <button style={{ ...tb(), flexDirection: "column", gap: 1 }} onClick={() => { setBcp(v => !v); setFcp(false); }} title="Fill color">
            <div style={{ width: 16, height: 12, background: cs.bgColor ?? "#ffff00", border: "1px solid #ccc", borderRadius: 2 }} />
            <div style={{ width: 16, height: 3, background: cs.bgColor ?? "#ffff00", borderRadius: 1 }} />
          </button>
          {bcp && <ColorPicker onPick={c => applyStyle({ bgColor: c || undefined })} onClose={() => setBcp(false)} />}
        </div>
        <div style={sep} />
        <button style={tb(!cs.align || cs.align === "left")} onClick={() => applyStyle({ align: "left" })} title="Align left"><IconAlignL /></button>
        <button style={tb(cs.align === "center")} onClick={() => applyStyle({ align: "center" })} title="Center"><IconAlignC /></button>
        <button style={tb(cs.align === "right")} onClick={() => applyStyle({ align: "right" })} title="Align right"><IconAlignR /></button>
        <div style={sep} />
        <button style={tb(!!cs.borderAll)} onClick={() => applyStyle({ borderAll: !cs.borderAll, borderOuter: false })} title="All borders"><IconBorderAll /></button>
        <button style={tb(!!cs.borderOuter)} onClick={() => applyStyle({ borderOuter: !cs.borderOuter, borderAll: false })} title="Outer border"><IconBorderOut /></button>
        <div style={sep} />
        <button style={tb()} onClick={mergeCells} title="Merge cells"><span style={{ fontSize: 11, fontWeight: 500 }}>Merge</span></button>
        <button style={tb()} onClick={splitCells} title="Split merged"><span style={{ fontSize: 11, fontWeight: 500 }}>Split</span></button>
        <div style={sep} />
        <button style={tb(!!cs.wrap)} onClick={() => applyStyle({ wrap: !cs.wrap })} title="Wrap text"><IconWrap /></button>
        <div style={sep} />
        <button style={{ ...tb(), ...word }} onClick={toggleExample}
          title="The selected cells show an example of what goes there. Examples are grey and never copied to your Excel.">Example</button>
        <button style={{ ...tb(), ...word }} onClick={toggleFill}
          title="Leave the selected empty cells empty (or fill them again)">Leave empty</button>
        <div style={sep} />
        {curRegion ? (
          <button style={{ ...tb(true), ...word, background: "#dbeafe", border: "1px solid #2563eb", color: "#1d4ed8" }} onClick={clearTable}
            title={`This is a table. Each record is a new ${curRegion.orientation === "columns" ? "column" : "row"}. Click if it is not a table.`}>
            Not a table
          </button>
        ) : (
          <>
            <button style={{ ...tb(), ...word, color: selBox.r2 > selBox.r1 ? "#1d4ed8" : "#6b7280" }} onClick={() => markTable("rows")}
              title="Select the headings and some empty rows under them, then click. A new row is filled in for every record.">
              Make this a table
            </button>
            <button style={{ ...tb(), ...word, color: selBox.c2 > selBox.c1 ? "#1d4ed8" : "#6b7280" }} onClick={() => markTable("columns")}
              title="For a table whose headings run down the left side: a new column is filled in for every record.">
              ...headings down the side
            </button>
          </>
        )}
        <div style={sep} />
        <button style={{ ...tb(showPreview), ...word }} aria-pressed={showPreview} onClick={() => setShowPreview(v => !v)}
          title="How your Excel file will look">Preview</button>
        <button style={{ ...tb(!showSlots), ...word }} aria-pressed={!showSlots} onClick={() => setShowSlots(v => !v)}
          title="Show or hide the colours">{showSlots ? "Hide colours" : "Show colours"}</button>
        <div style={sep} />
        <button style={{ ...tb(), color: "#6b7280", fontSize: 11 }}
          onClick={() => applyStyle({ bold: false, italic: false, underline: false, strike: false, fontColor: undefined, bgColor: undefined, align: undefined, borderAll: false, borderOuter: false, wrap: false, fontSize: 11, fontFamily: undefined })}
          title="Clear formatting">Clear
        </button>
      </div>

      {/* FORMULA BAR */}
      <div style={{ flexShrink: 0, display: "flex", alignItems: "center", borderBottom: "1px solid #e5e7eb", background: "#fff", height: 28 }}>
        <div style={{ width: 72, textAlign: "center", borderRight: "1px solid #e5e7eb", fontSize: 12, fontWeight: 600, color: "#374151", height: "100%", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
          {cl(selC)}{selR + 1}
        </div>
        <div style={{ width: 32, borderRight: "1px solid #e5e7eb", height: "100%", display: "flex", alignItems: "center", justifyContent: "center", color: "#9ca3af", flexShrink: 0 }}>
          <IconFx />
        </div>
        <input
          value={formulaVal}
          onChange={e => {
            if (editR === selR && editC === selC) {
              setEditVal(e.target.value);
            } else {
              setEditR(selR);
              setEditC(selC);
              setEditVal(e.target.value);
            }
          }}
          onFocus={() => {
            if (editR !== selR || editC !== selC) {
              setEditR(selR);
              setEditC(selC);
              setEditVal(cells[ck(selR, selC)]?.value ?? "");
            }
          }}
          onBlur={() => {
            if (editR !== null && editC !== null) onEditBlur();
          }}
          aria-label="Formula bar: the selected cell's text"
          onKeyDown={e => onEditKey(e, false)}
          style={{ flex: 1, height: "100%", border: "none", outline: "none", padding: "0 10px", fontSize: 12, color: "#374151", background: "transparent", fontFamily: "inherit" }}
          placeholder="Click a cell to edit..."
        />
        {(() => {
          const k = ck(selR, selC);
          const what = more.examples[k] ? "Example: shown here only, never copied"
            : more.formulas[k] ? "Formula: calculated in your Excel"
            : headKeys.has(k) ? "Table heading: a new row is filled in for every record"
            : isSlot(selR, selC) ? (across.has(k) ? "Filled in: one column for every record" : tableCells.has(k) ? "Filled in: one row for every record" : "Filled in from each document")
            : view.off.has(k) ? "Left empty" : cells[k]?.value ? "Fixed text: copied as it is" : "";
          return what && <div role="status" style={{ flexShrink: 0, padding: "0 12px", borderLeft: "1px solid #e5e7eb", fontSize: 11, fontWeight: 600, color: "#374151" }}>{what}</div>;
        })()}
      </div>

      {/* ONE CARD: what the engine sees, to confirm or correct */}
      {ask && (
        <div role="region" aria-label="Question about this template"
          style={{ flexShrink: 0, display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap", padding: "8px 14px", background: "#eff6ff", borderBottom: "1px solid #bfdbfe", fontSize: 12.5, color: "#1e3a8a" }}>
          <span style={{ flex: "1 1 320px" }}>{cardText(ask)}</span>
          {ask.kind === "table" ? (<>
            <button style={cardBtn(true)} onClick={() => answer("yes")}>Looks right</button>
            <button style={cardBtn()} onClick={() => answer("no")}>Not a table</button>
          </>) : (<>
            <button style={cardBtn(true)} onClick={() => answer("yes")}>Use as an example</button>
            <button style={cardBtn()} onClick={() => answer("no")}>Keep as fixed text</button>
          </>)}
        </div>
      )}
      {showPreview && (
        <div role="region" aria-label="How your Excel will look" style={{ flexShrink: 0, maxHeight: "38%", overflow: "auto", padding: "8px 14px", background: "#fafafa", borderBottom: "1px solid #e5e7eb" }}>
          <div style={{ fontSize: 11.5, color: "#4b5563", marginBottom: 6 }}>How your Excel will look. “…” is filled in from each document; a table gets as many rows as the document has.</div>
          <table style={{ borderCollapse: "collapse", background: "#fff" }}><tbody>
            {previewRows.map((row, i) => <tr key={i}>{row.map((c, j) => (
              <td key={j} style={{ border: "1px solid #e5e7eb", padding: "2px 8px", fontSize: 11.5, minWidth: 40, whiteSpace: "nowrap",
                fontWeight: c.kind === "label" ? 600 : 400, color: c.kind === "label" ? "#111827" : "#166534",
                fontStyle: c.kind === "example" || c.kind === "formula" ? "italic" : "normal" }}>{c.text}</td>))}</tr>)}
          </tbody></table>
        </div>
      )}

      {/* GRID */}
      <div ref={gridRef} style={{ flex: 1, overflow: "auto" }} onMouseUp={() => { mouseDown.current = false; }}
        tabIndex={0} role="grid" aria-label="Template grid: arrow keys move, Enter or typing edits, Tab moves right"
        className="da-grid-focus"
        onMouseDown={e => { if (!(e.target as HTMLElement).closest("input")) gridRef.current?.focus({ preventScroll: true }); }}>
        <table style={{ borderCollapse: "collapse", tableLayout: "fixed", minWidth: "max-content" }}>
          <thead>
            <tr>
              <th style={{ width: RHW, minWidth: RHW, height: CHH, background: "#f1f3f9", border: "1px solid #d1d5db", position: "sticky", top: 0, left: 0, zIndex: 20 }} />
              {Array.from({ length: COLS }, (_, c) => (
                <th key={c}
                  style={{ width: colWidths[c], minWidth: colWidths[c], height: CHH, background: "#f1f3f9", border: "1px solid #d1d5db", fontSize: 11, fontWeight: 600, color: "#6b7280", textAlign: "center", position: "sticky", top: 0, zIndex: 10, userSelect: "none", cursor: "pointer" }}
                  onClick={() => { setSelR(0); setSelC(c); setRng({ r1: 0, c1: c, r2: ROWS - 1, c2: c }); }}>
                  <div style={{ position: "relative", display: "flex", alignItems: "center", justifyContent: "center", height: "100%" }}>
                    {cl(c)}
                    <div onMouseDown={e => startColResize(e, c)} style={{ position: "absolute", right: 0, top: 0, width: 5, height: "100%", cursor: "col-resize", zIndex: 5 }} />
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Array.from({ length: ROWS }, (_, r) => {
              const inBox = r >= box.r1 && r <= box.r2;
              return <GridRow key={r} r={r} v={view} act={act} newRow={newRowRows.has(r)}
                sel={selR === r ? selC : -1} from={inBox ? box.c1 : -1} to={inBox ? box.c2 : -1} extra={ctrlRows.get(r) ?? ""}
                editC={editR === r ? editC : null} editVal={editR === r ? editVal : ""} inputRef={editR === r ? inputRef : null} />;
            })}
          </tbody>
        </table>
      </div>

      {/* LEGEND: each colour means one thing, and has its words */}
      <div aria-label="What the colours mean" style={{ flexShrink: 0, minHeight: 28, background: "#f8f9fb", borderTop: "1px solid #e5e7eb", display: "flex", flexWrap: "wrap", alignItems: "center", padding: "3px 12px", fontSize: 11.5, color: "#374151", gap: 16 }}>
        <span style={{ fontWeight: 600 }}>{cl(selC)}{selR + 1}</span>
        {explained.map(x => (
          <span key={x.kind} style={x.kind === "example" ? { fontStyle: "italic", color: "#6b7280" } : x.kind === "formula" ? { fontStyle: "italic", color: "#6d28d9" } : undefined}>
            {x.kind !== "example" && x.kind !== "formula" && <i style={{ ...swatch,
              background: x.kind === "fill" ? "#dcfce7" : x.kind === "words" ? "#fff" : "#bfdbfe",
              borderColor: x.kind === "fill" ? "#86efac" : x.kind === "words" ? "#9ca3af" : "#60a5fa" }} />}{x.text}
          </span>
        ))}
        <span style={{ marginLeft: "auto", fontSize: 11, color: "#6b7280" }}>Shift+click selects a block</span>
      </div>
    </div>
  );
}

const swatch: React.CSSProperties = { display: "inline-block", width: 12, height: 12, borderRadius: 2, border: "1px solid", marginRight: 5, verticalAlign: -2 };
const cardBtn = (main = false): React.CSSProperties => ({ padding: "4px 12px", borderRadius: 6, fontSize: 12, fontWeight: 600, cursor: "pointer", fontFamily: "inherit",
  border: `1px solid ${main ? "#1d4ed8" : "#93c5fd"}`, background: main ? "#1d4ed8" : "#fff", color: main ? "#fff" : "#1e3a8a" });

interface RowActions {
  click: (e: React.MouseEvent, r: number, c: number) => void;
  down: (e: React.MouseEvent, r: number, c: number) => void;
  enter: (r: number, c: number) => void;
  edit: (r: number, c: number) => void;
  row: (r: number) => void;
  change: (v: string) => void; blur: () => void; key: (e: React.KeyboardEvent) => void;
}
interface SheetView {
  cells: Record<string, Cell>; more: SheetMore; merges: Record<string, { rows: number; cols: number }>;
  mergeCover: Set<string>; colWidths: number[]; cols: number;
  fill: Set<string>; table: Set<string>; heads: Set<string>; off: Set<string>;
  across: Set<string>; notes: Record<string, string>; openKey: string; openText: string;
}

/** One row of the grid. Redrawn only when what it shows changes. */
const GridRow = memo(function GridRow({ r, v, act, newRow, sel, from, to, extra, editC, editVal, inputRef }: {
  r: number; v: SheetView; act: React.RefObject<RowActions>; newRow: boolean;
  sel: number; from: number; to: number; extra: string; editC: number | null; editVal: string;
  inputRef: React.RefObject<HTMLInputElement | null> | null;
}) {
  return (
    <tr style={{ height: DRH }}>
      <td title={newRow ? "A new row is filled in here for every record" : undefined}
        style={{ width: RHW, minWidth: RHW, height: DRH, maxHeight: DRH, overflow: "hidden", background: newRow ? "#dbeafe" : "#f1f3f9", border: "1px solid #d1d5db", fontSize: 10, color: newRow ? "#1d4ed8" : "#6b7280", textAlign: "center", position: "sticky", left: 0, zIndex: 5, userSelect: "none", cursor: "pointer" }}
        onClick={() => act.current.row(r)}>
        {r + 1}{newRow && <span style={{ display: "block", fontSize: 8, lineHeight: 1 }}>new row ↓</span>}
      </td>
      {Array.from({ length: v.cols }, (_, c) => {
        const k = ck(r, c);
        if (v.mergeCover.has(k)) return null;
        const cell = v.cells[k], span = v.merges[k];
        const cs2 = span?.cols ?? 1, rs2 = span?.rows ?? 1;
        const s = cell?.style ?? {};
        const isEdit = editC === c, isSel = sel === c;
        const picked = extra.includes(`,${c},`), ir = c >= from && c <= to;
        const example = v.more.examples[k], formula = v.more.formulas[k];
        const fills = v.fill.has(k), inTable = v.table.has(k), head = v.heads.has(k);
        const tw = Array.from({ length: cs2 }, (_, i) => v.colWidths[c + i] ?? DCW).reduce((a, b) => a + b, 0);
        const bg = picked ? "rgba(79,70,229,0.16)" : ir && !isSel ? "rgba(79,70,229,0.10)"
          : s.bgColor ?? (head ? "#bfdbfe" : fills ? (inTable ? "#eff6ff" : "#dcfce7") : "#fff");
        const bd = isSel ? "2px solid #4f46e5" : picked ? "2px solid #7c3aed" : s.borderAll ? "1px solid #374151"
          : head ? "1px solid #60a5fa" : fills ? (inTable ? "1px solid #bfdbfe" : "1px solid #86efac") : ir ? "1px solid #a5b4fc" : "1px solid #e5e7eb";
        const ff = s.fontFamily ?? "Segoe UI,system-ui,sans-serif", fs = s.fontSize ?? 11, fw = s.bold ? "600" : "normal";
        const dark = s.fontColor ?? (head && !s.bgColor ? "#1e3a8a" : "#111827");
        const deco = [s.underline && "underline", s.strike && "line-through"].filter(Boolean).join(" ") || "none";
        const tip = example ? "Example: never copied to your Excel" : formula ? `Formula: ${formula}` : head ? "Table heading"
          : fills ? (v.across.has(k) ? "Filled in: one column for every record" : inTable ? "Filled in: one row for every record" : "Filled in from each document") : undefined;
        const note = v.notes[k], said = v.openKey === k ? v.openText : "";
        return (
          <td key={c} colSpan={cs2} rowSpan={rs2} title={note ?? tip} data-cell={k} data-kind={example ? "example" : formula ? "formula" : head ? "heading" : fills ? "fill" : undefined}
            style={{ width: tw, minWidth: tw, height: DRH, maxHeight: DRH, overflow: said ? "visible" : "hidden", zIndex: said ? 4 : undefined, background: bg, border: bd, padding: 0, cursor: "cell", position: "relative", verticalAlign: "middle" }}
            onClick={e => act.current.click(e, r, c)} onDoubleClick={() => act.current.edit(r, c)}
            onMouseDown={e => act.current.down(e, r, c)} onMouseEnter={() => act.current.enter(r, c)}>
            {note && <span aria-hidden="true" style={{ position: "absolute", top: 0, right: 0, borderTop: "8px solid #d97706", borderLeft: "8px solid transparent" }} />}
            {said && <div role="note" aria-label="About this cell" style={{ position: "absolute", top: "100%", left: 0, marginTop: 4, width: 290, padding: "7px 10px", borderRadius: 7, background: "#fffbeb",
              border: "1px solid #d97706", boxShadow: "0 4px 14px rgba(0,0,0,0.15)", fontSize: 12, lineHeight: 1.4, color: "#78350f", whiteSpace: "normal", textAlign: "left", fontWeight: 400 }}>{said}</div>}
            {isEdit ? (
              <input ref={inputRef} data-grid="true" value={editVal} aria-label="Cell value"
                onChange={e => act.current.change(e.target.value)} onBlur={() => act.current.blur()} onKeyDown={e => act.current.key(e)}
                style={{ width: "100%", height: `${DRH}px`, maxHeight: `${DRH}px`, border: "none", outline: "none", padding: "0 6px", fontFamily: ff, fontSize: `${fs}px`, fontWeight: fw, fontStyle: s.italic ? "italic" : "normal", background: "transparent", color: dark, textAlign: s.align ?? "left", overflow: "hidden" }} />
            ) : (
              <div style={{ padding: "0 6px", fontFamily: ff, fontSize: `${fs}px`, fontWeight: fw, fontStyle: s.italic || example || formula ? "italic" : "normal", textDecoration: deco, color: example ? "#6b7280" : formula ? "#6d28d9" : dark, textAlign: s.align ?? "left", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", height: `${DRH}px`, maxHeight: `${DRH}px`, display: "flex", alignItems: "center", justifyContent: s.align === "center" ? "center" : s.align === "right" ? "flex-end" : "flex-start", cursor: "cell" }}>
                {shown(cell?.value, s.numberFormat) || formula || shown(example, s.numberFormat) || ""}
              </div>
            )}
          </td>
        );
      })}
    </tr>
  );
});
