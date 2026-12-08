# Layout bake-off (run T16, phase 7)

Set: the 41 blind-dev documents (24 text, 17 scans; 3,392 values), Organized sheet, same scorer.
The rule: adopt a candidate for a shape only if it beats A by 5 points there, adds no garbage, and
takes at most twice A's time on text pages.

| Candidate | All | Text pages | Scans | Garbage | Seconds/page (text) | Cost, 41 documents |
|---|---|---|---|---|---|---|
| **A rules only (today)** | **99.9%** | **100.0%** | **99.8%** | 1 | **0.2** | 0 |
| B model plans every page, rules check it | 99.9% | 100.0% | 99.8% | 1 | 4.6 * | USD 0.13 |
| D rules first, model only if the rules fail | 99.9% | 100.0% | 99.8% | 1 | 3.2 * | USD 0.03 |
| C1 Docling 2.156 (CPU) | 96.9% | 98.4% | 94.5% | 13 | 6.2 | 0 |
| C2 img2table 2.0 | not run on scans | 97.4% | - | 0 | 0.5 | 0 |

\* measured while the test suite ran: too slow by some factor. Not re-timed, as it decides nothing.

"100.0%" here: 2,092 of 2,093 values, rounded. Values are checked for their row, not their column.

## Decision: keep A for every shape
A's lowest shape is 99.2% (S5, S8), so nothing can be 5 points better on this set. No setting was
added and no default changed. For phase 9 this leaves one configuration to run on the sealed set.

## What each one showed
- **B and D** reach the same values. D is what `STRUCTURE_PLANS_AT_EXTRACTION` already does (a page
  whose rules-made plan passes its own checks is not sent): 11 calls in D, 52 more in B. Leave it off.
- **Docling** installs with pip on CPU (3 minutes), and fetches its models from the internet on first
  use. It is good on plain tables (S3, S6: 99.7-100%) and weak on forms (S1 71%), S5 and S8 (76%).
  It gives no bold and leaves numbers and dates as text: our own small adapter typed them, which is
  why its sheets count 419 dates as text. A thicker adapter would lift that, not the missing values.
- **img2table** finds tables only. Its score is for the tables alone, so fields outside tables count as
  missing. With every line of the page added under the tables it reaches 99.8%, but that sheet holds
  every value twice, so it is not a result. It clashes with our OpenCV package in one install.

Sources: [Docling options](https://docling-project.github.io/docling/usage/advanced_options),
[Docling models](https://docling-project.github.io/docling/usage/model_catalog),
[img2table](https://github.com/xavctn/img2table).
Reproduce (PowerShell): `backend\.venv\Scripts\python.exe tools\blindset\run.py --tag b --plans always --split dev --paths layout`

# T17

Set: the 39 development documents of blind set v2 that have layout downloads (27 digital, 12 scans; 3,001 values),
Organized sheet, same scorer. Docling's models were on this machine from T16.

| Candidate | All | Digital | Scans | Wrong, not flagged | Seconds/page (all) | USD per 100 pages |
|---|---|---|---|---|---|---|
| **A rules only (today)** | **99.5%** | **99.9%** | **98.0%** | **1** (a repeated heading) | **3.4** (digital 0.5) | 0 |
| C1 Docling 2.156 (CPU, small adapter) | 89.3% | 90.7% | 83.7% | 30 | 11.5 (digital 8.7) | 0 |
| B model plans every page | **not measured** | | | | | |
| D rules first, model if they fail | **not measured** | | | | | |

B and D need live calls; the Gemini credit ran out (HTTP 402) before phase 5.

Docling by shape: S1 76.7, S2 71.8, S3 100, S4 98.5, S5 81.6, S6 95.3, S7 100, S8 scans 83.7, other 99.0, real forms 96.0.
It is 5 points better than the rules on no shape.

The rules scored 92.3% on this set before the fixes of phase 5, and were then fixed on it. So 99.5% says
"no known fault left here", not "99.5% on a client's documents". The sealed half (scorecard) says more.

**Decision: keep A for every shape.** Nothing was adopted.
