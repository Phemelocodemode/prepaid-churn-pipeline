-- A points scorecard: every customer's risk can be explained by reading the point columns.
-- The points were set on the June and July 2026 snapshots only. August onwards is the fair test.
with ratios as (
    select *,
           cast(days_since_recharge as double) / greatest(coalesce(usual_gap, 10), 2) as recharge_lateness,   -- 1 = on time, 2 = twice their usual gap
           -- last two weeks compared with their own normal: 1 = same as always, 0.5 = half, never more than 2.
           -- No normal to compare with counts as 2 (not using less).
           least(coalesce(cast(calls_14 as double) / 14 / nullif(cast(calls_before as double) / nullif(days_before, 0), 0), 2), 2) as calls_ratio,
           least(coalesce(cast(active_days_14 as double) / 14 / nullif(cast(active_days_before as double) / nullif(days_before, 0), 0), 2), 2) as days_ratio,
           case when mb_before > 0 then least(coalesce(cast(mb_14 as double) / 14 / nullif(cast(mb_before as double) / nullif(days_before, 0), 0), 2), 2) end as data_ratio
    from {{ ref('customer_snapshots') }}
),
usage as (
    select *, (calls_ratio + days_ratio + coalesce(data_ratio, 0))
              / (case when data_ratio is null then 2 else 3 end) as usage_ratio
    from ratios
),
points as (
    select *,
           case when usage_ratio < 0.35 then 50 when usage_ratio < 0.5 then 40 when usage_ratio < 0.65 then 25
                when usage_ratio < 0.8 then 10 else 0 end as usage_points,
           case when complaints_30 >= 2 then 40 when complaints_30 = 1 then 15 else 0 end as complaint_points,
           case when recharge_lateness >= 2 then 10 when recharge_lateness >= 1 then 5 else 0 end as recharge_points,
           case when dropped_rate >= 0.10 then 10 when dropped_rate >= 0.05 then 5 else 0 end as dropped_points
    from usage
)
select snapshot_date, customer_id, province, handset, rand_a_month, days_since_recharge, usual_gap, recharge_lateness,
       usage_ratio, complaints_30, dropped_rate, usage_points, complaint_points, recharge_points, dropped_points,
       usage_points + complaint_points + recharge_points + dropped_points as score,
       has_left, last_seen
from points
