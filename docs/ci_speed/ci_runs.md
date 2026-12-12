# CI runs of ci.yml: backend job wall time

From `gh api repos/{owner}/{repo}/actions/runs/<id>/jobs` (tools: /e/ci_speed_tmp/jobs.py, not committed). Minutes = completed_at - started_at.

| run | date | commit | branch | concl | backend min | slowest backend steps (min) |
|---|---|---|---|---|---|---|
| 89 | 2026-12-06 | 6cfe360 | fix/review-fixes | success | 98.2 | Backend tests 97.1; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.5; Python dependencies (pinned by constraints.txt) 0.2 |
| 88 | 2026-12-04 | b7bb259 | integration/ocr-hardening | success | 100.1 | Backend tests 98.9; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.6; Python dependencies (pinned by constraints.txt) 0.2 |
| 87 | 2026-12-04 | b7bb259 | fix/review-fixes | success | 89.1 | Backend tests 85.1; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 3.5; Python dependencies (pinned by constraints.txt) 0.2 |
| 86 | 2026-12-03 | fd4e720 | fix/review-fixes | cancelled | 60.3 | Backend tests 59.1; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.6; Python dependencies (pinned by constraints.txt) 0.2 |
| 85 | 2026-12-03 | c8b38f8 | fix/review-fixes | failure | 2.5 | Backend tests 1.6; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.5; Python dependencies (pinned by constraints.txt) 0.2 |
| 84 | 2026-11-30 | b47e1ae | integration/ocr-hardening | success | 36.7 | Backend tests 35.5; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.6; Python dependencies (pinned by constraints.txt) 0.2 |
| 83 | 2026-11-30 | b47e1ae | fix/review-fixes | success | 31.2 | Backend tests 30.6; Python dependencies (pinned by constraints.txt) 0.2; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.2 |
| 82 | 2026-11-30 | 091673e | integration/ocr-hardening | success | 38.3 | Backend tests 37.3; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.5; Python dependencies (pinned by constraints.txt) 0.2 |
| 81 | 2026-11-30 | 091673e | fix/review-fixes | success | 36.2 | Backend tests 35.2; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.4; Python dependencies (pinned by constraints.txt) 0.2 |
| 80 | 2026-11-28 | 50f9712 | integration/ocr-hardening | success | 22.9 | Backend tests 21.9; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.5; Python dependencies (pinned by constraints.txt) 0.2 |
| 79 | 2026-11-28 | 50f9712 | fix/review-fixes | success | 20.1 | Backend tests 19.6; Python dependencies (pinned by constraints.txt) 0.2; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.2 |
| 78 | 2026-11-28 | 67ddaf5 | integration/ocr-hardening | success | 21.6 | Backend tests 20.5; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.5; Python dependencies (pinned by constraints.txt) 0.2 |
| 77 | 2026-11-28 | 67ddaf5 | fix/review-fixes | success | 16.1 | Backend tests 15.5; Python dependencies (pinned by constraints.txt) 0.2; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.1 |
| 76 | 2026-11-28 | f25de0f | fix/review-fixes | success | 24.0 | Backend tests 22.9; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.5; Python dependencies (pinned by constraints.txt) 0.3 |
| 75 | 2026-11-28 | 9aeed97 | integration/ocr-hardening | success | 19.6 | Backend tests 18.9; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.3; Python dependencies (pinned by constraints.txt) 0.2 |
| 74 | 2026-11-28 | 9aeed97 | fix/review-fixes | success | 21.6 | Backend tests 20.6; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.5; Python dependencies (pinned by constraints.txt) 0.2 |
| 73 | 2026-11-28 | c50e8de | fix/review-fixes | success | 22.1 | Backend tests 21.2; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.5; Python dependencies (pinned by constraints.txt) 0.2 |
| 72 | 2026-11-28 | 53375d7 | fix/review-fixes | success | 22.6 | Backend tests 21.9; Python dependencies (pinned by constraints.txt) 0.2; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.2 |
| 71 | 2026-11-27 | 8cd846d | fix/review-fixes | success | 21.9 | Backend tests 20.9; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.5; Python dependencies (pinned by constraints.txt) 0.2 |
| 70 | 2026-11-27 | 9980ea0 | fix/review-fixes | success | 23.7 | Backend tests 22.9; System packages (Tesseract eng+osd, Poppler, PostgreSQL binaries) 0.3; Python dependencies (pinned by constraints.txt) 0.2 |

## Slowest tests, run 83 (b47e1ae, 30.6 min) vs run 89 (6cfe360, 97.1 min), from the job logs' --durations=20

| test | run 83 s | run 89 s |
|---|---|---|
| test_safety_properties.py::test_a_c_d_every_generated_scan | 291.8 | 1720.7 |
| test_review_invariant.py::test_gate_1_and_2_fixtures | 310.7 | 1624.7 |
| test_multi_cheque.py::...test_ten_cheques_give_ten_records_with_their_own_values | 117.5 | 633.4 |
| test_multi_cheque.py::...test_records_match_the_truth_documents[scan_traps_4pages] | 58.3 | 365.0 |
| test_multi_cheque.py::...test_two_then_three_cheques_give_five_records | 26.5 | 364.7 |
| test_multi_cheque.py::...test_records_match_the_truth_documents[scan_rotated_pages] | 34.7 | 197.8 |
| test_multi_cheque.py::...[mixed_with_blank_middle] | <12.8 (not in top 20) | 59.1 |
| whole suite | 1833 (6160 passed) | 5826 (6713 passed) |

Seven scan-extraction tests: ~840 s -> 4965 s. They are 85 % of run 89 and account for +4114 s of the +3993 s increase; the other ~6,200 tests got slightly faster in total.
