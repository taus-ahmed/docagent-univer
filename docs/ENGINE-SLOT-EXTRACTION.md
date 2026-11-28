# Engine: Slot-Directed Extraction

Moved from CLAUDE.md sections: "Slot-directed extraction", "One file can be many documents", "One region per band (round-2 I1)".

---

## Slot-directed extraction (`slot_extractor.py`)

One Gemini call. Every template cell is an addressed slot; the model fills each
by its address; the answer is written at the address it was requested for.
There is **no matching step afterwards** — which is what removes wrong-cell
placement, silent empty cells, duplicate values, and total-vs-line-item
ambiguity as *representable states*, rather than merely reducing them.

- Field slots are addressed `F1, F2, …` and described by `(section, row_label)`.
- Table rows are answered as one object per document row, keyed by the band's
  column keys. Duplicate headers are disambiguated by column letter, so
  `Current Assets | Amount | Current Liabilities | Amount` does not collapse
  into one key and lose half the sheet.
- A transposed band is answered *identically* — one object per record. Only the
  writer transposes.

**A row is identified by WHICH LINE it was read from, not by what that line
says.** Identity used to be the TEXT of the source span, dropping every later
row that quoted the same words — correct only if the document prints those words
once. Two rows legitimately quoting one line is ordinary (a group header, a
repeated column heading, a document that prints a line twice) and *structural*
in the case this product exists for: five merged invoices repeat 9 lines and
make 33 rows deletable; five payslips, 11 and 43 (`Description Amount` ×10).
Linear in the number of documents in the file.

Each row now claims one **occurrence** of its source line
(`text_layer.source_occurrences`, exact line match preferred over a fragment
match, multi-line quotes matched on their first line). A row that can claim a
free occurrence is real, however many others quote the same text. Only a row
claiming a line every copy of which is already spoken for is a duplicate —
which *is* the fabricated-row case, stated precisely instead of approximately.
Without geometry (the image path, callers passing no `page_lines`) identity
falls back to the source **plus the row's own values**, so two different rows on
one quoted line still both survive; that fallback cannot catch a hallucinated
variant of a real row, which is why `page_lines` is worth threading through.

**A dropped row is visible.** It appeared only in `validation_notes` — not
flagged, not in `needs_review`, not in the confidence map, invisible in the app
and in the export. It now raises a `flagged_fields` entry **carrying the row's
own content**, sets `needs_review`, and increments
`validation.dropped_row_count`. A silent deletion is worse than a duplicate row,
because nothing tells the reader to go and look. It is deliberately *not* put in
the export: the export is the file the client works in, and a row the engine
believes is fabricated does not belong in it.

**Grounding is mandatory.** Every filled slot returns `{value, source, page}`.
`verify_span` checks the verbatim `source` against document text read with
pdfplumber *independently of the model*, then checks the value sits inside its
own span. Text must be contained in the span. **A number must equal a whole
printed number** (`printed_numbers`), differing only in notation: whitespace,
currency symbol, thousands separators, parentheses as minus. `0.04` does not
ground against `$0.04116`. Numbers the text layer splits into several words
(`19,6` + `94`) are rejoined only when the left piece is visibly incomplete, so a
complete number never absorbs the next column (DECISION-LOG §15).
Ungrounded ⇒ the value is kept, marked **low**, and flagged — never presented as
fact. Table rows carry a **row-level** span, which grounds every cell in the row
and additionally catches fabricated and duplicated rows (`seen_sources` dedup).

**Grounding proves a string is on the page, not that it answers the slot.** A
field the document leaves blank, answered with a real neighbouring value (a
supplier's email for the customer's, a `Fed. I.D.` for a customer tax ID),
grounds perfectly and is written at `high`, unflagged. That this rarely happens
is the model declining to do it, not a check — see "Measured limits".

**The confidence vocabulary is six words, defined once in
`app/core/confidence.py`** — read that docstring before touching any of them
(`derived` was added in Run T: a total the page does not print, equal to the
sum of a column of the rows it totals, `field_provenance.derived`):

| level | claim |
|---|---|
| `high` | grounded **and** the USER authored the slot's label. Templated only. |
| `grounded` | grounded, but the MODEL named the slot, so nothing independent says the value *belongs* there. The most no-template extraction can honestly claim. |
| `unverified` | no text layer existed to check any span against (image upload, scanned PDF). Not a middling measurement — no measurement. |
| `low` | checked and failed. |
| `edited` | a human typed it in the results grid. |
| `derived` | not printed; the model's total equals the sum of a column of its rows, checked by arithmetic. Not low, not confident. |

`high` and `grounded` are both "confident" (`CONFIDENT_LEVELS`) for the review
gate and the admin stat — **test membership in that tuple, never `== "high"`** —
and are never merged for display. The UI and both Excel exporters spell the
claim out ("Verbatim from the document"); `ResultsGrid.tsx` mirrors the map.

