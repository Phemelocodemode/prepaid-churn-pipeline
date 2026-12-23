-- Turn the raw text into proper types and keep one copy of each recharge.
-- Rows that can't be used are labelled with a reason here; the next two models split them.
with one_copy as (
    select *
    from {{ source('bronze', 'recharges') }}
    qualify row_number() over (partition by recharge_id order by source_file) = 1
),
typed as (
    select recharge_id, {{ phone_key('msisdn') }} as phone_key,
           try_cast(recharge_ts as timestamp) as recharge_ts,
           try_cast(replace(trim(amount), 'R', '') as decimal(10, 2)) as amount,
           product, channel, status, source_file, msisdn as raw_msisdn, amount as raw_amount
    from one_copy
)
select t.*, o.customer_id,
       case when t.phone_key is null then 'unreadable number'
            when t.amount is null then 'unreadable amount'
            when t.recharge_ts is null then 'unreadable date'
            when o.customer_id is null then 'number had no owner that day' end as reject_reason
from typed t
left join {{ ref('stg_number_owners') }} o
  on o.phone_key = t.phone_key and cast(t.recharge_ts as date) >= o.owned_from and cast(t.recharge_ts as date) < o.owned_until
