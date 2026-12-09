/**
 * RUN T19 phase 3: the page picker on the upload screen, and the one-sheet /
 * own-sheet switch where the user downloads.
 *
 * Every PDF added to the upload list shows its pages as small pictures with
 * a tick on each, all ticked by default - the SAME picker with a template and
 * without one, feeding the SAME server field (`selected_pages`, one entry per
 * file). A page not ticked is not read at all. An image (one page) shows no
 * picker. At least one page must stay ticked or the file cannot start.
 *
 * Nothing here touches the DOM: these are the rules, so they can be tested
 * with node --test. The component (components/extract/PagePicker.tsx) draws
 * them.
 */

export interface PageChoice {
  /** pages in the file (1 = no picker) */
  pageCount: number;
  /** 1-based pages ticked, ascending */
  selected: number[];
  /** a small picture per page (data URL), null in a slot that could not be
   *  drawn, or null for the whole file when there are none to show */
  thumbs: (string | null)[] | null;
  /** the server has not answered yet */
  loading?: boolean;
}

export function allPages(pageCount: number): number[] {
  return Array.from({ length: Math.max(0, pageCount) }, (_, i) => i + 1);
}

/** The picker's first state for a file: every page ticked. */
export function fullChoice(pageCount: number, thumbs: (string | null)[] | null = null): PageChoice {
  return { pageCount, selected: allPages(pageCount), thumbs };
}

export function togglePage(selected: number[], page: number): number[] {
  return selected.includes(page)
    ? selected.filter(p => p !== page)
    : [...selected, page].sort((a, b) => a - b);
}

/**
 * `1-3,5` -> [1, 2, 3, 5]. Spaces are ignored; `3-1` reads as 1-3; a page
 * past the end, a letter or an empty text gives null (the box says so and
 * the ticks stay as they were).
 */
export function parseRange(text: string, pageCount: number): number[] | null {
  const cleaned = text.replace(/\s+/g, "");
  if (!cleaned) return null;
  const out = new Set<number>();
  for (const part of cleaned.split(/[,;]/)) {
    if (!part) continue;
    const m = /^(\d+)(?:-(\d+))?$/.exec(part);
    if (!m) return null;
    const a = Number(m[1]);
    const b = m[2] === undefined ? a : Number(m[2]);
    const lo = Math.min(a, b), hi = Math.max(a, b);
    if (lo < 1 || hi > pageCount) return null;
    for (let p = lo; p <= hi; p++) out.add(p);
  }
  return out.size ? [...out].sort((a, b) => a - b) : null;
}

/** [1, 2, 3, 5, 7, 8] -> "1-3, 5, 7-8" (what the range box shows). */
export function rangeText(selected: number[]): string {
  const s = [...new Set(selected)].sort((a, b) => a - b);
  const parts: string[] = [];
  for (let i = 0; i < s.length;) {
    let j = i;
    while (j + 1 < s.length && s[j + 1] === s[j] + 1) j++;
    parts.push(j > i ? `${s[i]}-${s[j]}` : String(s[i]));
    i = j + 1;
  }
  return parts.join(", ");
}

/** "3 of 6 pages selected" / "All 6 pages selected" / "No page selected". */
export function selectionText(choice: Pick<PageChoice, "pageCount" | "selected">): string {
  const n = choice.selected.length;
  if (n === 0) return "No page selected";
  if (n === choice.pageCount) return `All ${choice.pageCount} pages selected`;
  return `${n} of ${choice.pageCount} pages selected`;
}

/** The one plain sentence shown beside a file that cannot start. */
export const NO_PAGE_TICKED = "Tick at least one page, or remove this file: a file with no page ticked cannot be extracted.";

export interface PickerEntry { name: string; pages?: PageChoice | null }

/** The files that cannot start (no page ticked), by name. */
export function filesWithNoPage(entries: PickerEntry[]): string[] {
  return entries.filter(e => e.pages && e.pages.pageCount > 1 && e.pages.selected.length === 0).map(e => e.name);
}

/** A file whose picker has not answered yet: the start waits for it. */
export function stillCounting(entries: PickerEntry[]): boolean {
  return entries.some(e => e.pages?.loading);
}

export type SelectedPagesPayload = ({ name: string; pages: number[] } | null)[];

/**
 * The upload's `selected_pages`: one entry per file in upload order, named so
 * the server can match it to its file - or undefined when every page of
 * every file is ticked (an upload without a choice; RULE A: the output cannot
 * differ from one). A file with one page, an image or an unanswered picker is
 * null (every page).
 */
export function selectedPagesPayload(entries: PickerEntry[]): SelectedPagesPayload | undefined {
  const out: SelectedPagesPayload = entries.map(e => {
    const c = e.pages;
    if (!c || c.loading || c.pageCount < 2 || c.selected.length === 0) return null;
    if (c.selected.length >= c.pageCount) return null;
    return { name: e.name, pages: [...c.selected].sort((a, b) => a - b) };
  });
  return out.some(Boolean) ? out : undefined;
}

// ── the download switch ────────────────────────────────────────────────────

export type Sheets = "combined" | "per_document";

/** Remembered for the browser (localStorage), never stored on the job. */
export const SHEETS_KEY = "da_sheets_per_document";

export interface KeyStore { getItem(k: string): string | null; setItem(k: string, v: string): void }

export function loadSheets(store: KeyStore | undefined | null): Sheets {
  try {
    return store?.getItem(SHEETS_KEY) === "1" ? "per_document" : "combined";
  } catch {
    return "combined";
  }
}

export function saveSheets(store: KeyStore | undefined | null, sheets: Sheets): void {
  try {
    store?.setItem(SHEETS_KEY, sheets === "per_document" ? "1" : "0");
  } catch {
    /* a browser that refuses storage still downloads */
  }
}

export const SHEETS_LABEL = "Put each document on its own sheet";
export const SHEETS_HELP = "Off: all documents on one sheet, each with its own columns. On: one sheet for each document.";
export const REGISTER_NOTE = "This template is a register: its documents are the rows of its one table, so the switch does not split them.";

/** Whether the switch is shown: only a job of two or more documents. */
export function showSheetsSwitch(job: { total_docs?: number }, documentCount: number): boolean {
  return Math.max(job.total_docs ?? 0, documentCount) > 1;
}
