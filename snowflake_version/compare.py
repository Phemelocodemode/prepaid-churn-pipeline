"""Is the Snowflake version right? Compare its gold tables with the DuckDB ones, customer by customer."""
import sys
from pathlib import Path

import duckdb

from load import connect

ROOT = Path(__file__).resolve().parent.parent
QUERIES = {
    "daily usage by month": "select date_trunc('month', usage_date) as m, count(*) as n, sum(calls) as calls, round(sum(data_mb), 1) as mb from gold.fct_usage_daily group by 1",
    "recharges by month": "select date_trunc('month', recharge_date) as m, count(*) as n, sum(amount) as rand from gold.fct_recharges group by 1",
    "every score": "select snapshot_date, customer_id, score, has_left, round(usage_ratio, 6) as u, round(rand_a_month, 2) as r from gold.churn_scores",
    "every pick": "select method, snapshot_date, customer_id, place from gold.calls_by_method",
    "call list": "select customer_id, province, rand_a_month, score, reason from gold.call_list",
}


def plain(rows):  # both databases return their own number and date types
    out = []
    for r in rows:
        out.append(tuple(v if v is None or isinstance(v, (bool, str)) else str(v)[:10] if hasattr(v, "year") else round(float(v), 6) for v in r))
    return set(out)


def main():
    snow, duck = connect(), duckdb.connect(str(ROOT / "data" / "telco.duckdb"), read_only=True)
    bad = 0
    for name, sql in QUERIES.items():
        a, b = plain(snow.cursor().execute(sql).fetchall()), plain(duck.execute(sql).fetchall())
        print(f"{name}: {len(b):,} rows in DuckDB, {len(a):,} in Snowflake, {len(a ^ b)} different")
        bad += len(a ^ b) + (not a)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
