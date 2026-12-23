{# 0991234567, +27 99 123 4567 and 27991234567 are the same number: keep the last nine digits. #}
{% macro phone_key(column) -%}
    case when length({{ digits_only(column) }}) >= 9 then right({{ digits_only(column) }}, 9) end
{%- endmacro %}

{# DuckDB only replaces the first match unless told otherwise; Snowflake replaces them all. #}
{% macro digits_only(column) %}{{ return(adapter.dispatch('digits_only')(column)) }}{% endmacro %}
{% macro default__digits_only(column) %}regexp_replace({{ column }}, '[^0-9]', ''){% endmacro %}
{% macro duckdb__digits_only(column) %}regexp_replace({{ column }}, '[^0-9]', '', 'g'){% endmacro %}
