"""Save the month's call list as a CSV for the call centre: python pipeline/publish_call_list.py 2026-11-01"""
import os
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DB = os.environ.get("TELCO_DB", str(ROOT / "data" / "telco.duckdb"))


def main():
    month = sys.argv[1]
    con = duckdb.connect(DB, read_only=True)
    newest = con.execute("select max(snapshot_date) from gold.churn_scores").fetchall()[0][0]
    if str(newest) != month:  # never send last month's list under this month's name
        sys.exit(f"the newest scores are for {newest}, not {month}")
    out = ROOT / "data" / "call_lists" / f"call_list_{month}.csv"
    out.parent.mkdir(exist_ok=True)
    rows = con.sql("select * from gold.call_list order by rand_a_month desc, customer_id")
    rows.write_csv(str(out))
    print(f"{out.name}: {len(rows)} customers")


if __name__ == "__main__":
    main()
