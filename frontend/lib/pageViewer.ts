/**
 * RUN T21 phase 0: the large page viewer opened from the page picker's VIEW
 * button. It shares the picker's state (one PageChoice per file, the same
 * `selected` list, the same server field) - these are only the viewer's own
 * rules, kept free of the DOM so node --test can check them. The component
 * (components/extract/PageViewer.tsx) draws them.
 */

/** The picker's toggle (lib/pagePicker.ts), repeated so this module has no
 *  import: a tick comes off, or goes back on in page order. */
function togglePage(selected: number[], page: number): number[] {
  return selected.includes(page)
    ? selected.filter(p => p !== page)
    : [...selected, page].sort((a, b) => a - b);
}

/** Widths the server renders (it rounds up to one of these, capped at 1600). */
export const VIEWER_WIDTHS = [480, 800, 1200, 1600] as const;

/** The allowed width for a page drawn `cssWidth` px wide on a screen with
 *  `dpr` device pixels per CSS pixel: rounded UP, capped at 1600. */
export function pictureWidth(cssWidth: number, dpr = 1): number {
  const want = Math.ceil(Math.max(1, cssWidth) * Math.max(1, dpr));
  for (const w of VIEWER_WIDTHS) if (want <= w) return w;
  return VIEWER_WIDTHS[VIEWER_WIDTHS.length - 1];
}

/** The pages to draw large: the one on screen and its two neighbours, never
 *  more, never outside the file. */
export function pagesToRender(current: number, pageCount: number): number[] {
  return [current - 1, current, current + 1].filter(p => p >= 1 && p <= pageCount);
}

/** The one plain sentence shown when the user tries to untick the last page. */
export const LAST_PAGE_NOTE = "At least one page must stay ticked: a file with no page ticked cannot be extracted.";

/** A tick from the viewer: like the picker's, except the last tick cannot be
 *  removed. `blocked` says the sentence above must be shown. */
export function viewerToggle(selected: number[], page: number): { selected: number[]; blocked: boolean } {
  if (selected.length === 1 && selected[0] === page) return { selected, blocked: true };
  return { selected: togglePage(selected, page), blocked: false };
}

/** "Select none" from the viewer keeps the page on screen ticked (at least
 *  one page stays ticked). */
export function viewerSelectNone(current: number): number[] {
  return [current];
}

/** "pages 1, 2, 5 of 6" - the viewer's line, in the job list's own words. */
export function viewerSelectionText(selected: number[], pageCount: number): string {
  const s = [...new Set(selected)].sort((a, b) => a - b);
  if (s.length === 0) return `no page of ${pageCount}`;
  return `${s.length === 1 ? "page" : "pages"} ${s.join(", ")} of ${pageCount}`;
}

/** Zoom: a factor of the fitted width; "fit" is 1. */
export const ZOOM_STEPS = [0.5, 0.75, 1, 1.25, 1.5, 2, 3] as const;

export function zoomIn(z: number): number {
  return ZOOM_STEPS.find(s => s > z + 1e-9) ?? ZOOM_STEPS[ZOOM_STEPS.length - 1];
}

export function zoomOut(z: number): number {
  return [...ZOOM_STEPS].reverse().find(s => s < z - 1e-9) ?? ZOOM_STEPS[0];
}

export type ViewerAction =
  | { kind: "close" }
  | { kind: "go"; page: number }
  | { kind: "toggle"; page: number }
  | null;

/**
 * A key pressed inside the viewer -> what it does. Esc closes; the left and
 * right arrows go to the previous and next page; Space ticks or unticks the
 * page on screen. A key typed into the range box (`inField`) does nothing
 * here except Esc.
 */
export function viewerKey(key: string, current: number, pageCount: number, inField = false): ViewerAction {
  if (key === "Escape" || key === "Esc") return { kind: "close" };
  if (inField) return null;
  if (key === "ArrowLeft") return current > 1 ? { kind: "go", page: current - 1 } : null;
  if (key === "ArrowRight") return current < pageCount ? { kind: "go", page: current + 1 } : null;
  if (key === " " || key === "Spacebar") return { kind: "toggle", page: current };
  return null;
}

/** Focus trap: from the element at `index` of `count` focusable elements,
 *  Tab (or Shift+Tab) moves to this index - wrapping at both ends. */
export function trapFocus(index: number, count: number, shift: boolean): number {
  if (count <= 0) return -1;
  if (index < 0) return shift ? count - 1 : 0;
  return shift ? (index - 1 + count) % count : (index + 1) % count;
}
