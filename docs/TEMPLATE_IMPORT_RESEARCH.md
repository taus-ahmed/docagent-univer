# Starting a template from an existing file: what others do, what we do

Searched December 2026 (public help pages; nothing was signed into). Where a product is
not described, the search found nothing reliable about it: **not found**, not "they cannot".

| Product | How a user starts | From the client's own Excel? |
|---|---|---|
| Rossum | regional ready-made schemas, then a field editor (values, multi-values, line-item tables); a table can be copied in the JSON | not found |
| Docsumo | pick a document type, "Edit fields", add a field of type Table and name its columns; or a prompt with a column list | not found |
| Nanonets | upload samples; tables are detected; a missed one is drawn and its headings typed | not found |
| Docparser | draw column dividers on a sample PDF ("Table Data", "Smart Tables") | not found |
| LlamaExtract | generates a schema from a sample file, a sentence, or both; the docs say to check and edit it | no (JSON schema) |
| Azure Document Intelligence | label at least five samples; a table is "dynamic" (rows vary) or "fixed" | no |
| Google Document AI | schema of fields, up to three levels deep | no |
| Reducto, AWS Textract | not found in the pages read | not found |

Generic tools (Acrobat, Power Query) export PDF data to a NEW sheet; their forums answer "fill
my existing formatted workbook" with "paste values yourself". Filling the client's own workbook
is therefore worth doing well: nothing found here does it out of the box.

## Decisions
1. **.xlsx is the main door.** Read with openpyxl. Two readings: the cell values and formulas.
2. **.xlsm is accepted as a sheet**; macros are never read, kept or run, and the screen says so.
3. **.csv** becomes a header-only template (its first row); more rows are examples.
4. **.xls, .xlsb, .ods, Numbers: refused in plain words** ("open it in Excel and save as .xlsx").
   No safe converter exists in the image and a C parser for old binary files is attack surface.
5. **A sample document** (PDF or picture) goes through the existing no-template inference and
   PROPOSES a template. `.docx` is refused with "save as PDF": python-docx reads text without
   page layout, so a PDF gives a better template.
6. **A proposal is always shown before saving**, as every product above learned to do; each
   finding has "this is wrong".
7. **Strong signals first**: Excel Table objects and AutoFilter are the author saying "table".
   Then heading style, example rows, number formats, total rows, borders.
8. **Example rows are never data.** A row under a heading that holds typed values is shown as an
   example, stored apart, and left out of the output.
9. **Formulas stay formulas.** A formula cell is never filled by the reader; in a table the row
   formula is repeated for every record, and a total's range grows with the rows.
10. **Refused for safety**: files that are not the type they claim, over 5 MB, over 60 MB unpacked
    or with an absurd compression ratio, over 20 sheets or 20,000 used cells, formulas that reach
    outside the file (other workbooks, web, DDE). The last are dropped and named, not run.

Rejected: converting through LibreOffice (500 MB of image and a document parser running on
client files); storing the original .xlsx and filling it in place (openpyxl drops charts, images
and some formatting on save without saying so; a stored file also breaks "the grid is the truth").

Sources: [Rossum schema editor](https://knowledge-base.rossum.ai/docs/extraction-schema-editor-in-rossum),
[Docsumo prompts for tables](https://support.docsumo.com/docs/custom-table-extraction-using-prompts),
[Docsumo table grid](https://support.docsumo.com/docs/table-grid),
[Nanonets tables](https://docs.nanonets.com/docs/table-annotation),
[Docparser tables](https://help.docparser.com/hc/en-us/articles/16254864913044-How-can-I-extract-table-rows-from-a-document),
[LlamaExtract schema from a sample](https://developers.llamaindex.ai/llamaparse/extract/examples/auto_generate_schema_for_extraction/),
[Azure table labels](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/train/custom-labels),
[Google custom extractor](https://docs.cloud.google.com/document-ai/docs/ce-with-genai).
