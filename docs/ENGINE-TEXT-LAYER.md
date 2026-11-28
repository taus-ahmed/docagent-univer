# Engine: Text Layer, Join Rule, and Inference Column Reading

Moved from CLAUDE.md sections: "The text layer carries geometry", "One join rule for a multi-line value (D9)", "Inference reads the page with its columns (I5)".

---

## The text layer carries geometry, not just characters (`engine/text_layer.py`)

`page.extract_text()` returns a flat string, and everything downstream — the
prompt, grounding, the confidence vocabulary — saw a document with no geometry
in it. Two defect classes follow directly, and neither is visible in the output.

**A word may not span a font size (I10).** `extract_words()` groups characters
on horizontal adjacency alone. A page printing several texts at different
SCALES over one band of y — a statement with a 2.4pt legal layer and callouts
over it — has their characters interleaved in x, and the size-blind grouping
**shatters every one of them**: 718 characters at five sizes in one 12pt band of
`round2/HTR-043235.pdf` gave 265 shards (`'A' 'AM' 'n' 'T' 'on'`) where the
size-aware reading gives 116 words (`'For' 'consumer' 'accounts'`). Across that
file, **5 date-shaped words against 133**, and the prompt carried **3** of ~130
transaction lines. Round 2 run 12 returned two rows that summed correctly and
hid 128; the model never had the others.

⚠ **I7 IS THE SAME ROOT, from the other axis** — the text layer handing the
pipeline characters in an order the page does not print them in. I7 stacks two
texts vertically and clusters them into one line; I10 lays them side by side and
groups them into one word. Neither is a model defect, and neither is visible in
the model's answer. SampleBill's `00000000112538645596` was never an
unrecoverable overprint: it is `0000123456` over `0000158659` at 11.0pt and
10.2pt, and both now come back whole. `overprinted_spans` therefore compares
characters **within one font size and within 1.0pt of one baseline**; a
cross-size overlap is two separable texts, and leaving it counted condemned 910
words on HTR and 13 on SampleBill — the values the fix had just rescued.

**The prompt is rebuilt only when the page is shredded.** `extract_text()`
groups the same size-blind way, so fixing the words alone left the model reading
shards. A page is rebuilt when the **shard ratio ≥ 1.05** (per page: HTR 2.51
and 1.14; the highest clean page in the corpus is 1.013) **or** when a recovered
word is absent from the raw text (SampleBill p4 sits at 1.00 and still hides its
account number). 10 of 114 corpus pages rebuild. `[TEXTLAYER] … SHREDDED TEXT
LAYER` says so before the model is asked, with `validation.shredded_pages`,
a note and `needs_review`. ⚠ **It does NOT detect a scanned page or a thin OCR
text layer** — `round2/bank-statement-sample.pdf` is 108 words over 66 images
and scores 1.00. Two failures, two signals; DECISION-LOG §21.

> A **coverage indicator** (rows emitted vs candidate rows detected) was
> prototyped and **rejected on evidence**: on a corpus scoring 97.2% with 100%
> structure fidelity it reads 0.15–0.75, median 0.38, with 17 of 35 bands
> abstaining, against 0.08 for HTR. A ratio reading 0.38 on a perfect invoice
> trains people to ignore it. The candidate counter over-counts lines, not rows;
> that is where a next attempt starts. §21.

**Wrapped values.** A PDF that renders a figure inside a narrow box wraps it
like any other text, so the page really does print `$1,268.7` on one line and
`5` on the next. `extract_words()` agrees: **the split is in the file, not in
the reader.** The model is handed `$1,268.7`, answers `5` for the next slot, and
both halves ground perfectly because both halves are genuinely printed. On
`FORM-W2-2023.pdf` this returned **11 wrong values out of 12, every one marked
`high`, while the single correct value was the only one marked `low`** — the
confidence signal exactly inverted. `_fix_cross_page_decimals` was a string-level
patch for one instance of this; the general case needs geometry.

A fragment is fused only when it is on the immediately following line, sits
inside its parent's horizontal span, shares its parent's right edge to within
1pt, and **completes the parent exactly**. `_shortfall` is the whole safety
argument: only three shapes are incomplete —

| parent | missing |
|---|---|
| `14,210.` | a bare decimal point → exactly 2 digits |
| `1,268.7` | one decimal digit → exactly 1 |
| `144,58` | a final comma group of 1–2 digits → the rest, optionally with cents |

**A complete number is never repaired**, so two Balances stacked in a
right-aligned column — identical right edges by construction — cannot be fused
into each other. **A bare integer is never incomplete**: nothing in `18` says it
was cut short, so `18` over `000` stays two numbers. A missed repair is a
visible wrong value; a false repair invents a figure, which is worse.

⚠ **Lines are clustered on the gap between tops, never bucketed on `top / tol`.**
Bucketing splits any line straddling a bucket edge — on the W-2 it broke one
printed line in two, put a fragment two lines below its parent, and lost 4 of
20 repairs.

⚠ **A page needing no repair is returned from `extract_text()` VERBATIM.**
Rebuilding word lists into text is not byte-identical — 30 of the corpus's 77
pages differ in whitespace — and the text is part of the prompt, so rewriting
untouched pages would change what the model is asked and invalidate its cached
answer for nothing. Only pages that genuinely need repair are rebuilt. In the
60-document corpus that is 6 documents, 25 repairs.

