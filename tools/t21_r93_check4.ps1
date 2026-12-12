# RUN T21 7B (run 93, one-off): the checker on the As Printed documents the
# TALL_CELL_ROW rule changed (dev121 before, dev123 after).
$py = "backend\.venv\Scripts\python.exe"
foreach ($p in @("boa_how_to_read", "irs6744_1099R_ssa1099", "irs_1099int_mod12", "irs_1099int_mod3")) {
    & $py tools\t21_r90_subset_dir.py docs\t21_check\dev121 docs\t21_check\r93_sub0 $p | Out-Null
    & $py tools\t21_r90_subset_dir.py docs\t21_check\dev123 docs\t21_check\r93_sub1 $p | Out-Null
}
& $py tools\t21_check_subset.py --cache docs\t21_check\cache26 docs\t21_check\r93_sub0 docs\t21_check\r93_sub1 --kind as_printed | Out-File -Encoding utf8 docs\t21_check\r93_chk.txt
