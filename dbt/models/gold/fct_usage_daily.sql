select o.customer_id, u.usage_date, u.calls, u.dropped_calls, u.minutes, u.sms, u.data_mb
from {{ ref('stg_usage') }} u
join {{ ref('stg_number_owners') }} o
  on o.phone_key = u.phone_key and u.usage_date >= o.owned_from and u.usage_date < o.owned_until
