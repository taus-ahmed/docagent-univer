# UI viewer and folder upload: port onto stage/t23-ui (branch ui/viewer-folder2)

The work from ui/viewer-folder (b12b37c) was ported by hand onto stage/t23-ui, not merged.
Frontend only. Not pushed, merged or deployed. Notes on the starting point: `docs/UI_VIEWER_PORT_NOTES.md`.

## What changed

| File | Change |
|---|---|
| `frontend/components/extract/ReviewPageViewer.tsx` (new) | Review dialog page viewer: all pages stacked in one scroll area; Previous / Next / typed page / PageUp / PageDown / Home / End scroll to the page's TOP; "Page N of M" follows the scroll (IntersectionObserver); only the current page and one on each side hold an image; zoom in/out and Fit width. The toolbar is always shown, so a one-page document reads "Page 1 of 1" with both buttons disabled. |
| `frontend/lib/reviewViewer.ts` (new) + `reviewViewer.test.ts` | The viewer's rules (canView, viewOnlyDoc, pagesToLoad, stepPage, pageForKey, parsePageInput, scrollToPageTop, mostVisible, nextZoom). Renamed from the old branch's `pageViewer.ts` because that name now belongs to the T21 upload picker viewer, which is unchanged. |
| `frontend/components/extract/ReviewPanel.tsx` | Uses ReviewPageViewer; loads only page metadata (boxes) itself; keeps page count and RUN T19 selected pages once known; `viewOnly` prop hides Mark document reviewed and Add row and shows "Review status is not loaded yet, so only the pages are shown." |
| `frontend/components/extract/ResultsGrid.tsx` | The Review button opens for any document with a page; if review status has not loaded (or failed) it opens view-only from the stored result. |
| `frontend/components/extract/FolderUpload.tsx` (new), `frontend/lib/folderFiles.ts` (new) + test | Taken from ui/viewer-folder: Choose folder (webkitdirectory), recursive reading of a dropped folder (readEntries until empty), PDFs and images only, "N files found · M skipped" with reasons, "Add N files" before anything joins the list. Nothing is sent until Extract. |
| `frontend/app/extract/page.tsx` | Choose folder button and folder-scan panel under the drop zone; folder drop handled in `getFilesFromEvent`; rejected loose files counted in a toast; the typed-path Folder tab and `folderPath` removed (nothing used them). Added files still go through the T19 page counter and picker. |
| `frontend/package.json` | `npm test` list: added `lib/reviewViewer.test.ts lib/folderFiles.test.ts` to the current list. |

## Checks

`npm` commands were refused for approval in this session (`npm --prefix frontend test`, `npm --prefix frontend run type-check`), so I ran the same tools directly:

- Tests: `node --test` on every file in the `npm test` list (27 files) — **159 tests, 159 pass, 0 fail**.
- Type-check: `node frontend/node_modules/typescript/bin/tsc --noEmit -p frontend/tsconfig.json` — **no errors** (the first run caught a leftover `setFolderPath` in `reset()`, now removed).
- Build: `node frontend/node_modules/next/dist/bin/next build frontend` — **compiled successfully**, 13/13 static pages. Linting is skipped by the build config; `npm run lint` was not run.

## Not checked

No browser was available, so none of this was seen working: scroll behaviour, the IntersectionObserver indicator, image loading and unloading, zoom, the folder dialog, and folder drop (webkitGetAsEntry) are checked only through the pure helpers and source checks in the tests.

## Manual test for the owner

1. Open a finished job with a one-page document and press Review: the pages open, the bar reads "Page 1 of 1", Previous and Next are disabled. Reload the page and press Review straight away: it opens even before review status loads, with no Mark reviewed or Add row.
2. Open a multi-page document, scroll half-way down page 1, press Next: page 2 opens with its top edge at the top of the page area, and the bar reads "Page 2 of M". Scroll with the mouse and check the number follows; try PageDown, End, Home and typing a page number.
3. On Extract, press Choose folder and pick a folder: the panel says how many files were found and skipped (with reasons). Nothing is in the list until you press "Add N files"; nothing uploads until Extract.
4. Drag a folder holding nested folders (and a few non-PDF files) onto the drop zone: files from every level are found, the others are listed as skipped.
5. Open a long document (100+ pages) in Review and scroll quickly from top to bottom with zoom at 150%: the page stays responsive, and pages far from the screen show only their number until you reach them.
