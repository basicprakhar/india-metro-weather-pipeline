-- Coastal follows IMD practice: Mumbai and Chennai are coastal, Kolkata is inland.
select
    city,
    state,
    latitude,
    longitude,
    is_coastal
from {{ source('raw', 'cities') }}
