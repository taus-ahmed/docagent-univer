// Run: node --test lib/reviewViewer.test.ts
// The review dialog's page viewer (ReviewPageViewer; not the upload page
// picker's PageViewer, whose rules are lib/pageViewer.ts): a one-page document can be viewed, Next and Previous open
// a page at its top, the page indicator follows the scroll, only nearby pages
// load, and the keys and a typed number go where they say.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  canView, mostVisible, nextZoom, pageForKey, pageLabel, pagesToLoad, parsePageInput,
  resultPages, scrollToPageTop, stepPage, viewOnlyDoc,
} from "./reviewViewer.ts";

const grid = readFileSync(new URL("../components/extract/ResultsGrid.tsx", import.meta.url), "utf8");
const panel = readFileSync(new URL("../components/extract/ReviewPanel.tsx", import.meta.url), "utf8");
const viewer = readFileSync(new URL("../components/extract/ReviewPageViewer.tsx", import.meta.url), "utf8");

test("a single-page job can be viewed: the button is enabled for one page", () => {
  assert.equal(canView(1), true);
  assert.equal(canView(null), true);         // count not known yet: a document has a page 1
  assert.equal(canView(undefined), true);
  assert.equal(canView(200), true);
  assert.equal(canView(0), false);
  // the grid's button is enabled by canView, and opens even before review status loads
  assert.match(grid, /disabled=\{!canView\(data\?\._page_count/);
  assert.match(grid, /reviewFull \?\? \(reviewResult \? viewOnlyDoc\(reviewResult\) : undefined\)/);
  assert.match(grid, /viewOnly=\{!reviewFull\}/);
  // the page bar is not hidden for one page any more
  assert.doesNotMatch(panel, /pages\.length > 1 &&/);
  assert.match(viewer, /role="toolbar" aria-label="Pages"/);
});

test("a one-page document's page bar reads Page 1 of 1, Previous and Next both off", () => {
  assert.equal(pageLabel([1], 1), "Page 1 of 1");
  assert.equal(stepPage([1], 1, 1), null);
  assert.equal(stepPage([1], 1, -1), null);
  assert.deepEqual(pagesToLoad([1], 1), [1]);
});

test("Next scrolls the page area to the TOP of the new page", () => {
  // the page area mid-way down page 1; page 2 starts 1100px down
  const area = { scrollTop: 640 };
  const page1 = { offsetTop: 12 }, page2 = { offsetTop: 1112 };
  const next = stepPage([1, 2, 3], 1, 1);
  assert.equal(next, 2);
  scrollToPageTop(area, page2, 12);
  assert.equal(area.scrollTop, 1100);        // page 2's top edge at the top of the area
  // Previous back to page 1: the very top, scrollTop 0
  scrollToPageTop(area, page1, 12);
  assert.equal(area.scrollTop, 0);
  // and the component uses exactly this for Previous / Next / keys / typed page
  assert.match(viewer, /scrollToPageTop\(box, el, PAGE_GAP\)/);
  assert.match(viewer, /aria-label="Next page"[\s\S]*?onClick=\{\(\) => goTo\(next\)\}/);
});

test("only the page on screen and one each side load, for any length", () => {
  const pages = Array.from({ length: 200 }, (_, i) => i + 1);
  assert.deepEqual(pagesToLoad(pages, 1), [1, 2]);
  assert.deepEqual(pagesToLoad(pages, 100), [99, 100, 101]);
  assert.deepEqual(pagesToLoad(pages, 200), [199, 200]);
});

test("the page indicator follows the page most on screen", () => {
  assert.equal(mostVisible(new Map([[3, 120], [4, 600], [5, 0]])), 4);
  assert.equal(mostVisible(new Map([[2, 500], [1, 500]])), 1);   // tie: the earlier page
  assert.equal(mostVisible(new Map()), null);
  assert.match(viewer, /new IntersectionObserver\(/);
});

test("PageUp / PageDown / Home / End", () => {
  const pages = [1, 2, 3, 4];
  assert.equal(pageForKey("PageDown", pages, 2), 3);
  assert.equal(pageForKey("PageUp", pages, 2), 1);
  assert.equal(pageForKey("PageUp", pages, 1), null);
  assert.equal(pageForKey("Home", pages, 3), 1);
  assert.equal(pageForKey("End", pages, 1), 4);
  assert.equal(pageForKey("j", pages, 1), null);   // the value keys stay the panel's
});

test("typing a page number jumps to it; past the end goes to the last page", () => {
  const pages = [1, 2, 3, 4, 5];
  assert.equal(parsePageInput("3", pages), 3);
  assert.equal(parsePageInput(" 9 ", pages), 5);
  assert.equal(parsePageInput("0", pages), 1);
  assert.equal(parsePageInput("abc", pages), null);
  assert.equal(parsePageInput("", pages), null);
  assert.equal(parsePageInput("3", [2, 4, 6]), 2);
});

test("zoom steps; 100 is fit to width", () => {
  assert.equal(nextZoom(100, 1), 125);
  assert.equal(nextZoom(100, -1), 80);
  assert.equal(nextZoom(300, 1), 300);
  assert.equal(nextZoom(50, -1), 50);
  assert.match(viewer, /setZoom\(100\)\}>Fit width/);
});

test("view-only document: its pages from the result, no values, nothing to mark", () => {
  assert.deepEqual(resultPages(null), [1]);
  assert.deepEqual(resultPages({ field_provenance: { B2: { page: 2 } },
                                 table_rows: [{ _page: 1 }], items_rows: [{ _page: 3 }] }), [1, 2, 3]);
  const d = viewOnlyDoc({ id: 7, filename: "one.pdf", document_type: null, needs_review: true,
                          reviewed: false, extracted_data: {} });
  assert.deepEqual(d.pages, [1]);
  assert.deepEqual(d.values, []);
  assert.equal(d.doc_id, 7);
  assert.match(panel, /\{!viewOnly && \(\s*<button className="btn btn-secondary btn-sm" onClick=\{markDocument\}/);
});
