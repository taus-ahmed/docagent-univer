# UI viewer port: what stage/t23-ui had, what was missing (before changes)

1. Already there (T21): `PageViewer.tsx` + `lib/pageViewer.ts` is the UPLOAD page picker's large viewer (one page, zoom/fit, thumbnail strip, ticks). It is not the review viewer; it is kept unchanged.
2. Review dialog (`ReviewPanel.tsx`): one page image at a time, page bar drawn only when `pages.length > 1`, no zoom, Next/Previous swap the image without resetting scroll. RUN T19 `pageNav(..., selected_pages)` limits pages to the ones read.
3. `ResultsGrid.tsx`: the Review button opens the dialog only when review status has loaded for that document; before that a click does nothing.
4. `app/extract/page.tsx`: react-dropzone, PDFs/images only, rejected files dropped silently; the "Folder" tab is a typed path that nothing reads (`folderPath`, also cleared in `reset()`).
5. Missing (a): single-page job view with "Page 1 of 1", Prev/Next disabled, opening before review status loads (view-only).
6. Missing (b): Choose folder (webkitdirectory), folder drop with recursive readEntries, PDF/image filter, "N found, M skipped" with reasons, confirm before adding.
7. Missing (c): review pages stacked in one scroll, Next/Prev/typed page/PgUp/PgDn/Home/End to a page top, indicator follows scroll, only current ±1 loaded, zoom and Fit width.
8. Missing (d): tests for the above in the `npm test` list.
9. Name clash: the old branch's review viewer was also called `PageViewer.tsx` / `lib/pageViewer.ts`; ported as `ReviewPageViewer.tsx` / `lib/reviewViewer.ts`.
10. `FolderUpload.tsx` and `lib/folderFiles.ts` (+ test) did not exist here; taken from ui/viewer-folder unchanged.
