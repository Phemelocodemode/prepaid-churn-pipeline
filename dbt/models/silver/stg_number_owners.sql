-- Who had each phone number, and when. Numbers are given to someone new after the first owner leaves,
-- so everything must be matched on number AND date. Matching on number alone would mix two people's history.
select
    {{ phone_key('msisdn') }} as phone_key,
    customer_id,
    cast(assigned_from as date) as owned_from,
    coalesce(lead(cast(assigned_from as date)) over (partition by {{ phone_key('msisdn') }} order by cast(assigned_from as date)),
             cast('9999-12-31' as date)) as owned_until   -- first day it is no longer theirs
from {{ source('bronze', 'number_assignments') }}
