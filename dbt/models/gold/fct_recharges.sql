-- Successful recharges only: a failed recharge is not money and not a sign of life.
select recharge_id, customer_id, recharge_ts, recharge_date, amount, product, channel
from {{ ref('stg_recharges') }} where status = 'SUCCESS'
