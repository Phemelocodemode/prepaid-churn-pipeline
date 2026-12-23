select snapshot_date, customer_id from {{ ref('customer_snapshots') }} group by 1, 2 having count(*) > 1
