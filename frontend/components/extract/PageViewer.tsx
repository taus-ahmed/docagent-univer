"use client";

/**
 * RUN T21 phase 0: the large page viewer, opened from a PDF's page picker by
 * its VIEW button - the same picker (and so the same viewer) with a template
 * and without one. A modal over the whole screen: the app behind cannot be
 * used until it closes (aria-modal, focus kept inside, background scroll
 * locked, focus back on the View button on close). Close button and Esc.
 *
 * One big page (fitted to the window width; zoom in, zoom out, fit), previous
 * / next buttons and the arrow keys, and a strip of the picker's small
 * pictures to jump to any page. Ticks here change the picker's own choice at
 * once (`onChange` is the picker's), so there is one state and one server
 * field. Only the page on screen and its two neighbours are drawn large, on
 * demand; a picture is fetched once per page and size and kept while open.
 * The rules are in lib/pageViewer.ts; this only draws them.
 */

import { useCallback, useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent } from "react";
import { ChevronLeft, ChevronRight, Maximize2, X, ZoomIn, ZoomOut } from "lucide-react";
import { extractApi } from "@/lib/api";
import { allPages, parseRange, rangeText, type PageChoice } from "@/lib/pagePicker";
import {
  LAST_PAGE_NOTE, pagesToRender, pictureWidth, trapFocus, viewerKey, viewerSelectNone,
  viewerSelectionText, viewerToggle, zoomIn, zoomOut,
} from "@/lib/pageViewer";

interface Props {
  file: File;
  fileName: string;
  choice: PageChoice;
  onChange: (selected: number[]) => void;
  onClose: () => void;
}

const FOCUSABLE = 'button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])';

