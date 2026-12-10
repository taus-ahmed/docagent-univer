"use client";

/**
 * RUN T19 phase 3: the pages of one PDF, as small pictures with a tick on
 * each, shown under the file on the upload screen BEFORE extraction starts -
 * the same picker with a template and without one. "Select all", "Select
 * none" and a range box (`1-3,5`). A page not ticked is not read at all.
 * The rules are in lib/pagePicker.ts; this only draws them.
 */

import { useEffect, useRef, useState } from "react";
import { Eye } from "lucide-react";
import {
  NO_PAGE_TICKED, allPages, parseRange, rangeText, selectionText, togglePage, type PageChoice,
} from "@/lib/pagePicker";
import PageViewer from "./PageViewer";

interface Props {
  fileName: string;
  choice: PageChoice;
  onChange: (selected: number[]) => void;
  /** RUN T21: the PDF itself, for the VIEW button's large pages (no button
   *  without it) */
  file?: File;
}

export default function PagePicker({ fileName, choice, onChange, file }: Props) {
  const [range, setRange] = useState(rangeText(choice.selected));
  const [rangeBad, setRangeBad] = useState(false);
  const [viewing, setViewing] = useState(false);
  const viewButton = useRef<HTMLButtonElement>(null);
  // the box follows the ticks (a click on a picture rewrites it)
  useEffect(() => { setRange(rangeText(choice.selected)); setRangeBad(false); }, [choice.selected]);

  function closeViewer() {
    setViewing(false);
    // focus goes back to the View button that opened the viewer
    requestAnimationFrame(() => viewButton.current?.focus());
  }

  if (choice.loading) {
    return <p className="page-picker-note" role="status">Counting pages…</p>;
  }
  if (choice.pageCount < 2) return null;

  function applyRange(text: string) {
    const pages = parseRange(text, choice.pageCount);
    if (pages === null) { setRangeBad(true); return; }
    setRangeBad(false);
    onChange(pages);
  }

  const none = choice.selected.length === 0;
  return (
    <div className="page-picker" role="group" aria-label={`Pages of ${fileName}`}>
      <div className="page-picker-bar">
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => onChange(allPages(choice.pageCount))}>Select all</button>
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => onChange([])}>Select none</button>
        {file && (
          <button ref={viewButton} type="button" className="btn btn-ghost btn-sm page-picker-view"
            onClick={() => setViewing(true)} aria-haspopup="dialog"
            title={`See the pages of ${fileName} large, and choose them there`}>
            <Eye size={14} aria-hidden="true" /> View
          </button>
        )}
        <label className="page-picker-range">
          <span className="sr-only">Pages to extract from {fileName}, for example 1-3,5</span>
          <input className="input" type="text" value={range} placeholder="1-3,5"
            aria-invalid={rangeBad || undefined}
            title="Type the pages to extract, for example 1-3,5, then press Enter"
            onChange={e => setRange(e.target.value)}
            onBlur={e => applyRange(e.target.value)}
            onKeyDown={e => { if (e.key === "Enter") { e.preventDefault(); applyRange((e.target as HTMLInputElement).value); } }} />
        </label>
        <span className="page-picker-count" aria-live="polite">{selectionText(choice)}</span>
      </div>
      {rangeBad && <p className="page-picker-warn" role="alert">Pages are numbered 1 to {choice.pageCount}. Type them like 1-3,5.</p>}
      <div className="page-picker-grid">
        {allPages(choice.pageCount).map(p => {
          const on = choice.selected.includes(p);
          const thumb = choice.thumbs?.[p - 1] ?? null;
          return (
            <label key={p} className={`page-thumb ${on ? "on" : "off"}`} title={on ? `Page ${p}: will be read` : `Page ${p}: will not be read`}>
              <input type="checkbox" className="page-thumb-tick" checked={on} aria-label={`Page ${p}`}
                onChange={() => onChange(togglePage(choice.selected, p))} />
              {thumb ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={thumb} alt="" className="page-thumb-img" draggable={false} />
              ) : (
                <div className="page-thumb-img page-thumb-blank" aria-hidden="true">{p}</div>
              )}
              <span className="page-thumb-no">{p}</span>
            </label>
          );
        })}
      </div>
      {none && <p className="page-picker-warn" role="alert">{NO_PAGE_TICKED}</p>}
      {viewing && file && (
        <PageViewer file={file} fileName={fileName} choice={choice} onChange={onChange} onClose={closeViewer} />
      )}
    </div>
  );
}
