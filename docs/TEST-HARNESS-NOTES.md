# Test Harness Notes

Moved from CLAUDE.md `### Tests` section.

`tests/gold/hand_drawn/` holds five templates saved the way the EDITOR saves
them — only cells a person typed, no styling and no markers. The nine in
`tests/gold/templates/` came from the old `extractTarget` tool, which
materialised an explicit empty cell for every slot, and both fixtures in
`tests/fixtures/prod_templates/` work because someone dragged a border over the
value column (`bank_statement_101`: 29 explicit-empty cells, all 29 styled). So
the committed corpus satisfied a precondition the editor never satisfies, and
the harness could read 98.5% while everything drawn by hand scored zero slots.
Score across R1–R3: 4/15 → 11/15 → 13/15 → **15/15**.

`tests/fixtures/scenarios/` holds six SCENARIO fixtures — the shapes the gold
corpus cannot see: grouped rows in one band, wrapped cell values, selection
markers printed in the text, a selection state absent from the text, no-invention
against semantic matching in one document, and several documents in one file.
They are scored by `tests/harness/scenarios.py` and asserted by
`tests/test_scenarios.py`, and are **deliberately not wired into the main
harness** — folding them into the gold set would move the headline accuracy
number and make it incomparable with every figure recorded before, while mixing
"how well does it do the things it does" with "does it do these things at all".

`tests/test_protected_behaviours.py` pins the nine behaviours the defect
analysis lists as already correct, written against the CONTRACT AS IT NOW IS
rather than as observed — pinning the old behaviour would have frozen two
defects in place.

`tests/test_i8_witness.py` pins a REJECTED rule (DECISION-LOG §22). The
label-witness gate — a value is trustworthy only if the document prints the
slot's own label near the quote — flags 33 of 115 gold field slots, 28
`correct` and 5 `near` and none defective, because a document's own word for a
field is routinely a synonym, an abbreviation, a heading above the block, or
absent. It is the first rule anyone re-reading round 2's I8 will reach for, so
the measurement is committed rather than the conclusion. The counts are a
measurement and are ALLOWED to fail: if one moves, re-run
`python -m tests.harness.witness` and update §22 and the test together.

`pytest.ini` deselects `-m live` by default. `-m known_bug` marks a reproduction of an
unfixed bug; those are additionally `xfail(strict=True)`, so the default suite
stays green AND the marker cannot go stale — the day the fix lands, the
unexpected pass is reported as a FAILURE and forces the marker off. Two are
open: the `selection_no_marker_in_text` scenario and round 2's absent-field
answer (`test_round2_I1.py::TestRun9AbsentFieldsStayEmpty`). The combined /
per-file exports' missing table rows (DECISION-LOG §17b) were fixed in Run C
(§26) and their marker came off. The old
`tests/test_extraction.py` (live server, zero asserts) was **deleted**; do not
resurrect it. See `tests/README.md`.
