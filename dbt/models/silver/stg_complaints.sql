select complaint_id, customer_id, cast(complaint_date as date) as complaint_date, reason from {{ source('bronze', 'complaints') }}
