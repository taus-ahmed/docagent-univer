# ADR: how the layout engine finds table structure (RUN T7, Stage 1)

Status: decided, 2026-11-29. Owner of the decision: the run; to be confirmed by the owner.

## Decision

1. **Text PDFs: the geometry we already have, plus drawn boxes.** Words, lines and
   column analysis from `perception.py` / `structure_geometry.py` (deterministic, no
   model), extended by the **PageModel boxes** (`engine/page_model.py`): filled
   rectangles (cells, header fills, bars) and cells rebuilt from the ruling with
   **pdfplumber's own lattice functions** (`pdfplumber.table.merge_edges`,
   `edges_to_intersections`, `intersections_to_cells` - MIT, already a dependency).
2. **Scans: Pillow-only line finding** (`engine/scan_lines.py`): long dark pixel runs
   per row and per column (a bytes regex per row), thin bands joined, thick bands
   treated as fills; the lines feed the SAME `page_model.ruled_cells`. OCR words stay
   Tesseract through the existing reader seam (unchanged).
3. **No new dependency.** No OpenCV, no numpy, no Camelot, no img2table, no PyMuPDF,
   no Table Transformer.

## What was measured (this machine, the local corpus; no model calls)

| method | keyed heading lines put in their own cells (13 answer keys, 21 heading lines with >= 2 headings) | time |
|---|---|---|
| pdfplumber `find_tables` lines strategy (lattice) | 8 / 21 | 6.1 s |
| pdfplumber `find_tables` text strategy (stream) | 2 / 21 | 3.4 s |
| PageModel boxes alone | 8 / 21 | (read with perception) |
| existing geometry (structure engine; `tools/position_check.py`) | right heading for 99.3 % (dev) / 88.9 % (heldout) of 2,224 keyed values | ~1 min for 13 docs |

`tools/t7_tech_spike.py tables` prints the line-by-line result. Lattice and boxes fail on
every borderless table (bank statements, the fixed-width vendor report, the neobank
list) - which is most of the corpus - and stream splits on every space in multi-word
headings. Neither replaces the geometry; boxes ADD the drawn cells the geometry cannot
see (merged headings like UNM's `Leave Type` over 5 columns).

PageModel counts (`tools/t7_tech_spike.py counts`, all 140 corpus documents, 299 pages
read without OCR): 72,521 words; 9,138 boxes (3,893 filled, 5,245 ruled); 212 pages draw
at least one box. Per file: `local_docs/t7/pagemodel_counts.json`.

Scan line finding (`scan_lines.find`) on the Salt Lake pay stub page 2 (job 186's scan,
3301 x 2550 px at 300 dpi): 43 horizontal and 19 vertical lines, 21 closed cells, 0.39 s;
it separates the side-by-side sections (HOURS AND EARNINGS | TAXES, BEFORE-TAX |
AFTER-TAX | EMPLOYER PAID) and ignores the yellow highlight boxes (light colour) and the
red/blue ellipses drawn over the page (curves, not straight runs).

## Options not taken, and why

| option | licence (as known; NOT re-checked online in this run) | size | why not |
|---|---|---|---|
| PyMuPDF `find_tables` | AGPL-3.0 (or commercial) | ~20 MB wheel | licence is not permissive; would make the service's source distributable |
| Camelot (lattice/stream) | MIT | needs OpenCV + Ghostscript | its lattice is the same idea as pdfplumber's (already here); stream measured above as pdfplumber's text strategy does the same job worse than the geometry |
| img2table | MIT | OpenCV + polars + numpy, ~100 MB | its ruled-line step is what `scan_lines.py` does with Pillow in 0.4 s; its borderless step is weaker than the existing alley/column analysis on these documents |
| OpenCV morphology | Apache-2.0 | ~40-60 MB (headless) + numpy | the same morphology in Pillow + bytes regex is fast enough (0.4 s / page at 300 dpi) |
| Table Transformer (DETR) | MIT code; weights ~110 MB | + PyTorch CPU ~700 MB | GPU-sized cost for a CPU Railway image, non-deterministic across versions, and the corpus is dominated by borderless text-layer tables the geometry already reads; not worth it |

Web access was not used to re-read the licences or docs in this run; the table states
what the run knew. Check before adopting any of them later.

## Consequences

- Determinism: every step is code over the page; the same file gives the same layout.
- Stored perceptions older than version 6 have no `boxes`; `page_model.boxes_of`
  rebuilds the ruled cells from their stored `edges` (fills are then unknown and the
  As Printed Layout check says so). A job is re-read for fills only when re-uploaded.
- The model plan stays a hint checked against geometry (unchanged).
