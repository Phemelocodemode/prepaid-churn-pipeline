"""Proof that daily runs are safe: load up to a cut-off day, build, load the rest, build again,
and compare with the database that was loaded all at once. Run `python run.py` first.

python pipeline/check_daily_load.py --airflow-until 2026-11-03   compares the database Airflow built day by day
                                                                 with one loaded in a single go up to that day"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
FULL = Path(os.environ.get("TELCO_DB", ROOT / "data" / "telco.duckdb"))
DAILY = ROOT / "data" / "daily_check.duckdb"
DBT = "from dbt.cli.main import cli; cli()"
SAME = ["silver.stg_recharges", "gold.fct_usage_daily", "gold.churn_scores", "gold.call_list"]


def run(*args, cwd=ROOT):
    subprocess.run([sys.executable, *args], cwd=cwd, check=True, env={**os.environ, "TELCO_DB": str(DAILY)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--airflow-until", metavar="DAY")
    day = ap.parse_args().airflow_until
    DAILY.unlink(missing_ok=True)
    if day:
        run("pipeline/ingest.py", "--until", day)
    else:
        run("pipeline/ingest.py", "--until", "2026-10-16")
        run("-c", DBT, "run", "--profiles-dir", ".", "--quiet", "--select", "+stg_usage", cwd=ROOT / "dbt")
        run("pipeline/ingest.py")
    run("-c", DBT, "run", "--profiles-dir", ".", "--quiet", cwd=ROOT / "dbt")
    con = duckdb.connect()
    con.execute(f"attach '{FULL.as_posix()}' as a (read_only); attach '{DAILY.as_posix()}' as b (read_only)")
    bad = 0
    for t in SAME:
        rows = con.execute(f"select count(*) from a.{t}").fetchone()[0]
        diff = con.execute(f"select count(*) from ((from a.{t} except all from b.{t}) union all (from b.{t} except all from a.{t}))").fetchone()[0]
        print(f"{t}: {rows:,} rows, {diff} different")
        bad += diff + (rows == 0)
    con.close()
    DAILY.unlink()
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
