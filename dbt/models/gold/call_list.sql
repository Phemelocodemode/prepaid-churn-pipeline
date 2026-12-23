-- What the call centre gets: the newest month's 300 customers, most valuable first, with the reason to mention.
select customer_id, province, round(rand_a_month, 0) as rand_a_month, score,
       case when complaint_points >= 15 then 'Complained recently: fix that first'
            when dropped_points >= 5 and usage_points >= 10 then 'Using less, and calls keep dropping'
            when usage_points >= 10 then 'Using ' || cast(cast(round(100 * (1 - usage_ratio), 0) as int) as varchar) || '% less than normal'
            when recharge_points >= 5 then 'Late with their usual recharge'
            else 'Slightly quieter than normal' end as reason
from {{ ref('calls_by_method') }}
where method = 'Scorecard' and snapshot_date = (select max(snapshot_date) from {{ ref('churn_scores') }})
