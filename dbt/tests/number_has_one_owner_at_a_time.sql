select a.phone_key from {{ ref('stg_number_owners') }} a
join {{ ref('stg_number_owners') }} b
  on a.phone_key = b.phone_key and a.customer_id <> b.customer_id and a.owned_from < b.owned_until and b.owned_from < a.owned_until
