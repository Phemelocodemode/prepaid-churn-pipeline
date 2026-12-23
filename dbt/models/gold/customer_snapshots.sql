-- One row per customer per month start: what we knew that morning, using only earlier days.
-- Only customers used in the past week count: the point is to phone people who can still be kept.
-- "left" is what happened next, and is only used to measure the result, never to score.
with months as (
    select distinct cast(date_trunc('month', usage_date) as date) as snapshot_date
    from {{ ref('fct_usage_daily') }}
    where usage_date >= (select min(usage_date) + interval '92 days' from {{ ref('fct_usage_daily') }})
),
usage_90 as (
    select m.snapshot_date, u.customer_id,
           max(u.usage_date) as last_used,
           min(u.usage_date) as first_used,
           sum(case when u.usage_date >= m.snapshot_date - interval '14 days' then 1 else 0 end) as active_days_14,
           sum(case when u.usage_date <  m.snapshot_date - interval '14 days' then 1 else 0 end) as active_days_before,
           sum(case when u.usage_date >= m.snapshot_date - interval '14 days' then u.calls else 0 end) as calls_14,
           sum(case when u.usage_date <  m.snapshot_date - interval '14 days' then u.calls else 0 end) as calls_before,
           sum(case when u.usage_date >= m.snapshot_date - interval '14 days' then u.data_mb else 0 end) as mb_14,
           sum(case when u.usage_date <  m.snapshot_date - interval '14 days' then u.data_mb else 0 end) as mb_before,
           sum(case when u.usage_date >= m.snapshot_date - interval '30 days' then u.dropped_calls else 0 end) as dropped_30,
           sum(case when u.usage_date >= m.snapshot_date - interval '30 days' then u.calls else 0 end) as calls_30
    from months m
    join {{ ref('fct_usage_daily') }} u
      on u.usage_date < m.snapshot_date and u.usage_date >= m.snapshot_date - interval '90 days'
    group by 1, 2
),
recharge_days as (
    select customer_id, recharge_date, sum(amount) as amount,
           recharge_date - lag(recharge_date) over (partition by customer_id order by recharge_date) as gap_days
    from {{ ref('fct_recharges') }} group by 1, 2
),
recharge_90 as (
    select m.snapshot_date, r.customer_id, max(r.recharge_date) as last_recharge, median(r.gap_days) as usual_gap,
           count(r.gap_days) as gaps_seen, sum(r.amount) as rand_90, min(r.recharge_date) as first_recharge
    from months m
    join recharge_days r on r.recharge_date < m.snapshot_date and r.recharge_date >= m.snapshot_date - interval '90 days'
    group by 1, 2
),
complaints_30 as (
    select m.snapshot_date, c.customer_id, count(*) as complaints
    from months m
    join {{ ref('stg_complaints') }} c on c.complaint_date < m.snapshot_date and c.complaint_date >= m.snapshot_date - interval '30 days'
    group by 1, 2
),
known as (
    select u.snapshot_date, u.customer_id, c.province, c.handset,
           u.snapshot_date - r.last_recharge as days_since_recharge,
           case when r.gaps_seen >= 2 then r.usual_gap end as usual_gap,
           u.active_days_14, u.calls_14, u.mb_14, u.calls_before, u.mb_before, u.active_days_before,
           -- days between their first use (at most 90 days back) and two weeks ago
           greatest(u.snapshot_date - u.first_used - 14, 0) as days_before,
           case when u.calls_30 > 0 then cast(u.dropped_30 as double) / u.calls_30 else 0 end as dropped_rate,
           coalesce(k.complaints, 0) as complaints_30,
           cast(coalesce(r.rand_90, 0) as double) * 30 / greatest(least(u.snapshot_date - r.first_recharge, 90), 30) as rand_a_month,
           u.last_used
    from usage_90 u
    join {{ ref('stg_customers') }} c using (customer_id)
    join recharge_90 r using (snapshot_date, customer_id)
    left join complaints_30 k using (snapshot_date, customer_id)
    where u.last_used >= u.snapshot_date - interval '7 days'
      and u.first_used < u.snapshot_date - interval '28 days'   -- too new to have a pattern yet
),
outcome as (
    select k.snapshot_date, k.customer_id, min(s.last_seen) as last_seen
    from known k
    join {{ ref('last_seen') }} s
      on s.customer_id = k.customer_id and s.last_seen >= k.last_used and s.last_seen < k.snapshot_date + interval '30 days'
    group by 1, 2
)
select k.*, o.last_seen,
       -- the outcome of the newest snapshots is not known yet: 30 days to leave + 30 quiet days to be sure
       case when k.snapshot_date + interval '60 days' > (select max(usage_date) + interval '1 day' from {{ ref('fct_usage_daily') }}) then null
            else o.customer_id is not null end as has_left
from known k
left join outcome o using (snapshot_date, customer_id)
