# Engine: MICR Parsing

Moved from CLAUDE.md `### The MICR band is parsed, not prompted` section.

A cheque's routing and account numbers are printed only inside the MICR band,
so the model returned it whole — asked for a routing number it answered
`A021000021A C7743882201C 001847D`. The band is E-13B, with a sentinel
delimiting each field, so it is parsed: both the real glyphs (`⑆ ⑇ ⑈ ⑉`) and
the ASCII stand-ins different font vendors emit. Slot extraction fills only
slots the model left **empty**, so a real answer is never overwritten, and the
routing number is checked against the **ABA checksum** before use — nine digits
in the transit position that fail it are not reported. `Account Holder` is a
person and is deliberately not matched. `CHQ-001847`: 45.5% → **100%**.

**The cell's LABEL decides what a digit run is.** `NMLS ID 222222` exported as
`222222.0`: six digits, no leading zero, so no rule about the *shape* of the
digits could save it — 222222 is a perfectly ordinary number. The column is
headed `NMLS ID`, and that is evidence the value does not carry.
`labels_an_identifier` matches identifier words (`id`, `no`, `number`, `#`,
`code`, `ref`, `nmls`, `ein`, `ssn`, `routing`, `account`, `licence`, `policy`,
`zip`, `phone`, …) as whole words, so `Paid` does not contain `id`.

⚠ **Quantity words WIN over identifier words**, because the overlap is real and
always resolves the same way: `Account Balance` and `Invoice Total` are money,
`Account No` and `Invoice Number` are not. A rule that turns quantities into text
is the mirror-image failure and breaks every sum in the sheet — a `Qty` of 40
stays a number.

**What it still costs:** a 6–8 digit identifier in a cell whose label says
nothing is read as a number. The label is the only evidence there is, and
without it `222222` is just a number. Leading zeros and runs of 9+ digits are
still caught by shape alone.

⚠ **Identifiers are not quantities.** `coerce_cell_value` numified any bare
digit run, so extraction held `"021000021"` and the exported cell held
`21000021` — the leading zero gone and the routing number wrong in the
customer's file. A bare digit run with a leading zero, or longer than any
amount written without separators, stays **text**. Money keeps its notation
(symbol, separators, decimal, accounting parentheses); a bare count like a Qty
of 40 is still a number. Caught only by the export-vs-extraction check.
