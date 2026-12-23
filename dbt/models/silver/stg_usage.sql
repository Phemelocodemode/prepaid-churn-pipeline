{{ config(materialized='incremental', unique_key='usage_key', incremental_strategy='delete+insert') }}
-- One row per number per day. The network re-sends some days with corrected figures, so the highest version wins.
-- On a daily run only the customer-days found in new files are worked out again, from every version we have.
with files as (
    select source_file, loaded_at from {{ source('bronze', 'loaded_files') }}
),
versions as (
    select {{ phone_key('u.msisdn') }} as phone_key, cast(u.usage_date as date) as usage_date, cast(u.version as int) as version,
           cast(u.calls as int) as calls, cast(u.dropped_calls as int) as dropped_calls,
           cast(u.minutes as decimal(10, 1)) as minutes, cast(u.sms as int) as sms,
           case when u.data_volume like '%GB' then cast(replace(u.data_volume, ' GB', '') as decimal(12, 4)) * 1000
                else cast(replace(u.data_volume, ' MB', '') as decimal(12, 4)) end as data_mb,
           f.loaded_at
    from {{ source('bronze', 'usage') }} u
    join files f using (source_file)
),
latest as (
    select * from versions
    {% if is_incremental() %}
    where (phone_key, usage_date) in (
        select phone_key, usage_date from versions where loaded_at > (select max(loaded_at) from {{ this }}))
    {% endif %}
    qualify row_number() over (partition by phone_key, usage_date order by version desc) = 1
)
select concat(phone_key, '|', cast(usage_date as varchar)) as usage_key, *
from latest
