"""Every morning at 05:00: load yesterday's files, clean and test them, and score the customers again.
When the files of the 1st of a month are in, that month's call list goes to the call centre.

Airflow lives in its own environment. The steps run with the project's Python (TELCO_PYTHON), because
Airflow and dbt pin different versions of the same packages.
"""
import os
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task

ROOT = Path(__file__).resolve().parent.parent
PYTHON = os.environ.get("TELCO_PYTHON", str(ROOT / ".venv" / "bin" / "python"))
DBT = f'"{PYTHON}" -c "from dbt.cli.main import cli; cli()"'
# These two tests compare with the generator's totals for all nine months, so they only fit a full load.
FULL_LOAD_TESTS = "recharges_accounted_for usage_accounted_for"
DAY = "{{ macros.ds_add(ds, -1) }}"  # the run of 2 November handles the files of 1 November


@dag(
    schedule="0 5 * * *",
    start_date=pendulum.datetime(2026, 3, 2, tz="Africa/Johannesburg"),
    end_date=pendulum.datetime(2026, 12, 1, 23, tz="Africa/Johannesburg"),  # the made-up data stops on 30 November
    catchup=False,
    max_active_runs=1,  # DuckDB allows one writer at a time
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["telecoms"],
    doc_md=__doc__,
)
def prepaid_churn_daily():
    # Checks every 10 minutes for 6 hours. If a file never comes, this day fails and nothing is half loaded.
    # The next day's run then picks up both days, because loading takes every file not loaded yet.
    @task.sensor(poke_interval=600, timeout=6 * 3600, mode="reschedule", retries=0)
    def wait_for_files(day: str) -> bool:
        missing = [f for f in ("recharges", "usage") if not (ROOT / "data" / "raw" / f / f"{f}_{day}.csv").exists()]
        print(f"{day}: missing {missing}" if missing else f"{day}: both files are here")
        return not missing

    load_bronze = BashOperator(
        task_id="load_bronze", cwd=str(ROOT), bash_command=f'"{PYTHON}" pipeline/ingest.py --until {DAY}')

    # Bad data stays bad, so the two checks are not retried.
    check_file_size = BashOperator(
        task_id="check_file_size", cwd=str(ROOT), retries=0, bash_command=f'"{PYTHON}" pipeline/check_day.py {DAY}')

    clean_and_test = BashOperator(
        task_id="clean_and_test", cwd=str(ROOT / "dbt"), retries=0,
        bash_command=f"{DBT} build --profiles-dir . --select silver --exclude {FULL_LOAD_TESTS}")

    score_customers = BashOperator(
        task_id="score_customers", cwd=str(ROOT / "dbt"), retries=0,
        bash_command=f"{DBT} build --profiles-dir . --select gold --exclude {FULL_LOAD_TESTS}")

    @task.short_circuit(retries=0)
    def is_first_of_month(day: str) -> bool:
        return day.endswith("-01")

    publish_call_list = BashOperator(
        task_id="publish_call_list", cwd=str(ROOT), bash_command=f'"{PYTHON}" pipeline/publish_call_list.py {DAY}')

    (wait_for_files(DAY) >> load_bronze >> check_file_size >> clean_and_test >> score_customers
     >> is_first_of_month(DAY) >> publish_call_list)


prepaid_churn_daily()
