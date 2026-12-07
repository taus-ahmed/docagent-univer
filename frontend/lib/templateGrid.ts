// RUN T16: the template editor's own decisions, without a browser
// (lib/templateGrid.test.ts). What IS a table is the server's answer
// (POST /api/templates/shape); these say what to ask the person, and how the
// download will look.

export type Box = { r1: number; c1: number; r2: number; c2: number };
export type Region = Box & { type: "table"; orientation: "rows" | "columns"; name?: string; skipBlank?: boolean };
export type Band = { name: string; header_row: number; start_row: number; end_row: number; columns: string[];
  orientation?: "rows" | "columns"; declared?: boolean; c1?: number; c2?: number };
export type Suggestion = Region & { sure: boolean; columns: string[]; question?: string };
export type ShapeLike = { bands?: Band[]; suggestions?: Suggestion[]; field_cells?: string[]; band_cells?: string[] } | null;

export type Card =
  | { kind: "table"; key: string; region: Region; columns: string[]; sure: boolean }
  | { kind: "example"; key: string; row: number; cells: string[] };

export const overlaps = (a: Box, b: Box) => a.r1 <= b.r2 && b.r1 <= a.r2 && a.c1 <= b.c2 && b.c1 <= a.c2;
export const boxKey = (b: Box) => `${b.r1},${b.c1},${b.c2}`;

const FIGURE = /^[^A-Za-z0-9]*\d[\d.,/:\- ]*[^A-Za-z0-9]*$/;
const TOTAL = /\b(sub-?\s?total|totals?|balance|due)\b/i;

/** The first row under a table's headings: what is typed there is an example. */
export function exampleCells(shape: ShapeLike): Set<string> {
  const out = new Set<string>();
  for (const b of shape?.bands ?? [])
    if (b.orientation !== "columns" && b.c1 !== undefined && b.c2 !== undefined)
      for (let c = b.c1; c <= b.c2; c++) out.add(`${b.start_row},${c}`);
  return out;
}

/** Where a typed text belongs: a formula, an example, or the template's words. */
export function kindOfText(text: string, key: string, examples: Set<string>): "formula" | "example" | "label" {
  const t = text.trim();
  if (t.startsWith("=") && t.length > 1) return "formula";
  if (t && examples.has(key) && !TOTAL.test(t) && !t.endsWith(":")) return "example";
  return "label";
}

/** A row of sample values typed straight under a row of headings. */
export function exampleCandidate(cells: Record<string, { value?: string } | undefined>, answered: Set<string>): Card | null {
  const rows = new Map<number, Map<number, string>>();
  for (const [k, c] of Object.entries(cells)) {
    const v = (c?.value ?? "").trim();
    if (!v) continue;
    const [r, col] = k.split(",").map(Number);
    if (!rows.has(r)) rows.set(r, new Map());
    rows.get(r)!.set(col, v);
  }
  for (const r of [...rows.keys()].sort((a, b) => a - b)) {
    const head = rows.get(r)!, body = rows.get(r + 1);
    if (!body || head.size < 3 || [...head.values()].some(v => /\d/.test(v) || v.endsWith(":"))) continue;
    const under = [...body.keys()].filter(c => head.has(c));
    const key = `example:${r + 1}`;
    if (under.length < Math.max(2, head.size - 1) || under.length !== body.size || answered.has(key)) continue;
    if (TOTAL.test([...body.values()][0]) || rows.has(r + 2) && [...rows.get(r + 2)!.values()].length > 1) continue;
    if (![...body.values()].some(v => FIGURE.test(v))) continue;
    return { kind: "example", key, row: r + 1, cells: under.map(c => `${r + 1},${c}`) };
  }
  return null;
}

/** The one question to ask now, or null. `answered` holds the keys of the
 *  cards already answered (and, in an existing template, of every table it
 *  had when it was opened: nobody is asked about work they finished). */
