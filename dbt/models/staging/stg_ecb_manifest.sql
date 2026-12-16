with source as (
    select
        *
    from
        {{ source('raw', 'ecb_manifest') }}
)

select
    series_key,
    url,
    file_name,
    sha256,
    cast(bytes as bigint) as size_bytes,
    cast(downloaded_at as timestamptz) as downloaded_at,
from
    source