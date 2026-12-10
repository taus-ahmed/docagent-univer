// Run: node --test lib/pageViewer.test.ts
// RUN T21 phase 0: the large page viewer's rules.
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  LAST_PAGE_NOTE, pagesToRender, pictureWidth, trapFocus, viewerKey, viewerSelectNone,
  viewerSelectionText, viewerToggle, zoomIn, zoomOut,
} from "./pageViewer.ts";
import { parseRange, rangeText, selectionText } from "./pagePicker.ts";

test("a 25-page file draws only the page on screen and its two neighbours", () => {
  assert.deepEqual(pagesToRender(1, 25), [1, 2]);
  assert.deepEqual(pagesToRender(13, 25), [12, 13, 14]);
  assert.deepEqual(pagesToRender(25, 25), [24, 25]);
  for (let p = 1; p <= 25; p++) assert.ok(pagesToRender(p, 25).length <= 3);
});

test("picture widths are a few allowed sizes, capped at 1600", () => {
  assert.equal(pictureWidth(300), 480);
  assert.equal(pictureWidth(700), 800);
  assert.equal(pictureWidth(700, 2), 1600);
  assert.equal(pictureWidth(4000, 3), 1600);
});

test("the last tick cannot be removed, and the viewer says why", () => {
  assert.deepEqual(viewerToggle([1, 2, 5], 2), { selected: [1, 5], blocked: false });
  assert.deepEqual(viewerToggle([1, 5], 3), { selected: [1, 3, 5], blocked: false });
  const last = viewerToggle([4], 4);
  assert.equal(last.blocked, true);
  assert.deepEqual(last.selected, [4]);
  assert.ok(LAST_PAGE_NOTE.length > 10);
  assert.deepEqual(viewerSelectNone(3), [3]);   // "Select none" keeps the page on screen
});

test("the viewer's line and the picker's line describe the same choice", () => {
  assert.equal(viewerSelectionText([5, 1, 2], 6), "pages 1, 2, 5 of 6");
  assert.equal(viewerSelectionText([3], 6), "page 3 of 6");
  // one state: a choice made in the viewer is the picker's choice, and back
  const fromViewer = viewerToggle(viewerToggle([1, 2, 3, 4, 5, 6], 3).selected, 4).selected;
  assert.equal(rangeText(fromViewer), "1-2, 5-6");
  assert.equal(selectionText({ pageCount: 6, selected: fromViewer }), "4 of 6 pages selected");
  const fromPicker = parseRange("1-3,5", 6)!;
  assert.equal(viewerSelectionText(fromPicker, 6), "pages 1, 2, 3, 5 of 6");
});

test("keys: Esc closes, arrows move inside the file, Space ticks the page on screen", () => {
  assert.deepEqual(viewerKey("Escape", 2, 6), { kind: "close" });
  assert.deepEqual(viewerKey("Escape", 2, 6, true), { kind: "close" });
  assert.deepEqual(viewerKey("ArrowRight", 2, 6), { kind: "go", page: 3 });
  assert.deepEqual(viewerKey("ArrowLeft", 2, 6), { kind: "go", page: 1 });
  assert.equal(viewerKey("ArrowLeft", 1, 6), null);
  assert.equal(viewerKey("ArrowRight", 6, 6), null);
  assert.deepEqual(viewerKey(" ", 4, 6), { kind: "toggle", page: 4 });
  assert.equal(viewerKey(" ", 4, 6, true), null);       // typing a space in the range box
  assert.equal(viewerKey("a", 4, 6), null);
});

test("zoom steps in and out around fit", () => {
  assert.equal(zoomIn(1), 1.25);
  assert.equal(zoomOut(1), 0.75);
  assert.equal(zoomIn(3), 3);
  assert.equal(zoomOut(0.5), 0.5);
});

test("focus stays inside the viewer: Tab wraps at both ends", () => {
  assert.equal(trapFocus(4, 5, false), 0);
  assert.equal(trapFocus(0, 5, true), 4);
  assert.equal(trapFocus(2, 5, false), 3);
  assert.equal(trapFocus(-1, 5, false), 0);
  assert.equal(trapFocus(-1, 5, true), 4);
});
