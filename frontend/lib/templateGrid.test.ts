import { test } from "node:test";
import assert from "node:assert/strict";
import { acrossCells, cardText, checkText, legend, emptiedCells, keepTyped, shown, withoutEmptied, exampleCandidate, exampleCells, fromClipboard, kindOfText, nextCard, preview, sheetsOf, answerGap, notSo, usedText } from "./templateGrid.ts";

const cells = (rows: string[][]) => {
  const out: Record<string, { value: string }> = {};
  rows.forEach((row, r) => row.forEach((v, c) => { if (v) out[`${r},${c}`] = { value: v }; }));
  return out;
};
const HEAD = cells([["Date", "Text", "Amount"]]);
const BAND = { name: "t", header_row: 0, start_row: 1, end_row: 10, columns: ["Date", "Text", "Amount"], c1: 0, c2: 2 };

test("a new table is asked about once, in plain words", () => {
  const shape = { bands: [BAND] };
  const c = nextCard(shape, [], [], HEAD, new Set());
  assert.ok(c && c.kind === "table");
  assert.equal(cardText(c), "This looks like a table with columns Date, Text and Amount. A new row is filled in for every record.");
  assert.doesNotMatch(cardText(c), /slot|region|orientation|declare/i);
  assert.equal(nextCard(shape, [], [], HEAD, new Set([c.key])), null);
  assert.equal(nextCard(shape, [c.region], [], HEAD, new Set()), null);
  assert.equal(nextCard(shape, [], [c.region], HEAD, new Set()), null);
});

test("an unsure reading is a question", () => {
  const s = { type: "table" as const, orientation: "rows" as const, r1: 0, c1: 0, r2: 10, c2: 4, sure: false, columns: ["A", "B"], skipBlank: true };
  const c = nextCard({ suggestions: [s] }, [], [], HEAD, new Set());
  assert.ok(c && c.kind === "table" && c.region.skipBlank);
  assert.match(cardText(c), /^Is this a table with columns A and B\?/);
});

test("the row under the headings is an example; a total is not", () => {
  const ex = exampleCells({ bands: [BAND] });
  assert.equal(kindOfText("12.50", "1,2", ex), "example");
  assert.equal(kindOfText("Total", "1,0", ex), "label");
  assert.equal(kindOfText("Note", "5,0", ex), "label");
  assert.equal(kindOfText("=SUM(A1:A3)", "5,0", ex), "formula");
});

test("sample values typed straight under headings are offered as an example", () => {
  const c = exampleCandidate(cells([["Date", "Text", "Amount"], ["1/2/2025", "Pens", "12.00"]]), new Set());
  assert.ok(c && c.kind === "example" && c.row === 1 && c.cells.length === 3);
  assert.equal(exampleCandidate(cells([["Date", "Text", "Amount"], ["Total", "", "x"]]), new Set()), null);
  assert.equal(exampleCandidate(cells([["Name:", "x", "y"], ["Age:", "3", "4"]]), new Set()), null);
  assert.equal(exampleCandidate(cells([["Date", "Text", "Amount"], ["1/2/2025", "Pens", "12.00"]]), new Set([c.key])), null);
});

test("the preview shows two rows of a table, then what comes after it", () => {
  const p = preview({ ...HEAD, "11,0": { value: "Total" } }, { bands: [BAND], band_cells: Array.from({ length: 30 }, (_, i) => `${1 + Math.floor(i / 3)},${i % 3}`) },
                    { "1,1": "Pens" }, { "11,2": "=SUM(C2:C11)" });
  assert.equal(p.length, 4);
  assert.deepEqual(p[1].map(x => x.kind), ["fill", "example", "fill"]);
  assert.deepEqual(p[3].map(x => x.kind), ["label", "", "formula"]);
});

test("text copied from Excel, and several sheets", () => {
  assert.deepEqual(fromClipboard("a\tb\r\nc\t\r\n"), [["a", "b"], ["c", ""]]);
  assert.deepEqual(fromClipboard(""), []);
  assert.deepEqual(sheetsOf({ sheets: [{ name: "One", cells: {} }, null, { cells: {} }] }).map(s => s.name), ["One", "Sheet2"]);
  assert.equal(sheetsOf({ cells: {} }).length, 1);
});

test("this is wrong: a table, a cell, examples; one sheet of several", () => {
  const g = { cells: { "0,0": { value: "A" } }, regions: [{ r1: 0, c1: 0, r2: 5, c2: 2 }, { r1: 9, c1: 0, r2: 12, c2: 2 }], examples: { "1,0": "x" } };
  const f = (o: any) => ({ text: "", sheet: 0, sheetName: "", ...o });
  const t = notSo(g, f({ kind: "table", r1: 0, c1: 0, r2: 5, c2: 2 }));
  assert.equal(t.regions.length, 1); assert.deepEqual(t.notTables, [{ r1: 0, c1: 0, r2: 5, c2: 2 }]);
  assert.deepEqual(notSo(g, f({ kind: "field", row: 3, col: 1 })).noFill, ["3,1"]);
  const e = notSo(g, f({ kind: "example" }));
  assert.equal(e.cells["1,0"].value, "x"); assert.equal(e.examples, undefined);
  const m = notSo({ sheets: [{ name: "a", cells: {} }, { name: "b", cells: {} }] }, f({ kind: "field", sheet: 1, row: 0, col: 1 }));
  assert.equal(m.sheets[0].noFill, undefined); assert.deepEqual(m.sheets[1].noFill, ["0,1"]);
  assert.equal(g.regions.length, 2);
});

