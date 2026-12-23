select customer_id, province, handset, cast(joined_date as date) as joined_date from {{ source('bronze', 'customers') }}
