// Run: node --test lib/pagePicker.test.ts
// RUN T19 phase 3: the page picker's rules and the download switch's memory.
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  filesWithNoPage, fullChoice, loadSheets, parseRange, rangeText, saveSheets,
  selectedPagesPayload, selectionText, showSheetsSwitch, stillCounting, togglePage,
} from "./pagePicker.ts";

test("every page is ticked to begin with", () => {
  assert.deepEqual(fullChoice(6).selected, [1, 2, 3, 4, 5, 6]);
  assert.equal(fullChoice(6).thumbs, null);
});

test("a tick comes off and goes back on, kept in page order", () => {
  const off = togglePage([1, 2, 3], 2);
  assert.deepEqual(off, [1, 3]);
  assert.deepEqual(togglePage(off, 2), [1, 2, 3]);
});

test("the range box: 1-3,5 and its mistakes", () => {
  assert.deepEqual(parseRange("1-3,5", 6), [1, 2, 3, 5]);
  assert.deepEqual(parseRange(" 5 , 3-1 ", 6), [1, 2, 3, 5]);
  assert.deepEqual(parseRange("2;4", 6), [2, 4]);
  assert.equal(parseRange("1-9", 6), null);           // past the end
  assert.equal(parseRange("0,2", 6), null);           // no page 0
  assert.equal(parseRange("a-b", 6), null);
  assert.equal(parseRange("", 6), null);
});

test("the ticks written as a range", () => {
  assert.equal(rangeText([1, 2, 3, 5, 7, 8]), "1-3, 5, 7-8");
  assert.equal(rangeText([4]), "4");
  assert.equal(rangeText([]), "");
});

test("what the picker says under the pictures", () => {
  assert.equal(selectionText({ pageCount: 6, selected: [1, 2, 5] }), "3 of 6 pages selected");
  assert.equal(selectionText({ pageCount: 6, selected: [1, 2, 3, 4, 5, 6] }), "All 6 pages selected");
  assert.equal(selectionText({ pageCount: 6, selected: [] }), "No page selected");
});

test("the server field: one entry per file, named; nothing when every page is ticked", () => {
  const entries = [
    { name: "a.pdf", pages: { pageCount: 6, selected: [1, 2, 5], thumbs: null } },
    { name: "b.pdf", pages: { pageCount: 3, selected: [1, 2, 3], thumbs: null } },
    { name: "c.png", pages: null },
  ];
  assert.deepEqual(selectedPagesPayload(entries), [{ name: "a.pdf", pages: [1, 2, 5] }, null, null]);
  entries[0].pages!.selected = [1, 2, 3, 4, 5, 6];
  assert.equal(selectedPagesPayload(entries), undefined);  // RULE A: no choice sent
});

test("a file with no page ticked cannot start, and is named", () => {
  const entries = [
    { name: "a.pdf", pages: { pageCount: 6, selected: [], thumbs: null } },
    { name: "b.pdf", pages: { pageCount: 1, selected: [1], thumbs: null } },
  ];
  assert.deepEqual(filesWithNoPage(entries), ["a.pdf"]);
  assert.equal(selectedPagesPayload(entries), undefined);  // never sent as "no pages"
  assert.equal(stillCounting([{ name: "x.pdf", pages: { pageCount: 1, selected: [1], thumbs: null, loading: true } }]), true);
});

test("the switch is remembered for the browser, off by default", () => {
  const store = new Map<string, string>();
  const ks = { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); } };
  assert.equal(loadSheets(ks), "combined");
  saveSheets(ks, "per_document");
  assert.equal(loadSheets(ks), "per_document");
  saveSheets(ks, "combined");
  assert.equal(loadSheets(ks), "combined");
  assert.equal(loadSheets(null), "combined");
});

test("the switch is shown only for a job of two or more documents", () => {
  assert.equal(showSheetsSwitch({ total_docs: 1 }, 1), false);
  assert.equal(showSheetsSwitch({ total_docs: 1 }, 2), true);
  assert.equal(showSheetsSwitch({ total_docs: 3 }, 0), true);
});
