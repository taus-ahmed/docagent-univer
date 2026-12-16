/**
 * The review dialog's page viewer (components/extract/ReviewPageViewer.tsx;
 * not the upload picker's viewer, lib/pageViewer.ts). Its rules, kept out of the component so node can test them
 * (no DOM test library here): when a document can be viewed, which pages to
 * load, where Next / Previous / a key / a typed number go, and how far to
 * scroll so a page opens at its top.
 */

import type { ReviewDoc } from "./review";

/** A document with at least one page can be viewed. An unknown count is one
 *  page: a document always has a first page, and the viewer asks the server
 *  for the real count when it opens. */
export function canView(pageCount: number | null | undefined): boolean {
  if (pageCount == null) return true;
  return Number.isFinite(pageCount) && pageCount >= 1;
}

/** The pages a stored result names (field provenance, table rows' `_page`),
 *  or [1]: every document has a first page. */
export function resultPages(extracted: Record<string, any> | null | undefined): number[] {
  const s = new Set<number>();
  const add = (p: unknown) => { if (Number.isInteger(p) && (p as number) >= 1) s.add(p as number); };
  for (const v of Object.values(extracted?.field_provenance ?? {})) add((v as any)?.page);
  for (const [k, rows] of Object.entries(extracted ?? {})) {
    if ((k === "table_rows" || k.endsWith("_rows")) && Array.isArray(rows)) for (const r of rows) add(r?._page);
  }
  if (!s.size) s.add(1);
  return [...s].sort((a, b) => a - b);
}

/**
 * The document to open in the viewer when the job's review status has not
 * loaded (still loading, or failed): its pages only, no values. The dialog
 * opens it VIEW-ONLY, so nothing can be marked reviewed on a copy that does
 * not know which values need review.
 */
export function viewOnlyDoc(r: {
  id: number; filename: string; document_type: string | null;
  needs_review: boolean; reviewed: boolean; extracted_data: Record<string, any> | null;
}): ReviewDoc {
  return {
    doc_id: r.id, filename: r.filename, original_filename: r.filename,
    document_index: null, document_count: null, document_type: r.document_type,
    pages: resultPages(r.extracted_data), needs_review: r.needs_review,
    document_reviewed: r.reviewed, failed: false, error: "", values: [],
    summary: { values: 0, needs_review: 0, low: 0, unverified: 0, empty_flagged: 0 },
  };
}

/** The pages to keep loaded: the current one and `radius` on each side, so a
 *  200-page document holds three images, not two hundred. */
export function pagesToLoad(pages: number[], current: number, radius = 1): number[] {
  const i = Math.max(0, pages.indexOf(current));
  return pages.slice(Math.max(0, i - radius), i + radius + 1);
}

/** The page a step lands on, or null at either end. */
export function stepPage(pages: number[], current: number, dir: 1 | -1): number | null {
  const i = pages.indexOf(current);
  const j = (i < 0 ? 0 : i) + dir;
  return j >= 0 && j < pages.length ? pages[j] : null;
}

/** PageUp / PageDown / Home / End → the page to go to, or null for any other key. */
export function pageForKey(key: string, pages: number[], current: number): number | null {
  if (!pages.length) return null;
  switch (key) {
    case "PageDown": return stepPage(pages, current, 1);
    case "PageUp": return stepPage(pages, current, -1);
    case "Home": return pages[0];
    case "End": return pages[pages.length - 1];
    default: return null;
  }
}

/** A typed page number → that page, the nearest page if it is past either
 *  end, or null when the text is not a number. */
export function parsePageInput(text: string, pages: number[]): number | null {
  const n = Number(text.trim());
  if (!text.trim() || !Number.isInteger(n) || !pages.length) return null;
  if (pages.includes(n)) return n;
  if (n < pages[0]) return pages[0];
  if (n > pages[pages.length - 1]) return pages[pages.length - 1];
  return pages.reduce((best, p) => (Math.abs(p - n) < Math.abs(best - n) ? p : best), pages[0]);
}

/** "Page 3 of 12" (12 = the last page; the list may skip pages). */
export function pageLabel(pages: number[], current: number): string {
  return `Page ${current} of ${pages.length ? pages[pages.length - 1] : current}`;
}

/** Just what a scroll container and a page element must offer. */
export interface Scrollable { scrollTop: number }
export interface Positioned { offsetTop: number }

/**
 * Scroll so the page's TOP is at the top of the page area — what Next and
 * Previous do, like any document viewer. The page element's offsetTop is
 * measured from the scroll container (it is the offsetParent), so the first
 * page is scrollTop 0.
 */
export function scrollToPageTop(container: Scrollable, pageEl: Positioned, gap = 0): void {
  container.scrollTop = Math.max(0, pageEl.offsetTop - gap);
}

/** The page most on screen: the one with the most visible height (ties go to
 *  the earlier page). `visible` maps page → visible pixels. */
export function mostVisible(visible: Map<number, number>): number | null {
  let best: number | null = null;
  let bestH = 0;
  for (const [p, h] of [...visible].sort((a, b) => a[0] - b[0])) {
    if (h > bestH) { best = p; bestH = h; }
  }
  return best;
}

export const ZOOM_STEPS = [50, 67, 80, 100, 125, 150, 200, 300] as const;

/** Next zoom step in, or out, from `zoom` (percent of the page area's width;
 *  100 = fit to width). */
export function nextZoom(zoom: number, dir: 1 | -1): number {
  if (dir > 0) return ZOOM_STEPS.find(z => z > zoom) ?? ZOOM_STEPS[ZOOM_STEPS.length - 1];
  return [...ZOOM_STEPS].reverse().find(z => z < zoom) ?? ZOOM_STEPS[0];
}