export function nextCard(shape: ShapeLike, regions: Box[], notTables: Box[],
                         cells: Record<string, { value?: string } | undefined>, answered: Set<string>): Card | null {
  const ex = exampleCandidate(cells, answered);
  if (ex) return ex;
  const free = (b: Box) => !regions.some(g => overlaps(g, b)) && !notTables.some(g => overlaps(g, b)) && !answered.has(boxKey(b));
  for (const s of shape?.suggestions ?? []) if (free(s)) return card(s, s.columns, s.sure);
  for (const b of shape?.bands ?? []) {
    if (b.declared || b.orientation === "columns" || b.c1 === undefined || b.c2 === undefined) continue;
    const box = { r1: b.header_row, c1: b.c1, r2: b.end_row, c2: b.c2 };
    if (free(box)) return card({ type: "table", orientation: "rows", ...box }, b.columns, true);
  }
  return null;
}

function card(r: Region, columns: string[], sure: boolean): Card {
  const { type, r1, c1, r2, c2, orientation, name, skipBlank } = r;
  return { kind: "table", key: boxKey(r), columns, sure,
           region: { type, r1, c1, r2, c2, orientation, ...(name ? { name } : {}), ...(skipBlank ? { skipBlank } : {}) } };
}

/** "Date, Description and Amount" */
export function listed(xs: string[], most = 6): string {
  const a = xs.length > most ? [...xs.slice(0, most), `${xs.length - most} more`] : xs;
  return a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1];
}

export function cardText(c: Card): string {
  if (c.kind === "example")
    return `Row ${c.row + 1} looks like an example of what goes in the table. An example shows the format and is never copied to your Excel.`;
  return (c.sure ? "This looks like a table" : "Is this a table") + ` with columns ${listed(c.columns)}${c.sure ? "." : "?"}`
    + " A new row is filled in for every record.";
}

/** What the download will look like: rows of cells; `kind` says what each is. */
export type PreviewCell = { text: string; kind: "label" | "fill" | "example" | "formula" | "" };
export function preview(cells: Record<string, { value?: string } | undefined>, shape: ShapeLike,
                        examples: Record<string, string> = {}, formulas: Record<string, string> = {}): PreviewCell[][] {
  const fields = new Set(shape?.field_cells ?? []), body = new Set(shape?.band_cells ?? []);
  let R = -1, C = -1;
  const see = (k: string) => { const [r, c] = k.split(",").map(Number); R = Math.max(R, r); C = Math.max(C, c); };
  Object.entries(cells).forEach(([k, c]) => { if ((c?.value ?? "").trim()) see(k); });
  [...fields, ...Object.keys(formulas)].forEach(see);
  // two sample rows of each table, as the real one grows to its records
  const skip = new Set<number>(), sample = new Map<number, Band>();
  for (const b of shape?.bands ?? []) {
    if (b.orientation === "columns") continue;
    R = Math.max(R, b.start_row + 1); C = Math.max(C, b.c2 ?? 0);
    for (let r = b.start_row; r <= b.end_row; r++) (r < b.start_row + 2 ? sample.set(r, b) : skip.add(r));
  }
  const out: PreviewCell[][] = [];
  for (let r = 0; r <= Math.min(R, 199); r++) {
    const row: PreviewCell[] = [];
    let words = false;
    for (let c = 0; c <= Math.min(C, 29); c++) {
      const k = `${r},${c}`, v = (cells[k]?.value ?? "").trim(), b = sample.get(r);
      if (v) { row.push({ text: v, kind: "label" }); words = true; }
      else if (formulas[k]) { row.push({ text: "calculated", kind: "formula" }); words = true; }
      else if (b && body.has(k)) {
        const ex = examples[`${b.start_row},${c}`];
        row.push({ text: ex ?? "…", kind: ex ? "example" : "fill" });
      } else if (fields.has(k)) { row.push({ text: examples[k] ?? "…", kind: examples[k] ? "example" : "fill" }); words = true; }
      else row.push({ text: "", kind: "" });
    }
    if (!skip.has(r) || words) out.push(row);
  }
  return out;
}

