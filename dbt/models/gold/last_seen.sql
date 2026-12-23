-- Every time a customer went quiet for more than 30 days in a row, and the last day we saw them before that.
-- "Quiet" means no usage and no successful recharge. The last 30 days can't be judged yet, so they are left out.
with active_days as (
    select customer_id, usage_date as active_date from {{ ref('fct_usage_daily') }}
    union
    select customer_id, recharge_date from {{ ref('fct_recharges') }}
),
gaps as (
    select customer_id, active_date,
           lead(active_date) over (partition by customer_id order by active_date) as next_active,
           (select max(active_date) from active_days) as data_until
    from active_days
)
select customer_id, active_date as last_seen, next_active as came_back
from gaps
where active_date <= data_until - interval '31 days'
  and (next_active is null or next_active > active_date + interval '31 days')
