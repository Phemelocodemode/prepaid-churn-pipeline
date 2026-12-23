# Query results

Made by `analysis/run_analysis.py` from `questions.sql`. Synthetic data.

## Q1: With 300 calls a month, which method finds the most people who are really leaving? (August to October, months the scorecard never saw)

| method | calls | leavers_phoned | precision_pct | recall_pct | rand_a_month_phoned |
|---|---|---|---|---|---|
| Scorecard | 900 | 353 | 39.2 | 40.8 | 43,043 |
| Biggest drop in usage | 900 | 296 | 32.9 | 34.2 | 35,235 |
| Latest against own recharge habit | 900 | 138 | 15.3 | 16.0 | 17,030 |
| No method (phone anyone) | 900 | 62 | 6.9 | 7.1 | 7,970 |
| Longest since last recharge | 900 | 58 | 6.4 | 6.7 | 6,811 |

## Q2: Did the scorecard do as well on new months as on the two it was designed on?

| snapshot_date | period | customers | leaving | leavers_phoned | precision_pct | recall_pct |
|---|---|---|---|---|---|---|
| 2026-06-01 | design | 4,509 | 266 | 109 | 36.3 | 41.0 |
| 2026-07-01 | design | 4,436 | 299 | 108 | 36.0 | 36.1 |
| 2026-08-01 | test | 4,327 | 323 | 130 | 43.3 | 40.2 |
| 2026-09-01 | test | 4,192 | 273 | 117 | 39.0 | 42.9 |
| 2026-10-01 | test | 4,086 | 269 | 106 | 35.3 | 39.4 |

## Q3: Does a higher score really mean a higher chance of leaving? (August to October)

| score_band | customers | left_pct |
|---|---|---|
| 50 or more | 192 | 64.1 |
| 25-49 | 636 | 34.6 |
| 10-24 | 2,424 | 8.1 |
| Under 10 | 9,353 | 3.5 |

## Q4: How many calls a month are worth making? (scorecard, August to October)

| calls_a_month | precision_pct | recall_pct |
|---|---|---|
| 100 | 58.3 | 20.2 |
| 200 | 45.7 | 31.7 |
| 300 | 39.2 | 40.8 |
| 500 | 28.1 | 48.7 |
| 800 | 20.0 | 55.6 |
| 1,200 | 15.4 | 64.2 |

## Q5: Did the Eastern Cape tower fault (10 July to 24 August) cost customers? (share leaving, by month)

| snapshot_date | ec_dropped_calls_pct | ec_left_pct | other_provinces_left_pct |
|---|---|---|---|
| 2026-06-01 | 2.7 | 6.7 | 5.8 |
| 2026-07-01 | 2.9 | 14.7 | 5.6 |
| 2026-08-01 | 13.5 | 15.5 | 6.4 |
| 2026-09-01 | 13.4 | 5.5 | 6.6 |
| 2026-10-01 | 2.5 | 6.2 | 6.6 |

## Q6: What goes wrong if a phone number is treated as a customer?

| reused_numbers | usage_days_given_to_the_wrong_person |
|---|---|
| 368 | 31,017 |
