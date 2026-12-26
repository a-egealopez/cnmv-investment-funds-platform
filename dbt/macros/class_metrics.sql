{% macro class_metrics(weekly_model, horizon='base') %}
{#
    Risk and performance metrics per class over the analysis window of a
    metric horizon, from the weekly series in weekly_model. Shared by
    int_class_metrics (base, 3 years) and int_class_metrics_5y (long,
    5 years) so both apply the same formulas and the same quality screen.
    The window CAGR is returned as cagr_window; each model names it for its
    horizon (cagr_3y, cagr_5y).
#}
with bounds as (
    select
        b.*,
        ceil(date_diff('day', b.window_start, b.as_of_date) / 7.0)
            as n_weeks_expected
    from
        ({{ analysis_window(horizon) }}) as b
),

weekly_lagged as (
    select
        w.*,
        lag(w.week_end_date) over by_class as prev_week_end_date,
        date_diff(
            'day',
            lag(w.week_end_date) over by_class,
            w.week_end_date
        ) as gap_days
    from
        {{ ref(weekly_model) }} as w
    window by_class as (partition by class_key order by week_end_date)
),

class_span as (
    select
        class_key,
        min(week_end_date) filter (where nav is not null) as first_week,
        max(week_end_date) filter (where nav is not null) as last_week
    from
        weekly_lagged
    group by
        class_key
),

weekly_stats as (
    select
        w.class_key,
        s.first_week,
        s.last_week,

        count(*) filter (where w.nav is not null)          as n_weeks,
        count(w.ret_w)                                      as n_returns,
        sum(case when w.is_stale then 1 else 0 end)          as n_stale,
        sum(case when w.is_gap then 1 else 0 end)            as n_gap,
        sum(case when w.is_dormant_week then 1 else 0 end)   as n_dormant_weeks,
        sum(case when w.is_extreme then 1 else 0 end)        as n_extreme,
        max(w.gap_days)                                      as max_gap_days,

        stddev_samp(w.ret_w) * sqrt(52)                     as vol,
        stddev_samp(w.ret_w) filter (
            where w.week_end_date > s.last_week - interval '52 weeks'
        ) * sqrt(52)                                        as vol_1y,
        avg(w.ret_w - w.mar_w) * 52                         as mean_excess,
        -- Downside deviation over the weeks that have an excess return. The filter
        -- matters: DuckDB's least() ignores NULLs (least(NULL, 0) = 0), so without it
        -- weeks with no return would count as zero downside and inflate the average's
        -- denominator, understating the deviation and overstating the Sortino.
        sqrt(
            avg(power(least(w.ret_w - w.mar_w, 0), 2))
                filter (where w.ret_w is not null and w.mar_w is not null)
        ) * sqrt(52) as downside_dev,

        -- 52-week return: current NAV vs. NAV 52 weeks ago.
        max(case when w.week_end_date = s.last_week
                 then w.nav end)
            / nullif(max(case when w.week_end_date = s.last_week - interval '52 weeks'
                            then w.nav end), 0) - 1        as ret_1y,

        -- CAGR: end-of-window NAV vs. start-of-window NAV, annualized by days.
        power(
            max(case when w.week_end_date = s.last_week then w.nav end)
            / nullif(max(case when w.week_end_date = s.first_week then w.nav end), 0),
            365.0 / nullif(date_diff('day', s.first_week, s.last_week), 0)
        ) - 1                                             as cagr_window

    from
        weekly_lagged as w
    inner join class_span as s
        on s.class_key = w.class_key
    group by
        w.class_key, s.first_week, s.last_week
),

-- Maximum drawdown on the daily series (not the weekly one: there is no
-- regulatory horizon and the weekly series would understate intra-week lows).
-- The running peak restarts at the start of the analysis window.
daily_nav as (
    select
        cl.class_key,
        d.date_day as value_date,
        f.nav,
        d.date_day >= b.as_of_date - interval '52 weeks' as is_last_year
    from
        {{ ref('fact_nav_daily') }} as f
    inner join {{ ref('dim_date') }} as d
        on f.date_key = d.date_key
    inner join {{ ref('dim_class') }} as cl
        on cl.class_id = f.class_id
    cross join bounds as b
    where
        not d.is_weekend
        and d.date_day between b.window_start and b.as_of_date
        and f.nav > 0
),

with_drawdown as (
    select
        class_key,
        max(1 - nav / running_peak) as max_drawdown,
        max(case when is_last_year then 1 - nav / running_peak_1y end)
            as max_drawdown_1y
    from
        (
            select
                class_key,
                nav,
                is_last_year,
                max(nav) over so_far as running_peak,
                max(case when is_last_year then nav end) over so_far
                    as running_peak_1y
            from
                daily_nav
            window so_far as (
                partition by class_key
                order by value_date
                rows between unbounded preceding and current row
            )
        )
    group by
        class_key
),

derived_metrics as (
    select
        s.*,
        d.max_drawdown,
        d.max_drawdown_1y,
        b.n_weeks_expected,
        b.window_start,
        b.as_of_date,
        s.n_weeks::double / b.n_weeks_expected as coverage_ratio,
        s.n_stale::double / nullif(s.n_returns, 0) as stale_share,
        s.n_gap::double / nullif(s.n_weeks, 0) as gap_share,

        case
            when s.mean_excess is null or s.downside_dev is null then null
            when s.downside_dev < {{ var('min_downside_dev') }} and s.mean_excess > 0
                then 'no_downside'
            when s.vol = 0 and s.mean_excess <= 0 then 'stagnant'
            else 'ok'
        end as sortino_status,

        -- ESMA SRRI volatility bands (weekly returns). Regulatory constants,
        -- not tunable parameters.
        case
            when s.vol is null then null
            when s.vol < 0.005 then 1
            when s.vol < 0.02  then 2
            when s.vol < 0.05  then 3
            when s.vol < 0.10  then 4
            when s.vol < 0.15  then 5
            when s.vol < 0.25  then 6
            else 7
        end as srri_like_class

    from
        weekly_stats as s
    cross join bounds as b
    left join with_drawdown as d
        on d.class_key = s.class_key
),

-- Quarantine reason by priority: the most severe wins.
-- short_history is not quarantine: the class appears in the panorama without
-- metrics for this horizon.
class_quality as (
    select
        m.*,
        case
            -- +1 day: if window_start is a Saturday, the first weekday's week ends 8 days later.
            when m.first_week > m.window_start + ({{ var('max_edge_gap_weeks') }} * 7 + 1) * interval '1 day'
                then 'short_history'
            when m.n_dormant_weeks > 0 then 'dormant'
            when m.n_extreme > 0 then 'extreme_return'
            when m.max_gap_days > ({{ var('max_gap_weeks') }} + 1) * 7 then 'gap_gt_max'
            when m.coverage_ratio < {{ var('min_coverage') }} then 'coverage_lt_min'
            when m.last_week < m.as_of_date - {{ var('max_edge_gap_weeks') }} * interval '7 days'
                then 'stale_end'
            else null
        end as class_status_reason
    from
        derived_metrics as m
)

select
    q.class_key,
    q.first_week,
    q.last_week,
    q.n_weeks,
    q.n_weeks_expected,
    q.n_returns,
    q.n_stale,
    q.n_gap,
    q.n_dormant_weeks,
    q.n_extreme,
    q.coverage_ratio,
    q.stale_share,
    q.gap_share,
    q.ret_1y,
    q.cagr_window,
    q.vol,
    q.vol_1y,
    q.mean_excess,
    q.downside_dev,
    q.mean_excess / nullif(q.downside_dev, 0) as sortino,
    q.sortino_status,
    q.max_drawdown,
    q.max_drawdown_1y,
    q.srri_like_class,
    case
        when q.class_status_reason = 'short_history' then 'short_history'
        when q.class_status_reason is not null then 'quarantined'
        else 'eligible'
    end as class_status,
    q.class_status_reason
from
    class_quality as q
{% endmacro %}