test("a gap in a heading row is one table or two", () => {
  const r = (c1: number, c2: number) => ({ type: "table" as const, orientation: "rows" as const, r1: 0, r2: 4, c1, c2 });
  const q = { sheet: 0, row: 0, text: "", one: [r(0, 5)], two: [r(0, 2), r(4, 5)], columns: [] };
  const g = { cells: {}, regions: [r(0, 2), r(4, 5), { ...r(0, 2), r1: 9, r2: 12 }] };
  assert.equal(answerGap(g, q, "one").regions.length, 2);
  assert.equal(answerGap(answerGap(g, q, "one"), q, "two").regions.length, 3);
});

test("how often a template was used, in words", () => {
  assert.equal(usedText(0, null), "not used yet");
  assert.equal(usedText(1, "2026-12-05T10:00:00"), "used once, last on 5 Dec 2026");
  assert.match(usedText(3, null), /^used 3 times$/);
});

// ── RUN T18: a filled-in file becomes its labels and headings ────────────────
test("a figure is shown as Excel shows it", () => {
  assert.equal(shown("1254", "#,##0.00"), "1,254.00");
  assert.equal(shown("4980.5", '"$"#,##0.00'), "$4,980.50");
  assert.equal(shown("-4980.5", "#,##0.00;(#,##0.00)"), "(4,980.50)");
  assert.equal(shown("-12", "#,##0.00"), "-12.00");
  assert.equal(shown("0.25", "0%"), "25%");
  assert.equal(shown("7", '[$€-407]#,##0.00'), "€7.00");
  assert.equal(shown("1254", undefined), "1254");
  assert.equal(shown("1254", "General"), "1254");
  assert.equal(shown("45000", "yyyy-mm-dd"), "45000");
  assert.equal(shown("007", "#,##0.00"), "007");
  assert.equal(shown("Amount", "#,##0.00"), "Amount");
});

test("an emptied cell is listed, kept as typed, and never saved", () => {
  const g = { cells: { "0,0": { value: "Account", style: {} } }, fill: { "0,1": "0,0" }, emptied: { "0,1": "12345", "4,27": "Harbour Ltd" } };
  const all = emptiedCells(g);
  assert.deepEqual(all.map(e => [e.cell, e.text]), [["B1", "12345"], ["AB5", "Harbour Ltd"]]);
  const k = keepTyped(g, all[0]);
  assert.equal(k.cells["0,1"].value, "12345");
  assert.deepEqual(k.fill, {});
  assert.deepEqual(Object.keys(k.emptied), ["4,27"]);
  assert.equal("emptied" in withoutEmptied(k), false);
  const two = { sheets: [{ name: "A", cells: {} }, { name: "B", ...g }] };
  assert.equal(emptiedCells(two)[0].sheet, 1);
  assert.equal(keepTyped(two, emptiedCells(two)[0]).sheets[1].cells["0,1"].value, "12345");
  assert.equal("emptied" in withoutEmptied(two).sheets[1], false);
});

test("a record of two rows: both are example rows", () => {
  const s = { bands: [{ name: "T", header_row: 0, start_row: 1, end_row: 2, columns: ["Description", "Date"], c1: 0, c2: 0, record_rows: 2 }], band_cells: ["1,0", "2,0"] };
  assert.deepEqual([...exampleCells(s)], ["1,0", "2,0"]);
  assert.deepEqual(preview({}, s, { "1,0": "Shop", "2,0": "1 May" }).map(r => r[0].text), ["", "Shop", "1 May"]);
});

test("a card only for what will be filled in", () => {
  assert.equal(nextCard({ bands: [BAND], band_cells: [] }, [], [], HEAD, new Set()), null);
  assert.ok(nextCard({ bands: [BAND], band_cells: ["1,0"] }, [], [], HEAD, new Set()));
  const ex = cells([["Date", "Text", "Amount"], ["1/2/2025", "Pens", "12.00"]]);
  assert.equal(exampleCandidate(ex, new Set(), [{ r1: 0, c1: 0, r2: 10, c2: 2 }]), null);
});

test("the line under the grid says what this sheet does, and nothing else", () => {
  assert.deepEqual(legend(null, 0, 0, 0), []);
  assert.deepEqual(legend({ field_cells: ["0,1"], bands: [BAND] }, 3, 0, 0).map(x => x.text),
    ["Filled in from the document (1 cell)", "Table: a new row for every record (1)", "Words you typed: copied as they are"]);
  const turned = { ...BAND, orientation: "columns" as const, start_row: 0, end_row: 1, c1: 0, c2: 2 };
  assert.deepEqual(legend({ bands: [turned] }, 0, 1, 1).map(x => x.kind), ["column", "example", "formula"]);
  const shape = { bands: [turned], band_cells: ["0,1", "0,2", "1,1", "1,2"] };
  assert.equal(acrossCells(shape).size, 4);
  assert.equal(preview({ "0,0": { value: "Name" }, "1,0": { value: "Pay" } }, shape)[1][2].text, "…");
});

test("after a save", () => {
  const n = { sheet: 0, row: 0, col: 0, text: "x", blocks: false };
  assert.equal(checkText([n]), "Saved. One cell to check:");
  assert.equal(checkText([n, n]), "Saved. 2 cells to check:");
});