`confidence_for` returns **high** only when grounded **and** `_single_datum`
passes — one piece of information per cell; an email or phone number in a cell
that did not ask for one, or a `|`, demotes to low — **and** `prose_in_a_scalar`
does not fire.

**A scalar label holding a scalar wrapped in prose (I11).** `Contract End Date`
= `the last day of October 2020` is a sentence, and wrong besides: the bill says
the agreement expires on the meter read date *following* that day. Demoted and
flagged, **never blanked** — the strict reading ("a parsed value or nothing")
blanks 24 of the 849 scalar values the corpus writes, **19 of them legitimate
date ranges** (`Pay Period` = `April 1–30, 2024`), which is DECISION-LOG §2's
trade arrived at from the other direction. Three conditions, all required:
the label implies a scalar (a label naming prose beats every other word in it,
so `Charge Description` is a description); the value **contains** a token of
that kind (so "no date at all" never fires — that is where a band's label column
lives, 103 cells on gold); and the residue is a **closed-class** English word
that is not one of the kind's own range connectors (so `Common Stock (100 shares
@ $1,000 par)` survives and `Aug 12, 2020 to Sep 11, 2020` survives).

⚠ **It fires ZERO times across every recorded answer** — 1,138 scalar-implying
cells, both harness modes unmoved. The one instance the corpus holds is already
caught one gate earlier by D9's `matches_loosely` (the value straddles a line
break, so `confidence_for` is never reached for it). The rule's justification is
structural, not measured: D9's gate keys on word **adjacency**, a property of
the page's layout, and a prose fragment printed on ONE line grounds and reaches
`high`. `tests/test_i11_scalar_prose.py` demonstrates that on a real line of the
real bill. ⚠ **The word lists are English, so the rule is SILENT on a
non-English document** — a gap, not a safeguard, and pinned by a test.

> A stricter span rule (the value must be the whole span, or set off in it by a
> delimiter) was tried and **rejected on evidence**: it demoted 250 correct
> cells to reach 98.4% precision, worse than the 99.5% without it, because a
> correct value read off a line is structurally identical to one truncated at a
> line break. See the NOTE in `slot_extractor.py` and decision-log §2. Do not
> re-add it.

Document-level gates: more than **30%** low-confidence cells ⇒ the whole
document is flagged for review rather than handing the user a wall of per-cell
warnings; scanned/image input or `<50` chars of text ⇒ all confidences floored
to medium with an explanatory note.

---

## One file can be many documents (`engine/doc_boundaries.py`)

One file was one document, unconditionally. Three invoices merged into one PDF
gave **13 field slots where 3 × 13 were needed** — a single slot addressed
"Invoice Number" against three distinct invoice numbers — and the two the model
did not answer for were lost with no error, no flag and no note. That is the
product's own core use case.

`run_extraction` splits the file and runs the ordinary pipeline once per
document. **Slot addressing is unchanged**: each document gets the full slot
set, its own grounding, its own confidence and its own result, and the Excel
writer already stacks a list of results. Cost scales linearly, which is honest —
twenty invoices is twenty documents of work.

**A repeated title means "a new document" in a concatenation and "a
continuation" in a form, and it is the same observation in both.** Treating it
as sufficient cut a six-page Closing Disclosure in two and lost its entire
Contact Information page — five parties by nine rows — because the second block
was asked for the first page's slots. Signals are now ranked:

| | signal | role |
|---|---|---|
| suggests | **repeated title** — within a run of same-type pages, that run's first line, or a line on two CONSECUTIVE pages | a candidate, never a verdict |
| suggests | **type change** — a page classifying differently from the last page that classified at all | a candidate since round-2 I1. It used to decide alone and cut the ENGIE bill (`tests/test_pdfs/round2/SampleBill.pdf`) in two at a glossary page reading as `tax_form`. The accepted cost: an invoice and the cheque paying it share the PO both quote and stay one document |
| corroborates | **the reference changes** — required for EVERY candidate | recurrence means CONTINUATION. A CD repeats `Loan ID # 123456789` on every page; twenty invoices carry twenty numbers. The old rule had this backwards |
| vetoes | **"page 3 of 5" after "page 2 of 5"** | per RUN, so a stack of forms still splits. Load-bearing on the real CD, whose page 4 reads as a bank statement and page 6 as a tax form |
| vetoes | **a bare "Page n" on the run's n-th page** | ENGIE page 4 prints `Page 4`; its only reference is the overprinted account number, which shares nothing with pages 1–3 and would otherwise corroborate |
| overrides | **"page 1 of N" after a later page** | the one boundary allowed on no other evidence — two copies of one form share every reference |

