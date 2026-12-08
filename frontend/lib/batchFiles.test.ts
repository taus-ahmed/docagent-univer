import test from "node:test";
import assert from "node:assert/strict";
import { batchText, fileLines } from "./batchFiles.ts";

const files = [{ name: "a.pdf", state: "done" as const }, { name: "b.pdf", state: "failed" as const }];

test("the batch says how many files are done", () => {
  assert.equal(batchText({ total_docs: 5, files }), "2 of 5 files done, 3 to go");
  assert.equal(batchText({ total_docs: 2, files }), "2 of 2 files done");
  assert.equal(batchText({ total_docs: 1, files: [] }), "");
  assert.equal(batchText(null), "");
});

test("each finished file has its state in words", () => {
  assert.deepEqual(fileLines({ files }).map(f => [f.name, f.text, f.failed]),
    [["a.pdf", "done", false], ["b.pdf", "could not be read", true]]);
});
