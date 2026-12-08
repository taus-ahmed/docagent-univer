# Engine: Measured Limits

Moved from CLAUDE.md `### Measured limits` section.

Latest numbers: `tests/reports/latest*.json`, replay on `fix/completeness-gate`, Run A.

| | templated | no-template |
|---|---|---|
| **accuracy** (container-aware headline) | **98.7%** | **98.2%** |
| **content** (container-blind) | 97.9% | 97.1% |
| **structure fidelity** | **100%** (17/17; 17 exact row count) | **100%** (17/17; 17 exact) |
| accuracy RAW (all adapter widenings off) | 47.0% | 70.1% |
| invented (value nowhere in the PDF) | 0 | 0 |
| misfiled | **0** | **0** |
| out-of-schema (*not* a defect) | 0 | 60 |
| **defect rate** | **0.0%** | **0.0%** |
| fields varying across 3 live repeats (Phase 9) | 0 | 1 |

**December 2026 (run T18): 98.7% / 97.5%.** The no-template loss against 98.2% is five names the page prints itself (`Invoice`, `Employee`; the owner asked for the page's words) and one company name the model split in two.

**Run A (DECISION-LOG §24) recovered the strict region rule's whole cost:** a band now continues across a page break when its rows do not end in a total and the next page neither reprints the heading block nor stops carrying amounts, so the six cells below came back (97.2% → 98.7%, 96.7% → 98.2%). Run A also adds the completeness gate: 0 attention reasons on all 20 harness runs. The history: **Down from 98.7% / 98.2%, and the whole loss is the strict region rule
(round-2 I1).** A band binds one region and a region never crosses a page, so
the two gold documents whose tables genuinely continue onto page 2 give those
rows up: `BS-2024-Q1` equity loses 2 rows (100% → 91.3%) and
`PAYSLIP-EMP-0007` deductions loses 1 (97.3% → 91.9% templated). Six cells,
both modes, nothing else moved. The trade is recorded in DECISION-LOG §12.

`CHQ-001847`, `IS-2024-Q4` and `STMT-2024-01` score 100% in both modes. The
one known misfiling — `PAYSLIP-EMP-0012`'s "Total" summary line coming back as
a data row — is gone since the total-row gate (Part 3.5): templated misfiled
4 → 0, defect rate 1.0% → 0.0%, exact row count 13 → 15 of 17, headline
unchanged.

⚠ **"invented 0" is a measurement of ten documents, not a property of the
system.** The harness counts a value as invented only when it appears nowhere
in the PDF, and grounding catches exactly that. Neither can see a real string
from elsewhere on the page answering a field the document leaves blank. Round 2
run 9 answered `Customer Email Address` with the supplier's own
`care@engieresources.com` at `high` (strict-xfail in `test_round2_I1.py`). And
feeding the same bill three plausible wrong answers for its absent fields
(`Customer Tax ID` ← `Fed. I.D. 76-0685946`, `Late Fee Amount` ← the previous
balance, `Deposit Amount` ← the payment received) wrote **all three at `high`
with none of them flagged**. When absent fields came back empty, **the model
declined to fill them; no code check would have caught it if it had not.**
