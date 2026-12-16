"use client";

// A document's pages, stacked one under the other in one scrolling area, like
// any document viewer. Previous / Next, a typed page number, PageUp / PageDown
// and Home / End all go to the TOP of a page; "Page N of M" follows the
// scroll. Only the page on screen and one each side hold an image, so a
// 200-page document stays light. Zoom is a percentage of the area's width;
// 100% is fit to width. The rules live in lib/reviewViewer.ts (tested there).
// This is the review dialog's viewer; the upload page picker has its own
// (PageViewer.tsx, lib/pageViewer.ts).

import { useCallback, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import {
  mostVisible, nextZoom, pageForKey, pageLabel, pagesToLoad, parsePageInput,
  scrollToPageTop, stepPage,
} from "@/lib/reviewViewer";

const PAGE_GAP = 12;
/** US Letter, height / width — the placeholder shape until an image says otherwise */
const DEFAULT_RATIO = 11 / 8.5;

export type PageChangeSource = "scroll" | "nav";

interface Props {
  pages: number[];
  /** the current page (the parent owns it) */
  page: number;
  onPageChange: (page: number, source: PageChangeSource) => void;
  /** page → an object URL for its image; the viewer revokes it when done */
  loadImage: (page: number) => Promise<string>;
  /** text for an image that failed to load */
  errorText?: (page: number, error: unknown) => string;
  /** drawn over a page's image, in its frame (percent positions) */
  renderOverlay?: (page: number) => ReactNode;
  /** a short line about the current page, shown in the toolbar */
  caption?: string;
  /** used in each image's alt text */
  title: string;
}

function typing(t: EventTarget | null): boolean {
  const el = t as HTMLElement | null;
  return !!el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT"
                  || el.isContentEditable);
}