export default function PageViewer({ file, fileName, choice, onChange, onClose }: Props) {
  const pageCount = choice.pageCount;
  const [current, setCurrent] = useState(() => choice.selected[0] ?? 1);
  const [zoom, setZoom] = useState(1);
  const [note, setNote] = useState<string | null>(null);
  const [range, setRange] = useState(rangeText(choice.selected));
  const [rangeBad, setRangeBad] = useState(false);
  const [stageWidth, setStageWidth] = useState(800);
  // large pictures: `${page}@${width}` -> data URL, null = failed, absent = not asked
  const [large, setLarge] = useState<Record<string, string | null>>({});
  const asked = useRef(new Set<string>());
  const dialog = useRef<HTMLDivElement>(null);
  const stage = useRef<HTMLDivElement>(null);

  useEffect(() => { setRange(rangeText(choice.selected)); setRangeBad(false); }, [choice.selected]);

  // background scroll locked while open; focus moves into the dialog
  useLayoutEffect(() => {
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    dialog.current?.querySelector<HTMLElement>(".page-viewer-close")?.focus();
    return () => { document.body.style.overflow = prev; };
  }, []);

  // the fitted width follows the window
  useEffect(() => {
    const measure = () => setStageWidth(Math.max(200, (stage.current?.clientWidth ?? 800) - 24));
    measure();
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  }, []);

  const width = pictureWidth(stageWidth * zoom, typeof window !== "undefined" ? window.devicePixelRatio : 1);

  // draw the page on screen and its two neighbours, each fetched once
  useEffect(() => {
    const want = pagesToRender(current, pageCount).filter(p => !asked.current.has(`${p}@${width}`));
    if (!want.length) return;
    want.forEach(p => asked.current.add(`${p}@${width}`));
    // an answer is always kept, even after the user moved on: it is asked once
    const store = (pics: (string | null)[] | null) => setLarge(cur => {
      const next = { ...cur };
      want.forEach(p => { next[`${p}@${width}`] = pics?.[p - 1] ?? null; });
      return next;
    });
    extractApi.getPagePictures(file, want, width).then(store).catch(() => store(null));
  }, [current, width, file, pageCount]);

  const toggle = useCallback((page: number) => {
    const r = viewerToggle(choice.selected, page);
    setNote(r.blocked ? LAST_PAGE_NOTE : null);
    if (!r.blocked) onChange(r.selected);
  }, [choice.selected, onChange]);

  function applyRange(text: string) {
    const pages = parseRange(text, pageCount);
    if (pages === null) { setRangeBad(true); return; }
    setRangeBad(false);
    setNote(null);
    onChange(pages);
  }

  function onKeyDown(e: KeyboardEvent<HTMLDivElement>) {
    if (e.key === "Tab") {
      const items = Array.from(dialog.current?.querySelectorAll<HTMLElement>(FOCUSABLE) ?? []);
      const at = items.indexOf(document.activeElement as HTMLElement);
      const to = trapFocus(at, items.length, e.shiftKey);
      if (to >= 0) { e.preventDefault(); items[to].focus(); }
      return;
    }
    const target = e.target as HTMLElement;
    const inField = target.tagName === "INPUT" && (target as HTMLInputElement).type === "text";
    // Space on a focused button or tick box is that control's own click
    if (e.key === " " && (target.tagName === "BUTTON" || target.tagName === "INPUT")) return;
    const act = viewerKey(e.key, current, pageCount, inField);
    if (!act) return;
    e.preventDefault();
    if (act.kind === "close") onClose();
    else if (act.kind === "go") setCurrent(act.page);
    else toggle(act.page);
  }

  const on = choice.selected.includes(current);
  const pic = large[`${current}@${width}`];
  const thumb = choice.thumbs?.[current - 1] ?? null;

  return (
    <div className="page-viewer-backdrop">
      {/* tabIndex -1: a click on the picture keeps focus in the dialog, so Esc and the arrows still work */}
      <div ref={dialog} className="page-viewer" role="dialog" aria-modal="true" tabIndex={-1}
        aria-label={`Pages of ${fileName}`} onKeyDown={onKeyDown}>
        <div className="page-viewer-bar">
          <strong className="page-viewer-title" title={fileName}>{fileName}</strong>
          <span className="page-viewer-count" aria-live="polite">{viewerSelectionText(choice.selected, pageCount)}</span>
          <button type="button" className="btn btn-ghost btn-sm page-viewer-close" onClick={onClose}>
            <X size={16} aria-hidden="true" /> Close
          </button>
        </div>
        <div className="page-viewer-bar">
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => { setNote(null); onChange(allPages(pageCount)); }}>Select all</button>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => { setNote(null); onChange(viewerSelectNone(current)); }}
            title="Keeps only the page on screen ticked">Select none</button>
          <label className="page-picker-range">
            <span className="sr-only">Pages to extract from {fileName}, for example 1-3,5</span>
            <input className="input" type="text" value={range} placeholder="1-3,5" aria-invalid={rangeBad || undefined}
              onChange={e => setRange(e.target.value)}
              onBlur={e => applyRange(e.target.value)}
              onKeyDown={e => { if (e.key === "Enter") { e.preventDefault(); applyRange((e.target as HTMLInputElement).value); } }} />
          </label>
          <span className="page-viewer-spacer" />
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setZoom(zoomOut)} aria-label="Zoom out"><ZoomOut size={16} aria-hidden="true" /></button>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setZoom(1)} aria-label="Fit to width"><Maximize2 size={16} aria-hidden="true" /> Fit</button>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setZoom(zoomIn)} aria-label="Zoom in"><ZoomIn size={16} aria-hidden="true" /></button>
        </div>
        {rangeBad && <p className="page-picker-warn" role="alert">Pages are numbered 1 to {pageCount}. Type them like 1-3,5.</p>}
        {note && <p className="page-picker-warn" role="alert">{note}</p>}
        <div className="page-viewer-body">
          <div className="page-viewer-strip" role="group" aria-label="All pages">
            {allPages(pageCount).map(p => {
              const t = choice.thumbs?.[p - 1] ?? null;
              const ticked = choice.selected.includes(p);
              return (
                <div key={p} className={`page-thumb ${ticked ? "on" : "off"} ${p === current ? "current" : ""}`}>
                  <input type="checkbox" className="page-thumb-tick" checked={ticked} aria-label={`Tick page ${p}`}
                    onChange={() => toggle(p)} />
                  <button type="button" className="page-viewer-jump" onClick={() => setCurrent(p)}
                    aria-label={`Show page ${p}`} aria-current={p === current ? "page" : undefined}>
                    {t ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img src={t} alt="" className="page-thumb-img" draggable={false} />
                    ) : (
                      <span className="page-thumb-img page-thumb-blank" aria-hidden="true">{p}</span>
                    )}
                    <span className="page-thumb-no">{p}</span>
                  </button>
                </div>
              );
            })}
          </div>
          <div ref={stage} className="page-viewer-stage">
            <div className={`page-viewer-page ${on ? "on" : "off"}`} style={{ width: Math.round(stageWidth * zoom) }}>
              <label className="page-viewer-tick">
                <input type="checkbox" checked={on} onChange={() => toggle(current)} />
                <span>Page {current}{on ? ": will be read" : ": will not be read"}</span>
              </label>
              {pic ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={pic} alt={`Page ${current} of ${fileName}`} className="page-viewer-img" draggable={false} />
              ) : (
                // until the large picture comes, the small one stretched (or the number)
                thumb && pic === undefined ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={thumb} alt={`Page ${current} of ${fileName} (loading)`} className="page-viewer-img blurry" draggable={false} />
                ) : (
                  <div className="page-viewer-img page-thumb-blank" role="status">
                    {pic === null ? `Page ${current} could not be drawn` : `Loading page ${current}…`}
                  </div>
                )
              )}
            </div>
          </div>
        </div>
        <div className="page-viewer-bar page-viewer-nav">
          <button type="button" className="btn btn-ghost btn-sm" disabled={current <= 1}
            onClick={() => setCurrent(c => Math.max(1, c - 1))}><ChevronLeft size={16} aria-hidden="true" /> Previous</button>
          <span className="page-viewer-pos">Page {current} of {pageCount}</span>
          <button type="button" className="btn btn-ghost btn-sm" disabled={current >= pageCount}
            onClick={() => setCurrent(c => Math.min(pageCount, c + 1))}>Next <ChevronRight size={16} aria-hidden="true" /></button>
        </div>
      </div>
    </div>
  );
}
