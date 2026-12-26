{% macro save_test_results() %}
{#
    Runs at the end of dbt (on-run-end) and saves how many tests passed in
    meta_test_results, a one-row Gold table.

    Only `dbt build` without --select writes it: running a few models or tests by
    hand must not replace the result of the whole build. built_at is the one of
    meta_run, so a reader can check that both come from the same build.
#}
{# Outside the condition: dbt needs to see the dependency when it parses. #}
{% set run_context = ref('meta_run') %}
{% if execute and flags.WHICH == 'build' and not invocation_args_dict.get('select') %}
    {% set tests = results | selectattr('node.resource_type', 'equalto', 'test') | list %}
    create or replace table {{ target.schema }}.meta_test_results as
    select
        built_at,
        {{ tests | length }} as tests_total,
        {{ tests | selectattr('status', 'equalto', 'pass') | list | length }} as tests_passed,
        {{ tests | selectattr('status', 'equalto', 'warn') | list | length }} as tests_warned
    from {{ run_context }}
{% endif %}
{% endmacro %}
