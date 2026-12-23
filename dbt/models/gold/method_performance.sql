-- precision = of the people phoned, how many were really leaving. recall = of everyone leaving, how many were phoned.
with leavers as (
    select snapshot_date, count(*) as customers, sum(case when has_left then 1 else 0 end) as leaving,
           sum(case when has_left then rand_a_month else 0 end) as rand_leaving
    from {{ ref('churn_scores') }} where has_left is not null group by 1
),
picked as (
    select method, snapshot_date, count(*) as calls, sum(case when has_left then 1 else 0 end) as leavers_phoned,
           sum(case when has_left then rand_a_month else 0 end) as rand_phoned
    from {{ ref('calls_by_method') }} where has_left is not null group by 1, 2
    union all
    select 'No method (phone anyone)', snapshot_date, {{ var('calls_a_month', 300) }},
           1.0 * {{ var('calls_a_month', 300) }} * leaving / customers, 1.0 * {{ var('calls_a_month', 300) }} * rand_leaving / customers
    from leavers
)
select p.method, p.snapshot_date, case when p.snapshot_date < '2026-08-01' then 'design' else 'test' end as period,
       p.calls, p.leavers_phoned, l.leaving, l.customers, p.rand_phoned, l.rand_leaving,
       round(100.0 * p.leavers_phoned / p.calls, 1) as precision_pct, round(100.0 * p.leavers_phoned / l.leaving, 1) as recall_pct
from picked p join leavers l using (snapshot_date)
