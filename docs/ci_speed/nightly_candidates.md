# Nightly candidates (step 4.1)

Tests that sweep a whole document set or take more than 2 minutes on their own.
Durations: CI run 89 (6cfe360, before the fix), local Windows before the fix
(docs/ci_speed/durations_before.txt), and Linux / 4 CPUs after the fix with
OMP_THREAD_LIMIT=1 (docs/ci_speed/durations_after_linux.txt).

| test | what it sweeps | CI run 89 | Windows before | Linux after |
|---|---|---|---|---|
| tests/test_safety_properties.py::test_a_c_d_every_generated_scan | every generated scan variant, full extraction | 1720.7 s | 379.2 s | 235.2 s |
| tests/test_review_invariant.py::test_gate_1_and_2_fixtures | every generated scan variant, full extraction | 1624.7 s | 360.5 s | 234.9 s |
| tests/test_multi_cheque.py::TestOneChequePerPage::test_ten_cheques_give_ten_records_with_their_own_values | a 10-page scan batch | 633.4 s | 161.2 s | 79.2 s |
| tests/test_multi_cheque.py::TestOneChequePerPage::test_records_match_the_truth_documents[scan_traps_4pages] | one 4-page scan | 365.0 s | 53.4 s | 34.4 s |
| tests/test_multi_cheque.py::TestSeveralChequesOnAPage::test_two_then_three_cheques_give_five_records | one scan | 364.7 s | 33.5 s | 20.1 s |
| tests/test_multi_cheque.py::TestOneChequePerPage::test_records_match_the_truth_documents[scan_rotated_pages] | one scan | 197.8 s | 38.4 s | 26.3 s |
| tests/test_s2_organized_v2.py::test_real_corpus_every_figure_on_a_laid_out_page_reaches_a_cell | the git-ignored real corpus (skips on CI) | not in top 20 | 100.0 s | skipped (no corpus) |
| tests/test_languages.py::test_no_english_page_of_the_corpus_is_read_as_foreign | committed corpus pages | 14.2 s (run 83) | 30.1 s | 13.3 s |

After the fix only two tests are over 2 minutes (about 235 s each on Linux),
and each sits alone in its shard's budget (7.5 min per shard).

## Decision

**Nothing is moved to nightly.** Step 4.4: after steps 2-3 the push CI is
expected at about 10 minutes for the backend (slowest shard 7.5 min of tests
plus about 1.5 min of setup), well under 30 minutes. No `nightly` marker was
added and no nightly workflow was created; every test still runs on every push.
If a later change pushes a shard past 30 minutes, these rows are the first
candidates.
