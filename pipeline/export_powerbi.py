"""Save the tables the Power BI report reads as Parquet files."""
import os
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DB = os.environ.get("TELCO_DB", str(ROOT / "data" / "telco.duckdb"))
OUT = ROOT / "data" / "powerbi"

TABLES = {
    # Every customer-month whose outcome is known, with the place each method gives it in the calling order.
    "snapshots": """
        select snapshot_date, customer_id, province, rand_a_month, score, has_left,
               case when score >= 50 then '50 or more' when score >= 25 then '25 to 49' when score >= 10 then '10 to 24' else 'Under 10' end as score_band,
               case when score >= 50 then 4 when score >= 25 then 3 when score >= 10 then 2 else 1 end as band_order,
               row_number() over (partition by snapshot_date order by score desc, usage_ratio, customer_id) as place_scorecard,
               row_number() over (partition by snapshot_date order by usage_ratio, customer_id) as place_usage,
               row_number() over (partition by snapshot_date order by recharge_lateness desc, customer_id) as place_habit,
               row_number() over (partition by snapshot_date order by days_since_recharge desc, customer_id) as place_longest
        from gold.churn_scores where has_left is not null""",
    # Calls per week in the 12 weeks before people left, next to the same 12 weeks for people who stayed.
    # normal = that customer's average week, taken from the first four of the 12 weeks.
    "fade": """
        with people as (
            select customer_id, any_value(province) as province, min(last_seen) as last_day, 'Left' as outcome
            from gold.churn_scores where has_left group by 1
            union all
            select customer_id, any_value(province), max(snapshot_date) - 1, 'Stayed'
            from gold.churn_scores where has_left is not null group by 1 having not bool_or(has_left)
        ),
        weekly as (
            select p.customer_id, cast(floor((p.last_day - u.usage_date) / 7) as int) + 1 as weeks_before, sum(u.calls) as calls
            from people p join gold.fct_usage_daily u
              on u.customer_id = p.customer_id and u.usage_date <= p.last_day and u.usage_date > p.last_day - 84
            group by 1, 2
        ),
        filled as (
            select p.customer_id, p.province, p.outcome, w.weeks_before, coalesce(k.calls, 0) as calls
            from people p cross join (select unnest(range(1, 13))::int as weeks_before) w
            left join weekly k on k.customer_id = p.customer_id and k.weeks_before = w.weeks_before
        ),
        compared as (
            select *, avg(calls) filter (weeks_before >= 9) over (partition by customer_id) as normal from filled
        )
        select province, outcome, weeks_before, count(*) as customers, cast(sum(calls) as double) as calls, sum(normal) as normal_calls
        from compared where normal > 0 group by 1, 2, 3""",
    "call_list": """
        select customer_id, province, rand_a_month, score, reason,
               case when reason like 'Using%normal' then 'Using less than normal' when reason like 'Using less,%' then 'Less use, dropped calls'
                    when reason like 'Complained%' then 'Complained recently' else reason end as main_reason
        from gold.call_list""",
    "months": """
        select distinct snapshot_date as month_start, strftime(snapshot_date, '%b %Y') as month,
               case when snapshot_date < '2026-08-01' then 'Design' else 'Test' end as period
        from gold.churn_scores where has_left is not null""",
    "provinces": "select distinct province from silver.stg_customers",
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(DB, read_only=True)
    for name, sql in TABLES.items():
        con.execute(f"copy ({sql} order by all) to '{(OUT / (name + '.parquet')).as_posix()}' (format parquet)")
    print(f"power bi: {len(TABLES)} tables exported")


if __name__ == "__main__":
    main()
