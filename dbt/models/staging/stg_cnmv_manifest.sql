with source as (
    select 
        *
    from
        {{ source('raw', 'cnmv_manifest') }}
)

select
    periodo as period,
    url,
    zip_name as file_name,
    sha256,
    cast(bytes as bigint) as size_bytes,
    cast(downloaded_at as timestamptz) as downloaded_at,
from
    source