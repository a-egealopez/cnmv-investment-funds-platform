-- Registry of the source files behind Gold: one row per downloaded file,
-- keeping only the latest download of each CNMV period and each ECB series.
-- Gold rows link to a CNMV zip through `period` (one zip per month).

with cnmv as (
    select
        'cnmv' as source,
        period as source_key,
        period,
        url,
        file_name,
        sha256,
        size_bytes,
        downloaded_at
    from {{ ref('stg_cnmv_manifest') }}
),

ecb as (
    select
        'ecb' as source,
        series_key as source_key,
        cast(null as varchar) as period,
        url,
        file_name,
        sha256,
        size_bytes,
        downloaded_at
    from {{ ref('stg_ecb_manifest') }}
),

downloads as (
    select * from cnmv
    union all
    select * from ecb
)

select *
from downloads
qualify row_number() over (
    partition by source, source_key
    order by downloaded_at desc, sha256
) = 1