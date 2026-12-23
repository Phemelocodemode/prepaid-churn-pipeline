-- One row per customer-day, corrections replaced the first version, and no usage lost when matching numbers to owners.
with n as (
    select (select count(*) from {{ source('bronze', 'usage') }}) as bronze,
           (select count(*) from {{ ref('stg_usage') }}) as clean,
           (select count(*) from {{ ref('fct_usage_daily') }}) as matched,
           (select sum(data_mb) from {{ ref('fct_usage_daily') }}) as total_mb
)
select * from n, {{ source('bronze', 'manifest') }} m
where bronze <> m.usage_rows or clean <> m.usage_days or matched <> clean or abs(n.total_mb - m.total_mb) > 1
