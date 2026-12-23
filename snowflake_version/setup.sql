-- Run once in a Snowflake worksheet, as ACCOUNTADMIN. Replace the two placeholders first.
-- The smallest warehouse, asleep after a minute, and a hard stop at 20 credits, so a mistake can't use up the trial.
use role accountadmin;

create resource monitor if not exists telco_limit with credit_quota = 20 frequency = never start_timestamp = immediately
    triggers on 80 percent do notify on 100 percent do suspend_immediate;
create warehouse if not exists telco_wh warehouse_type = 'STANDARD' warehouse_size = xsmall auto_suspend = 60 auto_resume = true initially_suspended = true
    resource_monitor = telco_limit;

-- The pipeline gets its own role and user: it can use this one database and nothing else.
create database if not exists telco;
create role if not exists telco_pipeline;
grant usage, operate on warehouse telco_wh to role telco_pipeline;
grant usage, create schema on database telco to role telco_pipeline;
create user if not exists telco_loader type = service default_role = telco_pipeline default_warehouse = telco_wh
    rsa_public_key = '<PUBLIC KEY>';
grant role telco_pipeline to user telco_loader;
grant role telco_pipeline to user identifier('<YOUR USER NAME>');   -- so you can look at the tables yourself
