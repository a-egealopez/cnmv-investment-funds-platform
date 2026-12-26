-- Weekly €STR compounded index (series .CI) over the whole calendar, used as
-- the risk-free reference (e.g. Sortino). Grain: week_end_date.
with weeks as (
    select distinct d.week_end_date
    from {{ ref('dim_date') }} as d
    where d.week_start_date <= (select as_of_date from {{ ref('meta_run') }})
),

weekly_index as (
    -- Last published value on or before the week end (Sunday), and never after
    -- the cut-off: the last week can end after as_of_date, and the ECB data may
    -- already cover it.
    select
        w.week_end_date,
        i.value_date as estr_date,
        cast(i.series_value as double) as estr_index
    from weeks as w
    asof join (
        select value_date, series_value
        from {{ ref('stg_estr_daily') }}
        where
            series = '{{ var("estr_series") }}'
            and value_date <= (select as_of_date from {{ ref('meta_run') }})
    ) as i
        on w.week_end_date >= i.value_date
)

select
    d.date_key,
    w.estr_date,
    w.estr_index
from weekly_index as w
inner join {{ ref('dim_date') }} as d
    on d.date_day = w.week_end_date
where w.estr_index is not null
