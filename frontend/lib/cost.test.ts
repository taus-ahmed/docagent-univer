import test from "node:test";
import assert from "node:assert/strict";
import { costs, usd } from "./cost.ts";

test("small sums are dollars, never dollars and cents at once", () => {
  assert.equal(usd(0), "$0.00");
  assert.equal(usd(0.005), "$0.0050");
  assert.equal(usd(0.00001), "under $0.0001");
  assert.equal(usd(0.34), "$0.34");
  assert.equal(usd(1204.5), "$1,204.50");
});

test("a document without a price is counted, not guessed", () => {
  const c = costs([{ cost_usd: 0.01, cost_models: ["m-lite"] }, { cost_usd: 0.03, cost_models: ["m-big"] }, { cost_usd: null }, {}]);
  assert.equal(c.total, 0.04);
  assert.equal(c.each, 0.02);
  assert.deepEqual([c.priced, c.unpriced], [2, 2]);
  assert.deepEqual(c.models, ["m-big", "m-lite"]);
});