/** Tab-separated text copied from Excel -> rows of cells. */
export function fromClipboard(text: string): string[][] {
  const t = text.replace(/\r\n?/g, "\n").replace(/\n$/, "");
  return t ? t.split("\n").map(l => l.split("\t")) : [];
}

/** A template may hold several sheets; every reader here works on one. */
export function sheetsOf(grid: any): { name: string; data: any }[] {
  if (Array.isArray(grid?.sheets))
    return grid.sheets.filter((s: any) => s && s.cells).map((s: any, i: number) => {
      const { name, ...data } = s;
      return { name: String(name || `Sheet${i + 1}`), data };
    });
  return [{ name: "Sheet1", data: grid ?? null }];
}

// ── The preview of an uploaded file, and "this is wrong" ─────────────────────
export type Finding = { kind: "table" | "field" | "formula" | "example" | "more" | "none"; text: string;
  sheet: number; sheetName: string; r1?: number; r2?: number; c1?: number; c2?: number; row?: number; col?: number };
export type GapQuestion = { sheet: number; row: number; text: string; one: Region[]; two: Region[]; columns: string[][] };
export type TemplateImport = { grid: any; name: string; findings: Finding[]; questions: GapQuestion[]; warnings: string[] };

/** `change` applied to sheet `i` of a grid (a copy). */
function onSheet(grid: any, i: number, change: (g: any) => any): any {
  return Array.isArray(grid?.sheets)
    ? { ...grid, sheets: grid.sheets.map((s: any, k: number) => (k === i ? change(s) : s)) }
    : change(grid);
}

/** The grid after the person says a finding is wrong. */
export function notSo(grid: any, f: Finding): any {
  return onSheet(grid, f.sheet, g => {
    if (f.kind === "table") {
      const box = { r1: f.r1 ?? 0, c1: f.c1 ?? 0, r2: f.r2 ?? 0, c2: f.c2 ?? 0 };
      return { ...g, regions: (g.regions ?? []).filter((x: Box) => !overlaps(x, box)), notTables: [...(g.notTables ?? []), box] };
    }
    if (f.kind === "field") return { ...g, noFill: [...(g.noFill ?? []), `${f.row},${f.col}`] };
    if (f.kind === "example") {
      const cells = { ...g.cells };
      for (const [k, v] of Object.entries(g.examples ?? {})) cells[k] = { ...(cells[k] ?? { style: {} }), value: v };
      const { examples, ...rest } = g;
      return { ...rest, cells };
    }
    return g;
  });
}

/** One table with a gap, or two side by side. */
export function answerGap(grid: any, q: GapQuestion, how: "one" | "two"): any {
  const gone = new Set([...q.one, ...q.two].map(boxKey));
  return onSheet(grid, q.sheet, g => ({ ...g, regions: [...(g.regions ?? []).filter((x: Box) => !gone.has(boxKey(x))), ...q[how]] }));
}

// ── The template a person is about to finish in the editor ───────────────────
export type Draft = { name: string; document_type?: string; grid: any };
const DRAFT = "da_template_draft";
export function saveDraft(d: Draft) { sessionStorage.setItem(DRAFT, JSON.stringify(d)); }
export function readDraft(): Draft | null {
  try { const d = JSON.parse(sessionStorage.getItem(DRAFT) ?? "null"); return d?.grid ? d : null; } catch { return null; }
}
export function clearDraft() { sessionStorage.removeItem(DRAFT); }

/** "used 3 times, last on 5 Dec 2026" */
export function usedText(n?: number, last?: string | null): string {
  if (!n) return "not used yet";
  const d = last ? new Date(last) : null;
  const on = d && !isNaN(+d) ? `, last on ${d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })}` : "";
  return `used ${n === 1 ? "once" : `${n} times`}${on}`;
}
