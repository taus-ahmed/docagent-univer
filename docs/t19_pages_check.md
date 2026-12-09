# RUN T19 phase 1 - pages not ticked are not read (measurements)

Written by `tools/t19_pages_check.py` (`ocr` = rule 8, `live` = rule 9 of docs/RUN_T19_PROMPT.md). Each run appends a section.

## Live check (mobile_vendor_list_8pg.pdf, 8 pages, pages 1, 2, 5 selected, no template, 2026-12-09 00:30)
Model calls: 2 (cache 2 live, $0.0348 spent on this check; the ledger docs/t19_gemini_ledger.csv names the model the API reported).

| call | pages whose own figures are in the prompt | unselected pages' figures in the prompt |
|---|---|---|
| 1 | 1, 2, 5 | none |
| 2 | 1, 2, 5 | none |

Records: 1, 1 succeeded
Result says: selected_pages=[1, 2, 5], pages_not_selected=[3, 4, 6, 7, 8], file_page_count=8; pages named by values: [1, 2, 5]

| download | pages whose own words are on the sheets | unselected pages' words on the sheets | Layout check line |
|---|---|---|---|
| notemplate | 1, 2, 5 | none |  |
| regular | 1, 2, 5 | none | Pages 3, 4, 6, 7, 8 of 8 were not selected and were not read. |
| as_printed | 1, 2, 5 | none | Pages 3, 4, 6, 7, 8 of 8 were not selected and were not read. |

## OCR of a scan with pages selected (long_scan_25pg.pdf, 2026-12-09 00:32)
OCR in-process (`SCAN_PROCESS=false`) so one process's peak memory is the whole of it; `preprocess_file` (the engine's read) then `perception_store.read` (the stored words), fresh process each.

| pages | read | OCR'd | stored pages | seconds | engine s | peak MB | added MB |
|---|---|---|---|---|---|---|---|
| all 26 | 26 | 26 | 26 | 270.4 | 208.8 | 634 | 577 |
| 1, 2, 3 | 3 | 3 | 3 | 30.1 | 23.3 | 580 | 523 |

Selected 3 of 26 pages (0.12): time 0.11 of all pages, memory added 0.91 of all pages.