export default function ReviewPageViewer({
  pages, page, onPageChange, loadImage, errorText, renderOverlay, caption, title,
}: Props) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const pageEls = useRef(new Map<number, HTMLDivElement>());
  const [urls, setUrls] = useState<Record<number, string>>({});
  const [errors, setErrors] = useState<Record<number, string>>({});
  const [ratios, setRatios] = useState<Record<number, number>>({});
  const [zoom, setZoom] = useState(100);
  const [pageText, setPageText] = useState(String(page));
  // the page the viewer last showed or reported, so a page the parent sets
  // is scrolled to and a page the scroll reported is not scrolled to again
  const shownRef = useRef<number | null>(null);
  // after Previous / Next / a key, the scroll position belongs to that page
  // until the person scrolls themselves
  const navLockRef = useRef(false);
  const visibleRef = useRef(new Map<number, number>());
  const urlsRef = useRef<Record<number, string>>({});
  const loadingRef = useRef(new Set<number>());

  useEffect(() => { setPageText(String(page)); }, [page]);

  const scrollTo = useCallback((p: number) => {
    const el = pageEls.current.get(p);
    const box = scrollRef.current;
    if (!el || !box) return;
    navLockRef.current = true;
    shownRef.current = p;
    scrollToPageTop(box, el, PAGE_GAP);
  }, []);

  const goTo = useCallback((p: number | null) => {
    if (p == null) return;
    scrollTo(p);
    onPageChange(p, "nav");
  }, [scrollTo, onPageChange]);

  // a page set by the parent (a selected value on another page, first open)
  useLayoutEffect(() => {
    if (shownRef.current !== page) scrollTo(page);
  }, [page, scrollTo, pages.length]);

  // "Page N of M" follows the scroll
  useEffect(() => {
    const box = scrollRef.current;
    if (!box || typeof IntersectionObserver === "undefined") return;
    const visible = visibleRef.current;
    visible.clear();
    const io = new IntersectionObserver(entries => {
      for (const e of entries) {
        const p = Number((e.target as HTMLElement).dataset.page);
        visible.set(p, e.isIntersecting ? e.intersectionRect.height : 0);
      }
      if (navLockRef.current) return;
      const p = mostVisible(visible);
      if (p != null && p !== shownRef.current) {
        shownRef.current = p;
        onPageChange(p, "scroll");
      }
    }, { root: box, threshold: [0, 0.1, 0.25, 0.5, 0.75, 1] });
    pageEls.current.forEach(el => io.observe(el));
    return () => io.disconnect();
  }, [pages, onPageChange]);

  // the person scrolling themselves hands the page indicator back to the scroll
  useEffect(() => {
    const box = scrollRef.current;
    if (!box) return;
    const release = () => {
      if (!navLockRef.current) return;
      navLockRef.current = false;
      const p = mostVisible(visibleRef.current);
      if (p != null && p !== shownRef.current) { shownRef.current = p; onPageChange(p, "scroll"); }
    };
    const opts = { passive: true } as const;
    box.addEventListener("wheel", release, opts);
    box.addEventListener("touchmove", release, opts);
    box.addEventListener("pointerdown", release, opts);
    return () => {
      box.removeEventListener("wheel", release);
      box.removeEventListener("touchmove", release);
      box.removeEventListener("pointerdown", release);
    };
  }, [onPageChange]);

  // load the page on screen and one each side; let go of the rest
  useEffect(() => {
    const want = new Set(pagesToLoad(pages, page, 1));
    for (const p of want) {
      if (urlsRef.current[p] || loadingRef.current.has(p)) continue;
      loadingRef.current.add(p);
      loadImage(p).then(u => {
        loadingRef.current.delete(p);
        if (urlsRef.current[p]) URL.revokeObjectURL(urlsRef.current[p]);
        urlsRef.current = { ...urlsRef.current, [p]: u };
        setUrls(urlsRef.current);
        setErrors(s => { if (!(p in s)) return s; const n = { ...s }; delete n[p]; return n; });
      }).catch(e => {
        loadingRef.current.delete(p);
        setErrors(s => ({ ...s, [p]: errorText ? errorText(p, e) : "The page could not be loaded." }));
      });
    }
    const keep: Record<number, string> = {};
    let dropped = false;
    for (const [k, u] of Object.entries(urlsRef.current)) {
      const p = Number(k);
      if (want.has(p)) keep[p] = u; else { URL.revokeObjectURL(u); dropped = true; }
    }
    if (dropped) { urlsRef.current = keep; setUrls(keep); }
  }, [pages, page, loadImage, errorText]);

  // a URL still loading when a page is let go of is revoked when it arrives
  // and replaced; everything is revoked when the viewer closes
  useEffect(() => () => {
    for (const u of Object.values(urlsRef.current)) URL.revokeObjectURL(u);
    urlsRef.current = {};
  }, []);

  // PageUp / PageDown / Home / End, anywhere in the viewer but a text field
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (typing(e.target) || e.altKey || e.ctrlKey || e.metaKey) return;
      const p = pageForKey(e.key, pages, page);
      if (p == null) return;
      e.preventDefault();
      goTo(p);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [pages, page, goTo]);

  const prev = stepPage(pages, page, -1);
  const next = stepPage(pages, page, 1);
  const knownRatios = Object.values(ratios);
  const fallbackRatio = knownRatios.length ? knownRatios[knownRatios.length - 1] : DEFAULT_RATIO;
  const last = pages.length ? pages[pages.length - 1] : page;

  const submitPage = () => {
    const p = parsePageInput(pageText, pages);
    if (p == null) { setPageText(String(page)); return; }
    goTo(p);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", minHeight: 0, height: "100%" }}>
      {/* toolbar: always shown, one page or many */}
      <div role="toolbar" aria-label="Pages"
           style={{ display: "flex", gap: 6, alignItems: "center", flexWrap: "wrap",
                    padding: "8px 12px", borderBottom: "1px solid var(--border)" }}>
        <button className="btn btn-sm btn-secondary" aria-label="Previous page"
                disabled={prev == null} onClick={() => goTo(prev)}>‹ Previous</button>
        <span style={{ fontSize: 12, color: "var(--text2)", display: "inline-flex", gap: 4, alignItems: "center" }}>
          Page
          <input aria-label="Go to page" inputMode="numeric" value={pageText}
                 onChange={e => setPageText(e.target.value)}
                 onKeyDown={e => { if (e.key === "Enter") { e.preventDefault(); submitPage(); } }}
                 onBlur={submitPage}
                 style={{ width: 44, fontSize: 12, padding: "1px 4px", textAlign: "center",
                          border: "1px solid var(--border)", borderRadius: 4 }}/>
          of {last}
        </span>
        <span className="sr-only" aria-live="polite" style={{ position: "absolute", width: 1, height: 1,
              overflow: "hidden", clip: "rect(0 0 0 0)" }}>{pageLabel(pages, page)}</span>
        <button className="btn btn-sm btn-secondary" aria-label="Next page"
                disabled={next == null} onClick={() => goTo(next)}>Next ›</button>
        <span style={{ flex: 1 }}/>
        <button className="btn btn-sm btn-secondary" aria-label="Zoom out"
                onClick={() => setZoom(z => nextZoom(z, -1))}>−</button>
        <span style={{ fontSize: 12, color: "var(--text2)", minWidth: 40, textAlign: "center" }}>{zoom}%</span>
        <button className="btn btn-sm btn-secondary" aria-label="Zoom in"
                onClick={() => setZoom(z => nextZoom(z, 1))}>+</button>
        <button className={`btn btn-sm ${zoom === 100 ? "btn-primary" : "btn-secondary"}`}
                aria-pressed={zoom === 100} onClick={() => setZoom(100)}>Fit width</button>
        {caption && (
          <div style={{ flexBasis: "100%", fontSize: 11, color: "var(--text3)" }}>{caption}</div>
        )}
      </div>

      {/* the pages, stacked; this is the scrolling element and the pages'
          offsetParent, so a page's offsetTop is its scroll position */}
      <div ref={scrollRef} tabIndex={0} aria-label={`Pages of ${title}`}
           style={{ flex: 1, minHeight: 0, overflow: "auto", position: "relative",
                    background: "var(--surface2)", padding: PAGE_GAP, outline: "none" }}>
        {pages.map(p => {
          const url = urls[p];
          const ratio = ratios[p] ?? fallbackRatio;
          return (
            <div key={p} data-page={p}
                 ref={el => { if (el) pageEls.current.set(p, el); else pageEls.current.delete(p); }}
                 style={{ position: "relative", width: `${zoom}%`, margin: `0 auto ${PAGE_GAP}px`,
                          aspectRatio: `1 / ${ratio}`, background: "var(--surface)",
                          border: "1px solid var(--border)" }}>
              {url ? (
                <>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={url} alt={`Page ${p} of ${title}`}
                       onLoad={e => {
                         const im = e.currentTarget;
                         if (im.naturalWidth) {
                           const r = im.naturalHeight / im.naturalWidth;
                           setRatios(s => (s[p] === r ? s : { ...s, [p]: r }));
                         }
                       }}
                       style={{ width: "100%", height: "100%", display: "block", objectFit: "contain" }}/>
                  {renderOverlay?.(p)}
                </>
              ) : errors[p] ? (
                <p role="alert" style={{ fontSize: 12, color: "var(--red)", padding: 12 }}>
                  Page {p}: {errors[p]}
                </p>
              ) : (
                <p style={{ fontSize: 12, color: "var(--text3)", padding: 12 }}>Page {p}</p>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
