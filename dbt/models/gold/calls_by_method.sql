-- The fair fight: each method picks its own 300 customers a month, so they all cost the same number of calls.
-- customer_id is only the last tie-break, so results are the same every run.
with ranked as (
    select 'Longest since last recharge' as method, *,
           row_number() over (partition by snapshot_date order by days_since_recharge desc, customer_id) as place from {{ ref('churn_scores') }}
    union all
    select 'Latest against own recharge habit', *,
           row_number() over (partition by snapshot_date order by recharge_lateness desc, customer_id) from {{ ref('churn_scores') }}
    union all
    select 'Biggest drop in usage', *,
           row_number() over (partition by snapshot_date order by usage_ratio, customer_id) from {{ ref('churn_scores') }}
    union all
    select 'Scorecard', *,
           row_number() over (partition by snapshot_date order by score desc, usage_ratio, customer_id) from {{ ref('churn_scores') }}
)
select * from ranked where place <= {{ var('calls_a_month', 300) }}
