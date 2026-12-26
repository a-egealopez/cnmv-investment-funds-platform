-- Weekly NAV series of every class over its whole history: the last weekday NAV
-- of each week, the same rule the metrics use. Grain: class_id x week_end_date.
-- It is raw history, not a sign of quality: mart_fund_class_status says which
-- classes have comparable metrics.
select
    f.class_id,
    w.date_key,
    arg_max(f.nav, f.date_key) as nav
from
    {{ ref('fact_nav_daily') }} as f
inner join {{ ref('dim_date') }} as d
    on d.date_key = f.date_key
inner join {{ ref('dim_date') }} as w
    on w.date_day = d.week_end_date
where
    f.nav > 0
    and not d.is_weekend
group by
    f.class_id, w.date_key
