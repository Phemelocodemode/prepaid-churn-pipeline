-- Rows in = clean + rejected + duplicates, and the rands match the generator's own total. Returns a row only if something is off.
with n as (
    select (select count(*) from {{ source('bronze', 'recharges') }}) as bronze,
           (select count(*) from {{ ref('stg_recharges') }}) as clean,
           (select count(*) from {{ ref('rejected_recharges') }}) as rejected,
           (select sum(amount) from {{ ref('fct_recharges') }}) as rand_total
)
select * from n, {{ source('bronze', 'manifest') }} m
where bronze <> m.recharge_rows or clean + rejected <> m.recharges or rejected <> m.recharge_broken
   or bronze - clean - rejected <> m.recharge_duplicates or rand_total <> m.success_rand
