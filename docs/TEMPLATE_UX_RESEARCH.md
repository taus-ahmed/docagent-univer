# How a person says "this is a table": research and decision

## What others do (public help pages, December 2026)
- **Azure Document Intelligence** asks one question first: do the rows vary from document to
  document ("dynamic", name the columns) or is the number of rows fixed (name columns and rows)?
  Users' questions on its forum are mostly about this choice and about rows that merge.
- **Rossum** has "line items": a table is a section whose columns are ordinary fields. On a
  document it SUGGESTS a grid the user then adjusts.
- **Nanonets** detects tables by itself; "Add table header" exists for the ones it misses. The
  typed heading becomes the exported column name.
- **Docsumo** asks for a field of type Table and its column names; a "table suggestion" offers one.
- **Docparser** has the user drag column dividers: precise, and bound to one layout.
- **LlamaExtract / Google** use nested schemas: exact, and not for accountants.

Common to the ones people like: detection proposes, the person confirms; columns are named by
their printed heading; nothing is called a "region" or an "orientation".

## What we had
A green border and dot on every cell the ENGINE would fill, with no explanation; a blue
shading on tables the USER declared with "Table down" / "Table across". Two colours, two
authors, no legend. And a table typed as A, C, E, or two side by side, was not a table at all.

## Decision
| Was | Now | Why |
|---|---|---|
| green border + dot, per cell | pale green cell with the words "fills in" on hover, and a legend that is always visible | one colour, one meaning: "DocAgent will write here" |
| blue shading, only if declared | blue heading row + "new row for each record" tag, whether the user said so or the engine saw it | to the user a table is a table; who noticed it is our business |
| nothing | grey italic: an example row | teaches the format, is never data |
| "Table down" / "Table across" | a card: "This looks like a table with columns Date, Description, Amount. A new row is added for every record. **Looks right** / **Not a table**", and one menu "Make this a table" with "records go down" (normal) or "records go across" (advanced) | the usual case needs no click; the unusual one is a plain choice |
| "declared table", "slot", "band", "region" | "table", "cell to fill", "heading" | accountants' words |

Rules behind the card (one implementation, on the server: `engine/table_suggest.py`):
- headings next to each other with empty rows below: a table (as before);
- headings with blank columns between (A, C, E): **one** table, unless other rows are laid out
  the same way, which is a form; unsure = the question is asked, not guessed;
- two groups of headings on one row, nothing below: **two** tables side by side;
- "Not a table" is remembered (`notTables`); "Looks right" is stored like a declared table.
- A template saved before this change carries no `readTables` mark and is read exactly as before.

Colours are never the only signal: each has a word in the legend, a tag or a tooltip, and the
contrast of text on them is over 4.5:1.

## Rejected
- **Drawing on a PDF** (Docparser, Azure): binds the template to one layout; ours reads any.
- **A modal wizard on every save**: the sure cases would be nagged about.
- **Turning detection off and requiring declarations**: 19 production templates declare nothing.
- **A spreadsheet library** for the editor: a rewrite with its own bugs, a week before a pilot.
- **Row/column insert and delete**: not added; it needs every stored coordinate shifted in the
  same change (docs/TEMPLATE-SHAPE-FUTURE-WORK.md) and no flow here needs it.

Sources: those of docs/TEMPLATE_IMPORT_RESEARCH.md, plus
[Azure fixed and dynamic tables](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/supervised-table-tags) and
[Docsumo table suggestion](https://support.docsumo.com/docs/auto-extract-table-data-with-docsumos-table-suggestion).
