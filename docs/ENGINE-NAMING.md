# Engine: Naming and Section Detection

Moved from CLAUDE.md sections: "Naming: the page first, then the canonical vocabulary", "Sections and their totals are computed, not asked for".

---

## Naming: the page first, then the canonical vocabulary

`engine/vocabulary.py` turns the registry's `required_fields` /
`numeric_fields` / `date_fields` into the closed label set inference may use,
per document type, chosen by `classify_by_hints` (no LLM call). The order is:

1. **The document's own printed label wins.** An invoice headed `Bill To:` has
   a Bill To field, not a Customer Name field. The page decides, so the name is
   the same on every run *and* it is the name the reader already sees.
2. No printed label (letterhead, signature, stamp, the numbers inside a MICR
   line) → take the name from the list.
3. Printed label ambiguous about *which* value it is → prefer the list's
   precise term (a cheque prints its amount twice).
4. Otherwise `other: <label>`, stripped before it reaches a sheet and counted.
   Currently 1% of labels.

⚠ **The list fixes what things are CALLED, never what gets reported.** The
first version omitted rule 1 and said "use these names in preference to your
own"; the model read that as "do not report what is not listed", dropped the
employer from a payslip and the status from an expense report, and cost one
invoice 34 points. `_EXTRA` fills genuine holes in the registry for the same
reason — a closed list with a hole in it does not mislabel the missing value,
it loses it.

The vocabulary is **standard accounting terminology, not this repo's gold**.
Where they disagree, `GOLD_DIVERGENCE` records it: gold's `Payer Name` is the
**Drawer** (UCC Art. 3), and gold's `Amount` on a cheque is the **Amount in
Figures** (the page states the amount twice and they can disagree).

---

## Sections and their totals are computed, not asked for

`shape_inference.detect_amount_sections` finds every heading followed by 3+
label/amount lines and hands the model a list it must cover. `_split_total`
then cuts **forward** at the first line that is the section's own total.

Both were prompt rules first and the model applied them inconsistently — five
live samples, three different answers on the same document. They have
arithmetic answers, so they are computed. Detected row counts now equal gold
exactly on both financial statements.

The forward cut is load-bearing: "strip while the last line is a total" stops
one line early (`GROSS PROFIT` follows `Total COGS`), "cut at the LAST total"
keeps `Total Non-Current Assets` as a row (`TOTAL ASSETS` follows it), and only
scanning forward protects a genuine data row that merely reads like an
aggregate — a balance sheet lists `Net Income YTD Q1` *before* `Total Equity`.

Still open: per-client schema persistence.
