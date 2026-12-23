select recharge_id, customer_id, recharge_ts, cast(recharge_ts as date) as recharge_date, amount, product, channel, status
from {{ ref('stg_recharges_typed') }} where reject_reason is null
