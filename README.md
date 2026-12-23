# Prepaid churn: who is about to leave, and who should we phone?

[![tests](https://github.com/Phemelocodemode/prepaid-churn-pipeline/actions/workflows/tests.yml/badge.svg)](https://github.com/Phemelocodemode/prepaid-churn-pipeline/actions/workflows/tests.yml)
[![airflow](https://github.com/Phemelocodemode/prepaid-churn-pipeline/actions/workflows/airflow.yml/badge.svg)](https://github.com/Phemelocodemode/prepaid-churn-pipeline/actions/workflows/airflow.yml)

A data pipeline for a made-up South African prepaid mobile network. Prepaid customers don't cancel, they just
go quiet. The pipeline takes nine months of messy recharge and usage files (about 1.2 million rows), cleans them,
scores every customer each month, and gives the call centre a list of 300 people to phone.

**The data is synthetic.** `pipeline/generate.py` invents every customer, number and recharge. No real network or
person is involved. Built with AI assistance (Claude Code).

## The main finding

Same number of calls for every method: 300 a month, August to October 2026.

| How the 900 customers were chosen | Really leaving | Hit rate |
|---|---|---|
| Scorecard (usage, complaints, recharge habit, dropped calls) | 353 | 39% |
| Biggest drop in usage | 296 | 33% |
| Latest against their own recharge habit | 138 | 15% |
| Phone anyone | 62 | 7% |
| Longest since last recharge | 58 | 6% |

"Phone whoever hasn't recharged for the longest" is no better than guessing. It mostly finds people who recharge once
a month on payday and are perfectly happy. What gives a leaver away is using much less than **their own** normal.

The points were set on June and July only. August to October were never used to design the scorecard, and it did
about as well there (39%) as on the months it was built on (36%).

![Power BI: who is leaving](docs/report-page-1.png)

All query results: [analysis/results.md](analysis/results.md)

## How it works

```
daily CSV files -> bronze (as received) -> silver (cleaned, tested) -> gold (history, scores, call list) -> SQL analysis + Power BI
     Python              DuckDB                     dbt                          dbt
```

| Layer | What happens |
|---|---|
| Bronze | Each file is loaded once, all as text. Re-running loads only new files. |
| Silver | Three phone number formats become one, MB and GB become MB, duplicates go, corrected usage replaces the first version. Unusable rows go to `rejected_recharges` with a reason. |
| Gold | `customer_snapshots` (what we knew each month start), `churn_scores`, `method_performance` and `call_list`. |

Three problems worth a look:

- **A phone number is not a customer.** 368 numbers were given to someone new after the first owner left. Everything is
  matched on number *and* date (`stg_number_owners`). Matching on number alone would mix up two people's history.
- **Corrected data arrives late.** The network re-sends some days with new figures. `stg_usage` is an incremental model
  that only works out the affected customer-days again. `pipeline/check_daily_load.py` proves that loading in two parts
  gives exactly the same scores as loading everything at once.
- **No peeking at the future.** Each month's score uses only earlier days. What happened next is used only to mark the score.

"Left" means more than 30 days with no usage and no recharge, starting within 30 days of the score. The November list
can't be marked yet, because that needs 60 days of later data.

## The Power BI report

Three pages: who is leaving, who to phone, and whether the list works. On the last one you choose how many calls the
call centre makes, and every method is compared at that number. The drawn graphics are DAX measures, with no custom visuals.

![Who to phone](docs/report-page-2.png)
![Does the list work](docs/report-page-3.png)

To open it, run the pipeline, then open `powerbi/PrepaidChurn.pbip` in Power BI Desktop. Under Transform data > Edit
parameters, set `DataFolder` to the full path of this project's `data\powerbi` folder, then press Refresh.

## Every morning, with Airflow

[`dags/prepaid_churn_daily.py`](dags/prepaid_churn_daily.py) runs at 05:00: wait for yesterday's two files, load them, check
their size, clean and test, score every customer. Once the files of the 1st of the month are in, it also saves that month's call list.

![Airflow: four good mornings, then a run that stopped on a nearly empty file](docs/airflow-runs.png)

- **It stops on bad files.** Half a file loads without an error and would make thousands of people look like they went
  quiet. `check_file_size` stops the run if a file is under half its normal size. The red run is a real catch: the
  generator's last recharge file (30 November) has 5 rows instead of about 750.
- **It catches up by itself.** If a file is late and a day fails, the next run loads both days.
- **It's tested on real Airflow.** GitHub Actions starts Airflow, runs four mornings in a row, checks that the scores are
  the same as loading everything at once, then checks that the bad file is stopped. It doesn't run on a server every day.

## The same pipeline on Snowflake

The pipeline also runs on Snowflake, with the same dbt models. Only the loading step is different
([`snowflake_version/`](snowflake_version)): the raw files go to a stage, and `COPY INTO` loads each one once.

`compare.py` checks the result against the DuckDB version: all 25,563 customer scores, all 7,200 picks and the final
call list of 300 are identical.

- **Low cost:** the smallest warehouse, asleep after 60 seconds, with a hard stop at 20 credits.
- **Safe access:** the pipeline has its own user and role, signs in with a key file instead of a password, and can only
  use this one database.

It ran on a free trial account, so there is no live version to visit. To run it on your own account, first create a key pair
and fill in [`setup.sql`](snowflake_version/setup.sql), then set `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER` and `SNOWFLAKE_KEY_FILE`:

```
pip install -r requirements-snowflake.txt
python snowflake_version/load.py
cd dbt
dbt build --target snowflake --profiles-dir .
cd ..
python snowflake_version/compare.py
```

## Limits

- I wrote the data generator and the scorecard, so the scores are better than they would be on real data. To make it less
  easy, 30% of leavers give no warning at all, and loyal customers also go quiet for a while (trips, a second SIM, a broke month).
- The scorecard finds who is leaving. It doesn't show that a phone call would make them stay: that needs a trial where
  some customers on the list are deliberately not phoned.

## Run it

Tested with Python 3.13 on Windows.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python run.py
python pipeline/check_daily_load.py
```

Airflow needs Linux, macOS or WSL, and its own environment: see [`airflow.yml`](.github/workflows/airflow.yml) for the exact steps.
