# RUN T14 progress

Gate: `python tools/t11_gate.py --ids M2,F5,R2,R4,N1,D1,A8b,S1,S3b,S5,P1,M1,G1,AUD,DEP,V2,V4`
(gate extended in T14: reads this file last; ids like AUD/DEP accepted.)

## Step 0 (session 1, 2026-12-02)
- key present; local_docs present (DocAgent_testdocs, job_records, t11, t5, t7b, templates xlsx).
- Base commit b5e46ae. Pre-existing uncommitted: backend/engine/page_model.py, tests/reports/latest.json/.md, tests/reports/latest-notemplate-incomplete.json (G1 looks at them; not touched).

## Spending (T14, all sessions)
- recording: 0 calls, $0.00 of 60 calls (running total 0)
- budget trials: $0.00 of $2.00 (running total $0.00)

## Items
- batch 1 (M2 plans, tools/t11_record.py --plans --no-skip, ledger local_docs/t11/spend_t14.json): 21 calls, $0.070 (carson 7, vendor list 12, saltlake 2); running total 21 calls, $0.070
- batch 2 (M2 harness no-template re-record, 3 documents): 6 calls, about $0.06 (estimate: the harness recorder stores no cost; ~1-page documents, 2 calls each like bank_us at $0.021); running total 27 calls, about $0.13

## Stage A - M2
- Plans recorded with the S4 skip OFF (every page asked): carson 6 pages (7 calls), vendor list 8 pages (12 calls, p3's model plan failed validation -> fallback), saltlake 1 page planned (p2 has no text lines, never asked).
- S4 judged (tools/t11_plans_compare.py, T11_PLANS_TAGS=_t14m2; out E:\docagent_t14\m2_plans_compare.json): on ALL 15 planned pages the layout from the model plan is IDENTICAL to the geometry layout (the layout overrides the model plan: 'model_plan_disagreed_geometry_used', +1 flag each); the skip fires on 8 pages (carson p1,p5; vendor p3-p6,p8; saltlake p1) and is right on all 8. On the 7 pages where geometry does not validate (carson p2,p3,p4,p6; vendor p1,p2,p7) the model plan ALSO changes nothing - noted for S5 (those calls buy nothing today).
- No-template harness: EXP-2024-0081, PAYSLIP-EMP-0007-APR2024, PAYSLIP-EMP-0012-APR2024 re-recorded (6 new cache entries in tests/llm_cache). Full no-template replay now: all 10 scored, cache 20 hits / 0 misses, extraction 95.4%, invented 0.0%, defect rate 0.0%.
ITEM M2: DONE - plans recorded for carson (6 pages), vendor list (8), saltlake (1 of 2; p2 has no text lines) with the skip off, 21 live calls $0.070; S4 skip judged: model-plan layout identical to geometry on all 15 pages, skip fires on 8 and is right on all 8; the 3 unscored no-template documents re-recorded (6 calls), no-template replay 10/10 scored, 0 misses, 95.4%, invented 0.
