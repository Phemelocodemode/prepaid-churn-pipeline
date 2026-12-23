-- Q1: With 300 calls a month, which method finds the most people who are really leaving? (August to October, months the scorecard never saw)
select method, sum(calls)::int as calls, round(sum(leavers_phoned))::int as leavers_phoned,
       round(100.0 * sum(leavers_phoned) / sum(calls), 1) as precision_pct,
       round(100.0 * sum(leavers_phoned) / sum(leaving), 1) as recall_pct,
       round(sum(rand_phoned))::int as rand_a_month_phoned
from gold.method_performance where period = 'test' group by 1 order by leavers_phoned desc;
-- Q2: Did the scorecard do as well on new months as on the two it was designed on?
select snapshot_date, period, customers, leaving::int as leaving, leavers_phoned::int as leavers_phoned, precision_pct, recall_pct
from gold.method_performance where method = 'Scorecard' order by 1;
-- Q3: Does a higher score really mean a higher chance of leaving? (August to October)
select case when score >= 50 then '50 or more' when score >= 25 then '25-49' when score >= 10 then '10-24' else 'Under 10' end as score_band,
       count(*) as customers, round(100.0 * avg(case when has_left then 1 else 0 end), 1) as left_pct
from gold.churn_scores where has_left is not null and snapshot_date >= '2026-08-01' group by 1 order by left_pct desc;
-- Q4: How many calls a month are worth making? (scorecard, August to October)
with r as (select *, row_number() over (partition by snapshot_date order by score desc, usage_ratio, customer_id) as place
           from gold.churn_scores where has_left is not null and snapshot_date >= '2026-08-01')
select n as calls_a_month, round(100.0 * avg(case when has_left then 1 else 0 end), 1) as precision_pct,
       round(100.0 * sum(case when has_left then 1 else 0 end) / (select sum(case when has_left then 1 else 0 end) from r), 1) as recall_pct
from r join (values (100), (200), (300), (500), (800), (1200)) v(n) on place <= n group by 1 order by 1;
-- Q5: Did the Eastern Cape tower fault (10 July to 24 August) cost customers? (share leaving, by month)
select snapshot_date, round(100.0 * avg(case when province = 'Eastern Cape' then dropped_rate end), 1) as ec_dropped_calls_pct,
       round(100.0 * avg(case when province = 'Eastern Cape' then has_left::int end), 1) as ec_left_pct,
       round(100.0 * avg(case when province <> 'Eastern Cape' then has_left::int end), 1) as other_provinces_left_pct
from gold.churn_scores where has_left is not null group by 1 order by 1;
-- Q6: What goes wrong if a phone number is treated as a customer?
select count(*) as reused_numbers,
       (select count(*) from gold.fct_usage_daily where customer_id in (select customer_id from silver.stg_number_owners o
          where exists (select 1 from silver.stg_number_owners p where p.phone_key = o.phone_key and p.owned_from < o.owned_from))) as usage_days_given_to_the_wrong_person
from (select phone_key from silver.stg_number_owners group by 1 having count(*) > 1);
