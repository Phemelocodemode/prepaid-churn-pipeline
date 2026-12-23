-- Nothing is dropped silently: unusable rows wait here with the reason.
select * from {{ ref('stg_recharges_typed') }} where reject_reason is not null
