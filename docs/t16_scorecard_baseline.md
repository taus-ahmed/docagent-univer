# Blind set scorecard: baseline

| split | output | shape | docs | values | accuracy | WRONG-UNFLAGGED | WRONG-FLAGGED | MISSING (unflagged) | GARBAGE | misplaced | FALSE-FLAG | amb. date flags | formatting | s/page |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dev | as_printed | ALL | 41 | 3407 | 83.1% | 173 | 56 | 413 (0) | 229 | 164 | 789 | 0 | date_text 1, id_number 10, number_as_text 29, pct_text 5; bold 162/269 | 5.0 |
| dev | as_printed | ALL native | 24 | 2102 | 94.2% | 0 | 0 | 119 (0) | 0 | 3 | 53 | 0 | number_as_text 9, pct_text 5; bold 162/162 | 0.3 |
| dev | as_printed | ALL scan | 17 | 1305 | 65.1% | 173 | 56 | 294 (0) | 229 | 161 | 736 | 0 | date_text 1, id_number 10, number_as_text 20; bold 0/107 | 11.8 |
| dev | as_printed | S1 | 5 | 70 | 70.0% | 16 | 0 | 11 (0) | 16 | 10 | 16 | 0 | ; bold 7/12 | 7.3 |
| dev | as_printed | S2 | 5 | 378 | 68.3% | 7 | 46 | 118 (0) | 53 | 2 | 9 | 0 | ; bold 25/39 | 4.3 |
| dev | as_printed | S3 | 5 | 176 | 75.0% | 22 | 0 | 37 (0) | 22 | 7 | 22 | 0 | id_number 1; bold 23/29 | 7.3 |
| dev | as_printed | S4 | 5 | 125 | 82.4% | 6 | 1 | 10 (0) | 7 | 12 | 41 | 0 | number_as_text 5; bold 26/39 | 4.5 |
| dev | as_printed | S5 | 5 | 127 | 73.2% | 16 | 7 | 28 (0) | 23 | 6 | 29 | 0 | number_as_text 6, pct_text 5; bold 25/40 | 2.1 |
| dev | as_printed | S6 | 5 | 2218 | 87.1% | 101 | 0 | 193 (0) | 101 | 94 | 503 | 0 | id_number 9, number_as_text 1; bold 29/46 | 5.3 |
| dev | as_printed | S7 | 5 | 90 | 91.1% | 0 | 0 | 1 (0) | 0 | 7 | 31 | 0 | date_text 1; bold 12/19 | 4.0 |
| dev | as_printed | S8 | 3 | 119 | 65.5% | 5 | 2 | 15 (0) | 7 | 26 | 106 | 0 | number_as_text 17; bold 0/30 | 9.5 |
| dev | as_printed | other | 3 | 104 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 32 | 0 | ; bold 15/15 | 0.1 |
| dev | notemplate | ALL | 27 | 2221 | 81.4% | 0 | 0 | 404 (0) | 0 | 8 | 279 | 10 | date_text 58 | 7.5 |
| dev | notemplate | ALL native | 24 | 2102 | 80.7% | 0 | 0 | 397 (0) | 0 | 8 | 117 | 10 | date_text 58 | 6.8 |
| dev | notemplate | ALL scan | 3 | 119 | 94.1% | 0 | 0 | 7 (0) | 0 | 0 | 162 | 0 |  | 15.6 |
| dev | notemplate | S1 | 3 | 42 | 97.6% | 0 | 0 | 0 (0) | 0 | 1 | 4 | 0 |  | 6.4 |
| dev | notemplate | S2 | 3 | 258 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 12 | 0 | date_text 52 | 11.4 |
| dev | notemplate | S3 | 3 | 105 | 94.3% | 0 | 0 | 4 (0) | 0 | 2 | 24 | 0 |  | 6.3 |
| dev | notemplate | S4 | 3 | 72 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 5.2 |
| dev | notemplate | S5 | 3 | 81 | 96.3% | 0 | 0 | 0 (0) | 0 | 3 | 31 | 2 |  | 5.9 |
| dev | notemplate | S6 | 3 | 1386 | 71.5% | 0 | 0 | 393 (0) | 0 | 2 | 2 | 0 |  | 7.6 |
| dev | notemplate | S7 | 3 | 54 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 20 | 0 |  | 4.7 |
| dev | notemplate | S8 | 3 | 119 | 94.1% | 0 | 0 | 7 (0) | 0 | 0 | 162 | 0 |  | 15.6 |
| dev | notemplate | other | 3 | 104 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 24 | 8 | date_text 6 | 4.5 |
| dev | regular | ALL | 41 | 3392 | 84.8% | 132 | 59 | 348 (0) | 191 | 167 | 794 | 0 | id_number 8, number_as_text 28, pct_text 5, underline 36, year_comma 5; bold 209/277 | 5.1 |
| dev | regular | ALL native | 24 | 2093 | 95.7% | 0 | 0 | 52 (0) | 0 | 37 | 54 | 0 | number_as_text 9, pct_text 5, underline 36, year_comma 3; bold 157/157 | 0.3 |
| dev | regular | ALL scan | 17 | 1299 | 67.2% | 132 | 59 | 296 (0) | 191 | 130 | 740 | 0 | id_number 8, number_as_text 19, year_comma 2; bold 52/120 | 11.9 |
| dev | regular | S1 | 5 | 70 | 85.7% | 11 | 0 | 9 (0) | 11 | 1 | 18 | 0 | year_comma 5; bold 6/8 | 7.2 |
| dev | regular | S2 | 5 | 378 | 78.6% | 4 | 49 | 58 (0) | 53 | 23 | 11 | 0 | ; bold 34/41 | 4.9 |
| dev | regular | S3 | 5 | 176 | 67.0% | 20 | 0 | 43 (0) | 20 | 15 | 12 | 0 | id_number 1, underline 8; bold 24/33 | 6.8 |
| dev | regular | S4 | 5 | 125 | 85.6% | 3 | 0 | 11 (0) | 3 | 7 | 38 | 0 | number_as_text 5, underline 8; bold 34/39 | 4.6 |
| dev | regular | S5 | 5 | 127 | 74.8% | 13 | 7 | 26 (0) | 20 | 6 | 31 | 0 | number_as_text 5, pct_text 5, underline 5; bold 32/43 | 2.3 |
| dev | regular | S6 | 5 | 2218 | 87.5% | 78 | 0 | 194 (0) | 78 | 83 | 505 | 0 | id_number 7, number_as_text 1, underline 6; bold 40/47 | 5.4 |
| dev | regular | S7 | 5 | 75 | 90.7% | 1 | 0 | 0 (0) | 1 | 7 | 30 | 0 | underline 9; bold 17/22 | 4.0 |
| dev | regular | S8 | 3 | 119 | 73.1% | 2 | 3 | 7 (0) | 5 | 25 | 117 | 0 | number_as_text 17; bold 7/29 | 9.4 |
| dev | regular | other | 3 | 104 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 32 | 0 | ; bold 15/15 | 0.1 |
| dev | template | ALL | 41 | 3316 | 61.9% | 0 | 99 | 1170 (74) | 64 | 0 | 811 | 34 |  | 13.7 |
| dev | template | ALL native | 24 | 2053 | 60.7% | 0 | 3 | 804 (40) | 0 | 0 | 7 | 34 |  | 5.0 |
| dev | template | ALL scan | 17 | 1263 | 63.7% | 0 | 96 | 366 (34) | 64 | 0 | 804 | 0 |  | 26.1 |
| dev | template | S1 | 5 | 70 | 97.1% | 0 | 1 | 1 (0) | 0 | 0 | 26 | 0 |  | 19.5 |
| dev | template | S2 | 5 | 354 | 52.5% | 0 | 56 | 114 (0) | 53 | 0 | 4 | 0 |  | 15.4 |
| dev | template | S3 | 5 | 150 | 54.7% | 0 | 2 | 66 (33) | 0 | 0 | 23 | 0 |  | 19.1 |
| dev | template | S4 | 5 | 118 | 78.8% | 0 | 4 | 22 (0) | 1 | 0 | 40 | 0 |  | 15.0 |
| dev | template | S5 | 5 | 111 | 91.0% | 0 | 9 | 1 (0) | 7 | 0 | 28 | 2 |  | 8.5 |
| dev | template | S6 | 5 | 2210 | 58.1% | 0 | 4 | 923 (0) | 0 | 0 | 570 | 0 |  | 13.0 |
| dev | template | S7 | 5 | 90 | 98.9% | 0 | 1 | 0 (0) | 0 | 0 | 35 | 0 |  | 9.1 |
| dev | template | S8 | 3 | 110 | 77.3% | 0 | 22 | 3 (1) | 3 | 0 | 85 | 0 |  | 23.3 |
| dev | template | other | 3 | 103 | 61.2% | 0 | 0 | 40 (40) | 0 | 0 | 0 | 32 |  | 1.4 |
| sealed | as_printed | ALL | 34 | 3172 | 82.4% | 47 | 22 | 382 (0) | 69 | 175 | 357 | 0 | number_as_text 55, pct_text 12; bold 151/223 | 3.6 |
| sealed | as_printed | ALL native | 24 | 2317 | 94.3% | 0 | 0 | 131 (0) | 0 | 2 | 35 | 0 | number_as_text 37, pct_text 12; bold 151/159 | 0.3 |
| sealed | as_printed | ALL scan | 10 | 855 | 50.4% | 47 | 22 | 251 (0) | 69 | 173 | 322 | 0 | number_as_text 18; bold 0/64 | 12.6 |
| sealed | as_printed | S1 | 4 | 56 | 87.5% | 0 | 0 | 0 (0) | 0 | 7 | 14 | 0 | ; bold 5/6 | 5.5 |
| sealed | as_printed | S2 | 4 | 472 | 81.8% | 1 | 0 | 52 (0) | 1 | 34 | 104 | 0 | number_as_text 3; bold 29/35 | 4.3 |
| sealed | as_printed | S3 | 4 | 135 | 91.9% | 1 | 1 | 7 (0) | 2 | 4 | 29 | 0 | number_as_text 7, pct_text 7; bold 27/38 | 4.3 |
| sealed | as_printed | S4 | 4 | 111 | 82.0% | 1 | 19 | 20 (0) | 20 | 0 | 8 | 0 | number_as_text 4; bold 25/33 | 0.2 |
| sealed | as_printed | S5 | 4 | 191 | 97.4% | 1 | 0 | 2 (0) | 1 | 3 | 49 | 0 | number_as_text 33; bold 25/36 | 2.9 |
| sealed | as_printed | S6 | 4 | 1940 | 82.4% | 36 | 0 | 235 (0) | 36 | 106 | 67 | 0 | number_as_text 2; bold 24/42 | 3.4 |
| sealed | as_printed | S7 | 4 | 48 | 68.8% | 0 | 0 | 15 (0) | 0 | 0 | 3 | 0 | ; bold 6/9 | 2.4 |
| sealed | as_printed | S8 | 3 | 170 | 57.6% | 7 | 2 | 51 (0) | 9 | 21 | 83 | 0 | ; bold 0/14 | 10.9 |
| sealed | as_printed | other | 3 | 49 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | number_as_text 6, pct_text 5; bold 10/10 | 0.1 |
| sealed | notemplate | ALL | 27 | 2487 | 65.3% | 0 | 1 | 823 (0) | 1 | 41 | 287 | 0 | date_text 52 | 7.7 |
| sealed | notemplate | ALL native | 24 | 2317 | 63.4% | 0 | 0 | 806 (0) | 0 | 41 | 110 | 0 |  | 6.8 |
| sealed | notemplate | ALL scan | 3 | 170 | 90.0% | 0 | 1 | 17 (0) | 1 | 0 | 177 | 0 | date_text 52 | 18.9 |
| sealed | notemplate | S1 | 3 | 42 | 90.5% | 0 | 0 | 0 (0) | 0 | 4 | 1 | 0 |  | 5.9 |
| sealed | notemplate | S2 | 3 | 392 | 98.0% | 0 | 0 | 7 (0) | 0 | 1 | 49 | 0 |  | 7.8 |
| sealed | notemplate | S3 | 3 | 104 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 20 | 0 |  | 6.5 |
| sealed | notemplate | S4 | 3 | 82 | 90.2% | 0 | 0 | 8 (0) | 0 | 0 | 3 | 0 |  | 5.4 |
| sealed | notemplate | S5 | 3 | 140 | 98.6% | 0 | 0 | 0 (0) | 0 | 2 | 13 | 0 |  | 6.2 |
| sealed | notemplate | S6 | 3 | 1478 | 44.2% | 0 | 0 | 791 (0) | 0 | 34 | 2 | 0 |  | 8.5 |
| sealed | notemplate | S7 | 3 | 30 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 22 | 0 |  | 4.8 |
| sealed | notemplate | S8 | 3 | 170 | 90.0% | 0 | 1 | 17 (0) | 1 | 0 | 177 | 0 | date_text 52 | 18.9 |
| sealed | notemplate | other | 3 | 49 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 3.2 |
| sealed | regular | ALL | 34 | 3157 | 83.8% | 49 | 24 | 368 (0) | 73 | 145 | 339 | 0 | number_as_text 55, pct_text 12, underline 46, year_comma 4; bold 171/218 | 3.6 |
| sealed | regular | ALL native | 24 | 2308 | 94.7% | 2 | 0 | 113 (0) | 2 | 9 | 36 | 0 | number_as_text 38, pct_text 12, underline 46, year_comma 3; bold 144/152 | 0.3 |
| sealed | regular | ALL scan | 10 | 849 | 53.9% | 47 | 24 | 255 (0) | 71 | 136 | 303 | 0 | number_as_text 17, year_comma 1; bold 27/66 | 12.3 |
| sealed | regular | S1 | 4 | 56 | 96.4% | 0 | 0 | 0 (0) | 0 | 2 | 14 | 0 | year_comma 4; bold 5/6 | 4.5 |
| sealed | regular | S2 | 4 | 472 | 81.1% | 2 | 0 | 86 (0) | 2 | 3 | 79 | 0 | number_as_text 4, underline 8; bold 24/26 | 4.0 |
| sealed | regular | S3 | 4 | 135 | 87.4% | 1 | 1 | 2 (0) | 2 | 15 | 29 | 0 | number_as_text 7, pct_text 7, underline 12; bold 31/39 | 4.6 |
| sealed | regular | S4 | 4 | 111 | 82.0% | 1 | 19 | 20 (0) | 20 | 0 | 8 | 0 | number_as_text 4, underline 8; bold 31/33 | 0.2 |
| sealed | regular | S5 | 4 | 191 | 99.0% | 0 | 1 | 1 (0) | 1 | 1 | 50 | 0 | number_as_text 33, underline 5; bold 31/36 | 2.7 |
| sealed | regular | S6 | 4 | 1940 | 84.0% | 36 | 0 | 205 (0) | 36 | 106 | 63 | 0 | number_as_text 1, underline 6; bold 25/43 | 3.4 |
| sealed | regular | S7 | 4 | 36 | 58.3% | 1 | 0 | 14 (0) | 1 | 1 | 3 | 0 | ; bold 6/10 | 2.4 |
| sealed | regular | S8 | 3 | 167 | 65.9% | 8 | 3 | 40 (0) | 11 | 17 | 93 | 0 | ; bold 8/15 | 11.6 |
| sealed | regular | other | 3 | 49 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 | number_as_text 6, pct_text 5, underline 7; bold 10/10 | 0.1 |
| sealed | template | ALL | 34 | 3127 | 46.7% | 4 | 29 | 1638 (5) | 26 | 0 | 496 | 0 |  | 12.3 |
| sealed | template | ALL native | 24 | 2281 | 42.6% | 4 | 0 | 1308 (3) | 0 | 0 | 7 | 0 |  | 6.3 |
| sealed | template | ALL scan | 10 | 846 | 57.7% | 0 | 29 | 330 (2) | 26 | 0 | 489 | 0 |  | 28.3 |
| sealed | template | S1 | 4 | 56 | 91.1% | 4 | 2 | 2 (2) | 0 | 0 | 12 | 0 |  | 15.4 |
| sealed | template | S2 | 4 | 472 | 65.9% | 0 | 0 | 161 (0) | 0 | 0 | 80 | 0 |  | 16.4 |
| sealed | template | S3 | 4 | 123 | 99.2% | 0 | 1 | 0 (0) | 1 | 0 | 35 | 0 |  | 13.5 |
| sealed | template | S4 | 4 | 95 | 77.9% | 0 | 21 | 0 (0) | 20 | 0 | 8 | 0 |  | 4.7 |
| sealed | template | S5 | 4 | 185 | 54.6% | 0 | 1 | 83 (0) | 1 | 0 | 50 | 0 |  | 8.7 |
| sealed | template | S6 | 4 | 1938 | 28.3% | 0 | 0 | 1390 (3) | 0 | 0 | 136 | 0 |  | 12.1 |
| sealed | template | S7 | 4 | 48 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 18 | 0 |  | 8.3 |
| sealed | template | S8 | 3 | 162 | 96.3% | 0 | 4 | 2 (0) | 4 | 0 | 157 | 0 |  | 28.1 |
| sealed | template | other | 3 | 48 | 100.0% | 0 | 0 | 0 (0) | 0 | 0 | 0 | 0 |  | 3.4 |
