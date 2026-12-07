# Run T16: report for the owner

Branch `t16/engine-templates`. Nothing was pushed, merged or deployed. Gemini: USD 1.63 of 5.00.

## The main result
Accuracy on 34 documents kept aside until the end and read once. Expect numbers like the bold ones on new documents.

| Download | Before | **After** | After fixing what that run showed (not a fair test) |
|---|---|---|---|
| With a template | 46.7% | **72.3%** (78.9% without a counting fault of ours) | 99.7% |
| Without a template | 65.3% | **91.5%** | 99.3% |
| Organized | 83.8% | **92.4%** | 94.4% |
| As Printed | 82.4% | **94.3%** | 94.3% |

On the 41 documents we worked on, all four are 99.5-99.9%. The gap shows we fitted those documents better
than new ones. All 75 are built documents: **no real client document was measured.**
Details: docs/t16_scorecard_final.md.

**Not met: "a wrong value is never silent".** Still wrong and unmarked: 1 value with a template (a boxed tax
form), 5 in Organized, 5 in As Printed (34 documents). Organized had 49 and As Printed 47 before.

## What changed
| Phase | Commit | What | Deploy alone? |
|---|---|---|---|
| 0-1 | 504f971, 73a2537 | Test tools, blind set, pre-check tool | Yes: app behaviour unchanged |
| 2 | 49dbb1d | Scans read by two readers; doubt is flagged in plain words | Yes; new pip packages |
| 3-5 | c1ba630 | Template reading; upload your own Excel; new template editor | Needs 2. Backend first, then frontend |
| 6 | 271ecde | Organized and As Printed: bold, checkboxes, columns, fewer flags | **No: it has a crash that 9 fixes** |
| 7-8 | 44b5c04 | Layout comparison (kept ours); application review | With 6 and 9 |
| 9 | the commit with this report | Fixes from the sealed run, final numbers | With 6 |

Simplest and safest: deploy everything together, staging first.

## Tests
- Backend: 384 files. The last full run had one failure: a test that depended on which file finished first.
  Fixed, then passed 3 of 3; the full suite was not run again after that (only the test changed). Flaky under
  load: `test_t10_stage2_speed`, `test_q10_spacing_and_money`.
- Ten labelled documents (the old accuracy check): 98.7% with a template, as before; 0 invented values.
- Frontend: type-check clean, 113 unit tests. Browser: 14 of 14, on a test server started before phase 6.

## Not measured
- Real client documents; live seconds per page after T16; the Docker image (not built here: expect about +240 MB; build time unknown).
- `npm run lint`: the project has no ESLint setup. Tesseract's "best" model: not tried.
- On scans a ticked box is often not seen; the option is then written with no state.

## Shapes under 90% in the sealed run
Template: S2 statements 69.5% and S5 64.9% (both our counting fault; really 100% and 99.5%), S6 long lists 66.4%.
No template: S6 86.8%. Organized: S3 balance sheets 54.1%. After the fixes: none under 90% (not a fair test).

## Settings (no database change)
`OCR_ENGINE=auto`, `SCAN_INDEPENDENT_READERS=True` (new behaviour on); `SECOND_OPINION_SLOTS=0` (off).
Back to the old scan reading without a deploy: `OCR_ENGINE=tesseract` and `SCAN_INDEPENDENT_READERS=False`.
To undo the whole run on this branch: `git reset --hard 6cfe360` (this throws the T16 commits away).

## Check a client's documents before the meeting (PowerShell)
```powershell
Set-Location E:\docagent-integration
backend\.venv\Scripts\python.exe tools\precheck.py --folder "C:\client\samples" --max-usd 0.50
```

## Decisions needed from you
1. **Give us 10-20 real client documents.** It is the only way to know the pilot's accuracy.
2. Deploy T16 to staging? We advise yes, and no pilot on it until item 1 is measured.
3. Before the pilot: prove a database restore, set up an uptime alert, correct the cost page (docs/T16_APP_REVIEW.md).
4. Google answers with `gemini-3.5-flash-lite` although we ask for `gemini-2.5-flash`: is that wanted? Our costs assume the second.
