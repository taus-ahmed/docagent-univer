/** RUN T17: what documents cost. The server prices each document by the model
 *  that answered (`cost_usd`); a document whose calls were not recorded (an old
 *  job) has no price, and is counted instead of guessed. */

export interface Priced { cost_usd?: number | null; cost_models?: string[] }

/** "$0.0052", "$0.34", "$1,204.50"; a sum too small to show is said so. */
export function usd(n: number): string {
  if (!Number.isFinite(n) || n <= 0) return "$0.00";
  if (n < 0.0001) return "under $0.0001";
  if (n < 0.1) return `$${n.toFixed(4)}`;
  return `$${n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function costs(docs: Priced[]) {
  const priced = docs.filter(d => typeof d.cost_usd === "number");
  const total = priced.reduce((s, d) => s + (d.cost_usd as number), 0);
  const models = [...new Set(priced.flatMap(d => d.cost_models ?? []))].sort();
  return { total, priced: priced.length, unpriced: docs.length - priced.length,
           each: priced.length ? total / priced.length : 0, models };
}