Measured (2026-09-13, read with the pipeline's own `read_page`): **0 false
positives across all 69 PDFs in `tests/test_pdfs/` including `round2/`** — the
old "0 of 60" claim was false on `round2/SampleBill.pdf`, the only file whose
decision changed — and **13 of 14 merged sets split at exactly the right
pages**. The fourteenth, `INV-2024-0031 + CHQ-001847 + …`, keeps invoice and
cheque together (shared `PO-2024-0018`) and is pinned as the cost in
`test_doc_boundaries.py`.

Three details each fix a real miss:
- **Adjacency** is what tells a title from a repeated footer. Two income
  statements give `[title, "Prepared by…", title, "Prepared by…"]` and *both*
  lines repeat; only the title opens its segment and neither is adjacent to
  itself.
- **Anchoring per segment**, not to page 0, finds two receipts in the middle of
  a mixed batch — they classify as `None`, so the type never changes.
- **The type is compared to the last KNOWN type**, because a continuation page
  often classifies as nothing and letting that erase the segment's type hid the
  next document's start entirely.
- A candidate whose document would be **page furniture is folded into the one
  above** rather than abandoning the whole split.

⚠ **The costs are asymmetric the other way round from what was first assumed.**
Over-splitting loses everything on the split pages *silently*, because the slots
asked for belong to a different page. Under-splitting returns one document where
there were several, which is visible. The rule now under-splits by construction,
and the case it gives up is recorded: **a concatenation whose documents carry no
readable reference is treated as one document.** Falling back to the title rule
there was considered and rejected — it reintroduces guessing exactly where there
is least information to justify it.

**Undecided is SAID, not merged (Part 3.3).** `find_starts(..., report={})`
returns `uncertain`: candidates nothing vetoed and nothing could decide — a
repeated title or a page after a **blank separator page** (a new candidate
signal) carrying no reference to compare; a page of another KIND under the
same reference (an estimate, the cheque paying it and the release, one claim
number — and the invoice + cheque sharing `PO-2024-0018` above); the title
reopening under the same reference (two months of one account). The file stays
ONE record and every value carries `possible_multiple_documents`, with
`validation.possible_multiple_documents.undecided_boundaries` (the pages).
⚠ **A keyword type change ALONE never raises it** — it flagged all five gold
income statements (page 2 is small print reading as `audit_report`); with that
excluded, 0 of 25 multi-page corpus files are flagged. `Label: 000123456789`
(a colon after the label) is now a reference. Since Part 3.2
`classify_by_hints` matches hints as WHOLE words (`tin` is not in
"continued"), which changed 32 of 185 corpus page types, none of them a split.
Fixtures: `tests/fixtures/make_multidoc_fixtures.py`.

---

## One region per band (round-2 I1)

A band describes a shape, and **nothing ever chose which region of the document
it was bound to**. The prompt asks for "one object per row present in the
document" over every page and every returned row was kept, so Berkshire's
page-1 earnings table and page-2 operating-earnings table — identical headings
— came back as one sixteen-row table. The same-page cases that came out right
did so because of how the model read the page, not because of a check.

`slot_extractor.select_region` runs after the answer, before rows claim their
lines. **A region is a page.** A row's page is the page of the line its source
was read from (`text_layer.line_page`), falling back to the page the model
claimed, mapped from prompt numbering to file numbering. The kept region is the
page the model's answer **begins** on; every row from another page is left out.

- **Never across a page — unless the DOCUMENT says the table continues
  (Part 3.5).** `continued_pages`: the next page is numbered as the next of
  the same run (`Page 2 of 5` after `Page 1 of 5`) **and** reprints the band's
  heading line. Both, because headings alone are what the Berkshire tables
  share and numbering alone says nothing about which table a page holds. A
  short table is visible; a merged lookalike is not. Costs still measured on
  gold (which prints no page numbering): `BS-2024-Q1` equity loses 2 rows,
  `PAYSLIP-EMP-0007-APR2024` deductions 1.
- **Never silent.** A `{table}[regions]` flag naming the count and pages, one
  `{table}[not bound]` flag per row carrying its content, `needs_review`, and
  `validation.regions` / `validation.unbound_row_count`.
- **No geometry, no verdict** — a row with no stamped line and no mappable page
  is never left out.

**Pages are stamped on the word at read time** (`read_page` → `stamp_page`), as
the FILE page, because page lists get sliced (`selected_pages`, document
splits) and an index into a slice names the wrong page in a warning. The stamp
is geometry only; the text, and so every cached answer, is unchanged. Any
positional check that must not reach across a page — record spans, wrapped
values, overprints — should use `line_page` rather than re-deriving it.

The evidence is `tests/test_round2_I1.py`, run on the round-2 PDFs: Berkshire
replays a **recorded live answer** (`tests/fixtures/round2_raw/`, captured by
`python -m tests.harness.round2 --run … --mode record`). Every live evidence
run stores its raw response there and in `tests/llm_cache/`. The round-2
templates in `tests/fixtures/round2_templates/` are **reconstructions**.
