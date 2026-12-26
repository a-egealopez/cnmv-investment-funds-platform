-- The last year is part of the 3-year window, so the 1-year max drawdown can
-- never be larger than the 3-year one.
select
    class_key,
    max_drawdown_1y,
    max_drawdown as max_drawdown_3y
from {{ ref('int_class_metrics') }}
where max_drawdown_1y > max_drawdown + 1e-12