**Placement (D6).** Grounding answers "is this value in the document". It cannot
answer "does this value belong in THIS column", because a flattened line has no
columns — which is why a Debit written into the Credit column quoted the same
source line and passed every check at `high`. `column_bands` reads the x-span of
each heading off **the document's own heading line**; `check_placement` passes a
value whose right edge is flush with its column (money columns are right-aligned
and hold to well under a point) or whose span overlaps it (left-aligned text).
Anything else is demoted to `low` and flagged with **the column it actually sits
under**.

The check is **opportunistic on purpose**: a band whose headings the document
does not print gets no bands and no verdict, and a caller passing no
`page_lines` behaves exactly as before. Calling a placement wrong on a guessed
column would demote correct values, which is the failure it exists to prevent.

**A misplaced value is kept, not dropped** — trading a visible wrong cell for an
invisible missing one is not an improvement.

---

## One join rule for a multi-line value (D9)

**A field's value is the document's own words, in reading order, joined by a
single space.** The join used to be whatever the model returned, and it returned
three different things for ONE field on ONE document — `INV-2024-0031`'s Notes
came back truncated at the first line, joined with a literal newline, and joined
with a space, across cached runs; adjacent fields disagreed inside one run. The
words are at known positions, so `canonical_value` re-derives the join instead
of trusting the string.

**Nothing is added and nothing is dropped.** The run of words must spell exactly
what the model claimed, ignoring whitespace; a value matching no run is returned
unchanged, which is what happens to anything derived or renotated (a MICR field,
a reformatted number).

**A value continues onto the next line only inside its own column block.**
Reading order interleaves side-by-side columns — on that invoice, the word after
`Ref:` is the LEFT column's `ABA:`, not this value's own continuation — so the
walk steps over anything outside the run's horizontal span.

**Across a line break, a space only when the seam is not mid-token.** Joining
everything with a space is right within a line and wrong across one: a PDF wraps
`joesmith@ficusbank.com` into two fragments, and gluing those with a space
produced `sarah@ epsilontitle.com` — an address that looks ordinary in a
spreadsheet and bounces when anyone uses it, which is the exact failure class the
text layer exists to remove, reintroduced by its own repair. `_joiner` gives no
space when the fragment ends `@ / - \ _`, when the next begins `@`, or when it
ends `.` and the next starts lowercase (`ficusbank.` + `com`); a `.` before a
capital keeps its space, so `123 Commerce Pl.` + `Somecity` is safe.

**The gutter is measured from the PAGE.** A fixed threshold cannot work —
`INV-2024-0031`'s note columns sit 122 pt apart, the Closing Disclosure's
five-party contact matrix packs its columns 10–26 pt apart, and 24 pt read that
matrix as one continuous line. Per LINE fails too, and instructively: on a row of
one-word cells (five email addresses) *every* gap is a gutter, so the line's own
median gap is one. The page is the right scale, because the ordinary gap between
two words of a phrase is a font property (1.5–2.6 pt on both documents) and most
gaps on a page are of that kind. `gutter_for_page` = `max(6, 4 × median gap)`.

**The in-column reading is tried first.** `_walk` runs twice: once stepping over
same-line words beyond a gutter, once allowing the crossing. That is what lets an
email in the third column of a contact matrix find its own continuation on the
next line instead of swallowing the fourth column's, and it means the merged-
columns flag now fires only when there is no in-column reading at all. A merged
value is still kept, marked `low` and flagged — which half was wanted is not
knowable.

> **A field does not absorb the next line just because one is there.** Whether a
> name field should take its address is a design question and this is the
> answer: no. Absorbing is how one field swallows another's value, and a short
> value is a visible fault where a swallowed one is not. Truncation therefore
> stays a model behaviour rather than being papered over.

---

## Inference reads the page with its columns (I5)

`text_layer.column_text` builds a SECOND rendering of each page with its column
breaks kept, marked `   |   `, and **only inference reads it**.
`doc_text_pages` is untouched: it is what `verify_span` grounds against and what
slot extraction is prompted with, and rewriting it would change every span check
in the project. A page with no break renders byte-identically, and the prompt's
explanatory line is added only when a mark is present, so a document with no
side-by-side blocks is asked exactly what it was asked before.

**A break is a block boundary only when the text on BOTH sides is prose.**
Marking every gutter was tried and **rejected on evidence**: it marked 63% of
the corpus's lines, including the gap between a label and its own amount, and
the live no-template harness fell 96.7% → 95.2% with 10 misfilings where there
had been none. `STMT-2024-01` is the clearest case — marking `Opening Balance |
$184,320.55` as two columns made inference model the summary box as a *table*,
and three fields gold expects went missing. The prose rule marks 34%, and the
harness returns to 96.7% with every per-document accuracy unchanged.

It is worth it because inference is asked to prefix a block's heading onto each
field under it, and a flattened page makes that a guess: `INV-2024-0031` yielded
a field literally named `Payment Instructions Notes`, manufactured from two
headings on one line. ⚠ **It does nothing for I7** — measured: the ENGIE
interleaved account number is identical in both renderings, because that is two
strings stacked VERTICALLY, with no horizontal gap to split.

`inferred_label_provenance` records the line each inferred label was read from
**where there is one** — it requires nothing and renames nothing, because a
label does not have to be the document's word (see "Naming" above). ⚠ It is a
property of (label, DOCUMENT), never of the schema: stored on the schema, batch
reuse handed the second statement the first one's quoted lines. See
DECISION-LOG §19.
